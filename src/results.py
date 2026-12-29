"""A page of results, understood without a model: shops, stays, flights, jobs, second-hand ads. "What's the cheapest one with free delivery", "open the best rated under 100".

    cards(rows)        the things in the list, or None when it is not clear what belongs together. Pure: rows as in Page.body, or all of the page (every())
    merge(a, b, ...)   the things of several screens or pages as one list, none of them twice
    pick(), chosen()   the best by price, rating ..., and those that fit what he said. answer() says it, and always how many it looked at
    Results            the add-on: reads the page, says it, and opens one

An item is found by what repeats: boxes of one size, or links to addresses of one form, each with a price, a rating or a duration of its own. Where that does not come out
evenly, the answer is None and the brain looks for itself: a wrong cheapest one is worse than a slow one.
"""
import collections
import functools
import re
import statistics
import time
from dataclasses import dataclass, field, replace
from urllib.parse import parse_qsl, unquote, urlencode, urljoin, urlsplit

import count
import page as pages
import pilot
import reflex
import surf
import trail
import webstate
import words
from pc import Trouble
from pilot import Unsure


@dataclass
class Item:
    """One thing in a list of results. What the page does not say is None, never a guess."""
    key: str                        # stays the same when it is read again, on another screen or on another page
    name: str
    address: str = ""               # where its link leads, "" if it has none
    price: float = None             # what it costs now; the lowest one if it is "from" or a range
    money: str = ""                 # "$", "€", "£" ... as the page writes it. Never compare prices of two kinds
    per: str = ""                   # night, month, year, hour, person, if that is what the price is for
    upto: float = None              # the upper end of a range
    start: bool = False             # "from" this price
    old: float = None               # struck through, or called "was" or "list price"
    unit: str = ""                  # "$4.16/count": as written
    low: float = None               # the lowest price anywhere on it. Below `price` when it is not clear which one counts
    rating: float = None
    scale: int = 5                  # the rating is out of this many
    reviews: int = None             # how many people rated it
    free: bool = None               # delivery costs nothing. None: not said, or only with a condition
    post: float = None              # what delivery costs
    ad: bool = False                # the page calls it sponsored
    sold: bool = False              # sold out
    bid: bool = False               # an auction that goes on: its price is only what is bid so far
    minutes: int = None             # how long it takes: flights, trains
    stops: int = None               # how often one has to change
    when: str = ""                  # "6:15 AM - 10:20 AM"
    cut: bool = False               # the edge of the screen cuts it off, so what is missing may only be out of sight
    place: int = 0                  # 1 is the first in the list
    at: tuple = (0, 0, 0, 0)
    sure: bool = True               # False: it shows several prices, and which one counts cannot be told
    row: dict = field(default=None, repr=False, compare=False)      # the link, or what else carries its name

    @property
    def stars(self):
        return self.rating / self.scale if self.rating is not None else None


# ---- what is written on one ---------------------------------------------------------------
SIGN = r"(?:(?:US|CA|AU|NZ|HK|MX|[CASR]) ?\$|[$€£¥₹₩₽₺₴₪฿]|\b(?:USD|EUR|GBP|CHF|CAD|AUD|JPY|INR|SEK|NOK|DKK|PLN|CZK)\b|zł|Kč|\bkr\b\.?|\bFr\.)"
FIGURE = r"\d{1,2}(?:,\d{2})+,\d{3}(?!\d)(?:\.\d{1,2}(?!\d))?|\d{1,3}(?:(?:[\u00a0\u202f.,'’]|(?<![$£]\d)(?<![$£]\d\d)(?<![$£]\d{3})(?<![$£] \d)(?<![$£] \d\d)(?<![$£] \d{3}) (?!\d{3} ?(?:k?g|mg|gr|ml|cl|l|oz|lbs?|[cm]m|pcs?|st)\b))\d{3})+(?!\d)(?:[.,]\d{1,2}(?!\d))?|\d+(?:[.,]\d{1,2}(?!\d))?"
BIG = r"[kKM]\b(?![²2])|m\b(?![²2])| ?(?:million|mill?\.|Mio\b\.?)"         # "$45K", "$1.25M"
MONEY = re.compile(rf"(?P<s>{SIGN})[ \u00a0\u202f]?(?P<n>{FIGURE})(?:[.,][-–—]+)?(?P<k>{BIG})?|(?<![\d.,])(?P<n2>{FIGURE})(?:[.,][-–—]+)?(?P<k2>{BIG})?[ \u00a0\u202f]?(?P<s2>{SIGN})(?!\d)")
SAME = {"US$": "$", "USD": "$", "EUR": "€", "GBP": "£", "JPY": "¥", "INR": "₹", "CA$": "C$", "CAD": "C$", "AU$": "A$", "AUD": "A$", "PLN": "zł", "CZK": "Kč", "SEK": "kr", "NOK": "kr", "DKK": "kr", "kr.": "kr", "Fr.": "CHF"}
SPOKEN = {"dollar": {"$", "C$", "A$", "NZ$", "HK$", "S$", "MX$"}, "buck": {"$", "C$", "A$", "NZ$"}, "euro": {"€"}, "pound": {"£"}, "quid": {"£"}, "yen": {"¥"}, "rupee": {"₹"}, "franc": {"CHF"}, "crown": {"kr", "Kč"}, "kroner": {"kr"}, "zloty": {"zł"}}
WORD = {"$": "dollars", "€": "euros", "£": "pounds", "¥": "yen", "₹": "rupees", "CHF": "francs"}
SPAN = [("night", r"nights?|nightly|nacht|nuit|noche|notte"), ("month", r"months?|mo|mth|monthly|pcm|p/?m|monat|mois|mes|mese"), ("week", r"weeks?|wk|weekly|p/?w|woche|semaine|semana"), ("year", r"years?|yr|annum|annually|yearly|jahr|año"), ("day", r"days?|daily|tag|jour|día"),
        ("hour", r"hours?|hr|h|hourly|stunde|std|heure|hora"), ("person", r"persons?|pp|adults?|guests?|traveller|traveler|passenger")]
AFTER = [(name, re.compile(rf"(?:[^\S\n]*(?:(?:/|per|an?|each|pro|par|por|al?|je)[^\S\n]*)?(?:{words})\b(?![^\S\n]*\d)|\s*(?:(?:/|per|an?|pro|par|por|je)\s*)?(?:{words})[^\S\n]*(?=\n|$))", re.I)) for name, words in SPAN]
SPANS = dict(AFTER)
UNIT = re.compile(r"\s*(?:/|per|pro|je|par|por|an?\s)\s*(?:\d+(?:[.,]\d+)?\s*)?(?:fl\.? ?oz|oz|ounce|lbs?|pound|kg|g|gram|mg|ml|cl|l|lit(?:er|re)|count|ct|units?|pieces?|pcs?|stück|stk|st|sheets?|loads?|tabs?|m²|m2|sq\.? ?ft|qm|km|mi|100)\b", re.I)
IS_UNIT = re.compile(r"\d\s*(?:kg|g|l|ml|oz|lb|m|st|stück)\s*=\s*$", re.I)
WAS = re.compile(r"(?:\bwas|list(?: price)?|\brrp|\bmsrp|\buvp|\bstatt|\bbefore|\bregular(?: price)?|\breg\.?|original(?:ly)?(?: price)?|typical(?: price)?|old price|previous(?: price)?|instead of|compared? (?:at|to)|comp(?:arable)?\.? value(?: is)?|ursprünglich|avant|au lieu de|antes|\bwar|alter preis|niedrigster preis|lowest price in \d+ days|lowest \d+.days? price)\s*:?\s*$", re.I)
ASIDE = re.compile(r"(?:\bsave|\bspare|\bcoupon|\boff|discount|cash ?back|rabatt|\bover|\babove|\babout \d+ x|\bab einem bestellwert von|orders? of|\bdeposit|\btax(?:es)?|\bfees?|\bplus|\btrade.?in|\bprice (?:cut|drop|reduced)(?: by)?|\bopen.?box:?|\bsavings? (?:for|on) this item is|used(?: from)?|new from|refurbished|renewed|offers? from|buying (?:options|choices)|other sellers|bids? of|"
                   r"payments? of|install?ments? of|\d+ ?[x×]|\b(?:any |buy )?\d+ for|\bmembers?(?: price| pay)?|\w*club\w*(?: price)?|\bprime(?: price)?|\bwith (?:a |your )?(?:coupon|code|card|voucher)|\b(?:checked |cabin |hand )?(?:bags?|baggage|luggage)|\bbonus|\bor|\bvalue|worth|\+)\s*(?:from|up to|of|at|bis zu|de|:)?\s*$|(?:^|\n)\s*[-–−]\s*$", re.I)
BY_ITSELF = rf"[^\S\n]*(?:$|\n(?!\s*\+?\s*(?:{SIGN})?\s?\d))"            # the rest of the line is empty, and no sum comes in the next: "Members" and "$15" below it belong together
LESS = r"(?:off|discount|coupon|cash ?back|rabatt|saved|cheaper|in fees|in taxes|taxes|deposit|günstiger|gespart|moins|saving|bonus|up ?front|due today|sign.?on|more used|with (?:a |your |the )?(?:\w+ )?(?:coupon|code|voucher|membership|member|prime|\w*card|\w*club\w*)|for (?:\w+ )?members|members?(?: price)?)"
BEHIND = re.compile(rf"[^\S\n]*(?:\)[^\S\n]*)?{LESS}\b|\s*{LESS}{BY_ITSELF}|[^\S\n]*(?:[x×] ?\d|(?:em |en |in )?\d+ ?(?:x\b|×|fois\b|raten\b)|\(?\d+\+? (?:used|new)\b|in \d+ (?:payments|instal)|of (?:items|eligible|qualifying)\b|includes? buyer)|\s*\(\d+\+? (?:used|new)\b|\s*incl\.?{BY_ITSELF}", re.I)
WAS_BEHIND = re.compile(r"[^\S\n]*(?:rrp|msrp|uvp|list price|retail)\b", re.I)
SINGLE = re.compile(rf"(?:[^\S\n]*(?:/|per|pro|je|an?\b)?[^\S\n]*(?:each|ea|bottle|can|flasche|dose|used|refurbished|pre-?owned)\b|\s*(?:each|(?:per|pro|je|an?) (?:bottle|can|flasche|dose)){BY_ITSELF})", re.I)            # beside the price of all of them, it is the price of one
# what may stand on the line of a price without making it the price of something else. "Business $560", "Large $24" and "$500 sign-on" are not this
PLAIN = re.compile(r"\b(?:now|only|just|from|to|up|at|starting|prices?|sale|deal|special|today|total|ab|bis|jetzt|nur|preis|our|unser|new|final|current|or|best|offer|obo|ono|firm|vb|incl?|inkl|including|excl?|vat|mwst|tax|approx|ca|round|return|one|way|trip|per|a|an|je|pro|each|off|was|reg|regular|seller|limited|time|free|delivery|shipping|save|sold|out|in|stock|your|for|this|item|is|the|previous|product|page|ursprünglich|antes|por|ou|no pix|[àa] vista|"
                   + "|".join(rule for _, rule in SPAN) + r")\b\.?|\d+ ?%", re.I)
POSTS = r"(?:delivery|shipping|postage|p&p|versand(?:kosten)?|lieferung|livraison|envío|spedizione|verzending|frete|to ship)"
BY_POST = re.compile(rf"[^\S\n]*(?:for |für )?{POSTS}\b|\s*(?:for |für )?{POSTS}(?: (?:fee|costs?))?{BY_ITSELF}", re.I)      # "$49.99" with "Shipping $5" below it is not the shipping
FOR_POST = re.compile(r"(?:delivery|shipping|postage|versand(?:kosten)?|lieferung|livraison|envío|spedizione|frete)\s*(?:costs?|fee|charge|is)?\s*(?:from|ab|:|\+|for)?\s*$", re.I)
FROM = re.compile(r"(?:\bfrom|\bab|\bstarting (?:at|from)|\bdès|\bà partir de|\bdesde|\bda|\bvon)\s*:?\s*$", re.I)
TO = re.compile(r"\s*(?:-|–|—|to|bis|à|a)\s*", re.I)
FREE = re.compile(r"\bfree (?:\w+[ -]){0,2}?(?:delivery|shipping|postage|p&p)\b|\bships? (?:for )?free|\b(?:delivery|shipping|postage)\s*:?\s*free\b|(?:kostenlose[rn]?|gratis|gratuite?s?)[ -]?(?:versand|lieferung|envío|livraison|verzending)|versandkostenfrei|(?:livraison|envío|spedizione|verzending) (?:gratuite?|gratis)|portofrei|\b(?:frete|envio|entrega) gr[áa]tis", re.I)
CONDITION = re.compile(r"\b(?:with|customers?|(?<!all )(?<!every )(?:orders?|items?)|over|above|spend|if you|with (?:a |your )?(?:\w+ )?(?:member\w*|subscription|plus|prime|code)|members|first order|eligible|orders? (?:of|from)|ab \d|dès)\b|\bon (?:US ?)?[$€£] ?\d|\bacima de\b", re.I)
SOLD = re.compile(r"\b(?:sold ?out|out of stock|(?:currently |temporarily )?unavailable|no longer available|not available|fully booked|ausverkauft|nicht (?:mehr )?(?:verfügbar|lieferbar)|vergriffen|épuisé|indisponible|rupture de stock|agotado|esgotado|esaurito|uitverkocht|notify me when)\b", re.I)
AD = re.compile(r"\W*(?:sponsored(?: (?:ad|result|listing|product))?|ads?|advert(?:isement)?|promoted|gesponsert|anzeige|sponsorisé|annonce|patrocinado|sponsorizzato|gesponsord|publicité|publicidad|(?:ad|advert(?:isement)?) (?:by|from) [^\n]{1,50})\W*", re.I)
RATED = [re.compile(x, re.I) for x in (
    r"(?P<r>\d{1,2}(?:[.,]\d{1,2})?)\s*(?:out of|von|sur|de|van|su|/)\s*(?P<o>5|10)\b(?![^\S\r\n]*(?:€|\$|£|%|/|[.,]?\d))", r"(?:\brated|\brating(?: of)?:?|\bscored?|\bbewertung:?)\s*(?P<r>\d{1,2}(?:[.,]\d{1,2})?)(?![\d%])", r"[★⭐]\s*(?P<r>[0-5](?:[.,]\d{1,2})?)(?![\d%])",
    r"(?<![\d.,$€£])(?P<r>[0-5](?:[.,]\d{1,2})?)\s*[★⭐]", r"(?<![\d.,$€£-])(?P<r>[0-5][.,]\d{1,2})\s*stars?\b", r"(?:^|\n)(?P<r>[0-5][.,]\d{1,2})\s*(?=\(\s*\d[\d.,]*\s*[kKmM]?\+?(?: \w+)?\s*\))", r"(?:^|\n)(?P<r>(?:10|\d)(?:[.,]\d)?)\s+(?=[^\n]{0,24}\n?[^\n]{0,24}?\b[\d.,]+ (?:reviews|ratings|bewertungen|avis)\b)")]
VOTES = re.compile(r"(?<![\d.,$€£])(?P<n>\d{1,3}(?:[., ]\d{3})+|\d+(?:[.,]\d)?)\s*(?P<k>[kKmM])?\+?\s*(?:global |customer |verified |guest )*(?:ratings?|reviews?|bewertungen|bewertung|rezensionen|avis|reseñas|opiniones|opini(?:ões|ão)|avalia(?:ções|ção)|recensioni|beoordelingen|votes)\b", re.I)
IN_BRACKETS = re.compile(r"\(\s*(?P<n>\d{1,3}(?:[., ]\d{3})+|\d+(?:[.,]\d)?)\s*(?P<k>[kKmM])?\+?\s*\)")
TAKES = re.compile(r"(?<![\w:])(?:(\d{1,2}) ?(?:h|hrs?|hours?|std\.?)(?: ?(\d{1,2}) ?(?:m|mins?|minutes?|min\.)?)?)(?![\w/])", re.I)
STOPS = re.compile(r"\b(non-?stop|direct(?: flight)?|direktflug)\b|\b(\d) (?:stops?|changes?|transfers?|layovers?|stopps?|umstiege?)\b", re.I)
CLOCKS = re.compile(r"\b\d{1,2}[:.]\d{2}\s?(?:[ap]\.?m\.?)?\s*(?:–|-|—|to|→)\s*\d{1,2}[:.]\d{2}\s?(?:[ap]\.?m\.?)?(?:\s?\+\d)?", re.I)
# what stands on such a thing and is not its name
NOISE = re.compile(r"(?:add(?:ed)? to|save|saved|select|view|see|show|quick|compare|buy|shop|book|choose|check|more|read|learn|watch|share|hide|remove|in den|auf die|zum|apply|easy apply|details?|image|photo|slide|next|previous|new|neu|best ?seller|bestseller|limited|deal|sale|top|guest favou?rite|overall pick|popular|"
                   r"only \d+|\d+\+? (?:bought|sold|people|left|watching|views?)|free|posted|just posted|today|in stock|options?|from|under|over|up to|list|price|was|now|save up|ships?|delivery|get it|arrives|round trip|one way|per|an? (?:night|month|year|week|day|hour|person)|total|sponsored|ad|anzeige|exclusive|♡)\b[^\n]{0,40}|\W*", re.I)
# of those, what a link says that is a name all the same: "New Balance 574", "Top hat"
NAMES = re.compile(r"(?:new|top|popular|sale|deal|free|price|photo|image|under|over|from|now|today|total|delivery|book|slide|exclusive|limited|share|list|check|watch|shop)\b(?: [^\n]*)?", re.I)
# what is written on a link for those who hear the page and do not see it, and is no part of the name
NEW_TAB = r"\(?(?:opens (?:in )?(?:an? )?new (?:window|tab)(?: or (?:window|tab))?|(?:wird in|öffnet) (?:einem |ein |einen )?neue[mns]? (?:fenster|tab)(?: geöffnet)?)\)?"
HEARD = re.compile(rf"^(?:sponsored ad|gesponserte anzeige)\s*[-–]\s*|^full details of (?=\w)|\s*[-–,(]?\s*{NEW_TAB}\.?$", re.I)
ADVERT = re.compile(r"/aclk\?|/sspa/", re.I)
GHOST = re.compile(r"shop on \w+", re.I)         # an auction site puts such a thing with a price before the first one, and hides it
SURELY = re.compile(r"(?:add to (?:cart|basket|bag|wish ?list|list|compare)|in den warenkorb|buy(?: it)? now|select(?: (?:flight|room|dates|options?))?|view (?:deal|details|item|offer|all)|see (?:more|details|options|availability|all).*|show (?:more|all).*|quick (?:view|look|shop)|save|compare|details|book(?: now)?|apply(?: now)?|easy apply|new|sale|"
                    r"best ?seller|sponsored|ad|anzeige|guest favou?rite|overall pick|more info|learn more|read more|next|previous|\d+(?:[.,]\d+)*[km]?\+? (?:reviews?|ratings?|bought.*)|\d stars? (?:& up|and up).*|(?:any |buy )\d+ for .*|rest of .+ shelf|exceptional|wonderful|fabulous|superb|excellent|very good|good|pleasant|hervorragend|fabelhaft|sehr gut|(?:premium|express|gratis|kostenlose[rn]?)[- ]?(?:versand|lieferung)|price, product page.*|\+ ?\d+ (?:(?:more|other) )?(?:colou?rs?|sizes?|styles?|patterns?|options?)\b.*|(?:(?:user|customer|average) )?rating,? \d.*|(?:mon|tue|wed|thu|fri|sat|sun)\w*,? [a-z]{3,9}\.? \d{1,2}|" + NEW_TAB + r"|non-?stop|direct|\d (?:stops?|changes?|umstiege?)|\W*)", re.I)
ELSE = re.compile(r"(?:(?:customers|people|others|shoppers) (?:\w+ )*?also|(?:recommended|more|picked|inspired|suggested|chosen) (?:for you|by your|to consider|like this|items like)|(?:products |items )?related(?: to| items| products| searches)?|you (?:may|might) (?:also )?like|(?:your )?recently viewed|similar (?:items|products|listings|jobs|homes|stays)|"
                  r"frequently bought|(?:das könnte|kunden|ähnliche|zuletzt angesehen)|vous aimerez|también te puede)[^\n]{0,60}", re.I)
FOUND = re.compile(r"(?:(?:all |search |your |more )?results(?: for .+)?|(?:suchergebnisse|ergebnisse|résultats|resultados)\b.*|\d[\d.,]* (?:results|items|products|treffer|homes|jobs|flights)\b.*)", re.I)
IGNORED = re.compile(r"(?:utm_\w+|ref_?\w*|qid|sr|sprefix|crid|pf_rd_\w+|pd_rd_\w+|_encoding|gclid|fbclid|msclkid|dib\w*|spm|scm|algo_\w+|trk\w*|tracking\w*|from|src|source|position|pos|_trk\w*|hash|amdata|itmprp|itmmeta|epid|_skw|psc|th|sp_csd|click\w*|impression\w*|session\w*|search_id|federated\w*)$", re.I)
TAG = re.compile(r"\b(?:price|preis|prix|precio|from|ab|now|only|just|total|sale|bid|deal|was|list|save|over|above|orders?|delivery|shipping|versand|starting|payments?|offers?|options?)\b", re.I)
BOXES = {"ListItem", "DataItem", "TreeItem", "Group"}


UPTO = re.compile(rf"[^\S\n]?[-–—][^\S\n]?(?P<n>{FIGURE})(?P<k>{BIG})?(?=[^\S\n]*(?:$|\n|/|per\b|an?\b|p\.?a\b))")
MOST = re.compile(r"(?:\bup to|\bbis zu|\bjusqu'à|\bhasta)\s*$", re.I)
WHOLE = re.compile(r"\s*(?:in )?total\b", re.I), re.compile(r"\btotal:?\s*$", re.I)


def amount(text):
    """"1,299.99", "1.299,99", "1 299", "1.299": what is behind the last mark is cents, unless it is three figures."""
    text = re.sub(r"[ \u00a0\u202f'’]", "", text)
    if re.match(r"\d{1,2}(?:,\d{2})+,\d{3}", text):         # "1,24,999" in India
        text = text.replace(",", "")
    if re.match(r"0[.,]\d{3}", text):
        return float(text.replace(",", "."))    # "$0.125"
    m = re.fullmatch(r"(.*?)(?:[.,](\d{1,2}))?", text)
    return float(re.sub(r"\D", "", m[1]) + "." + (m[2] or "0"))


def many(m):
    """"12,345", "12.345", "2.1k" people."""
    return round(float(m["n"].replace(",", ".")) * (1e3 if m["k"] in "kK" else 1e6)) if m["k"] else int(re.sub(r"\D", "", m["n"])) if not re.search(r"[.,]\d$", m["n"]) else None


def one_line(a, b):
    return min(a[3], b[3]) - max(a[1], b[1]) > .4 * min(a[3] - a[1], b[3] - b[1])


def card_words(text):
    """Keep fixed thousands separators in prices distinct from spaces before a quantity."""
    if "\u00a0" in text or "\u202f" in text:
        text = MONEY.sub(lambda m: re.sub(r"(?<=\d)[\u00a0\u202f](?=\d{3}(?!\d))", "", m[0]), text)
    return " ".join(text.split())


def pieces(rows):
    """The words on a thing, each once: a control and the text in it say the same, and a price is often cut into "$", "64" and "99"."""
    out = []
    for n, r in enumerate(rows):
        label = card_words(str(r["label"]))
        if not label or r["role"] in ("Edit", "ComboBox", "CheckBox", "RadioButton", "Slider", "Spinner"):
            continue
        if r["role"] != "Text":                 # a box around words that follow by themselves
            under = " ".join(" ".join(x["label"].split()) for x in rows[n + 1:n + 40] if x["role"] == "Text" and x["label"] and pages.inside(x["at"], r["at"]))
            if under and letters(label) and letters(label) in letters(under):
                continue
        last = out[-1] if out else None
        if last and last[0].casefold() == label.casefold():
            continue
        if r["role"] == "Text" and (m := MONEY.search(label)) and len(re.findall(r"[^\W\d_]{2,}", label[:m.start()])) > 2 and not TAG.search(label):
            label = MONEY.sub("", label)        # a sentence with a sum in it is no price tag
        if last and one_line(last[1], r["at"]) and -3 <= r["at"][0] - last[1][2] <= 6:
            if re.fullmatch(SIGN, last[0]) and re.fullmatch(FIGURE + "[.,]?", label) or re.search(rf"{SIGN} ?\d[\d.,]*[.,]$", last[0]) and re.fullmatch(r"\d\d", label):
                out[-1] = [last[0] + label, box([last[1], r["at"]])]
                continue
            # "64" and a small "99" beside its top
            if re.fullmatch(rf"{SIGN} ?\d{{1,3}}(?:[.,]\d{{3}})*", last[0]) and re.fullmatch(r"\d\d", label) and (r["at"][3] - r["at"][1] < .85 * (last[1][3] - last[1][1]) or r["at"][3] < last[1][3] - 2 and r["at"][1] < last[1][1]):
                out[-1] = [f"{last[0]}.{label}", box([last[1], r["at"]])]
                continue
        out.append([label, r["at"]])
    return out


def letters(text):
    return re.sub(r"[\W_]+", "", text.casefold())


def box(boxes):
    return min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)


def prices(text, spots=()):
    """Every price in these words, told apart: dict(value, money, kind, per, at), kind one of now, old, unit, post, aside, limit.
    spots: (where a piece begins in the text, its box), to know which prices stand together."""
    out, taken, where = [], 0, lambda n: next((b for start, b in reversed(spots) if start <= n), None)
    for m in MONEY.finditer(text):
        if m.start() < taken:
            continue
        times = lambda k: 1 if not k else 1e3 if k in "kK" else 1e6
        sign, value = m["s"] or m["s2"], round(amount(m["n"] or m["n2"]) * times(m["k"] or m["k2"]), 2)
        sign = re.sub(r"\s", "", sign)
        sign = SAME.get(sign, SAME.get(sign.upper(), sign))
        front, back = text[max(0, m.start() - 60):m.start()], text[m.end():m.end() + 40]
        near = front.rsplit("\n", 2 if front.endswith("\n") else 1)[-2 if front.endswith("\n") and front.count("\n") > 1 else -1] if front.strip() else ""
        near = near.rstrip("( ") + " "
        alike = next((name for name, rule in AFTER if rule.match(back)), "")
        p = dict(value=value, money=sign, per=alike, at=where(m.start()), span=m.span(), start=False, upto=None, text=m[0], odd=strange(text, m, spots), vague=sign in ("$", "£") and bool(re.fullmatch(r"[1-9]\.\d{3}", m["n"] or m["n2"])), apart=bool(out) and worded(text[out[-1]["span"][1]:m.start()]))
        between = text[out[-1]["span"][1]:m.start()] if out else ""
        if out and out[-1]["per"]:              # "$38K/yr - $45K/yr"
            between = SPANS[out[-1]["per"]].sub("", between, count=1)
        if out and TO.fullmatch(between) and out[-1]["money"] == sign and out[-1]["kind"] == "now" and value > out[-1]["value"]:
            out[-1].update(upto=value, per=alike or out[-1]["per"], span=(out[-1]["span"][0], m.end()))
            continue
        unit = UNIT.match(back)
        # words on the line above are about this price only if they are nothing else but its label: "Coupon", but not "20% off" and "Free delivery"
        own = near.strip() if near.strip() and not text[text.rfind("\n", 0, m.start()) + 1:m.start()].strip("( ") else ""
        label = bool(own) and not LABEL.fullmatch(own)
        p["kind"] = ("post" if BY_POST.match(back) or FOR_POST.search(near) and not label else "unit" if unit or IS_UNIT.search(near) else "old" if WAS.search(near) else
                     "old" if WAS_BEHIND.match(back) else "aside" if ASIDE.search(near) and not label or BEHIND.match(back) else "each" if SINGLE.match(back) else "now")
        if label and p["kind"] == "now" and ASIDE.search(near) and "%" not in own and len(own.split()) < 4:
            p["odd"] = True                  # "Plus" and "$8" below it: perhaps
        # "$38-45k a year", "$38,000 - 45,000": the sign stands there only once
        if m["s"] and p["kind"] == "now" and (up := UPTO.match(back)):
            top = round(amount(up["n"]) * times(up["k"]), 2)
            if up["k"] and not m["k"] and value < 1000:
                p["value"] = value = value * times(up["k"])
            if top > value:
                taken = m.end() + up.end()
                p.update(upto=top, span=(m.start(), taken), per=next((name for name, rule in AFTER if rule.match(text[taken:taken + 40])), ""))
        if p["kind"] == "unit":
            p["text"] = m[0] + (re.sub(r"\s+", " ", unit[0]) if unit else "")
        p["whole"] = bool(WHOLE[0].match(back) or WHOLE[1].search(near))
        if p["kind"] == "now" and not p["upto"] and MOST.search(near):
            p["kind"] = "aside"                 # "Up to $70,000 a year": how little it can be is not said
        p["start"] = bool(FROM.search(near)) and p["kind"] == "now"
        out.append(p)
    return out


LABEL = re.compile(rf"\+?\s*(?:(?:you |extra )?sav(?:e|ings?)|spare|coupon|deposit|cash ?back|taxes|(?:taxes and |booking |service )?fees?|checked bag|trade.?in(?: value)?|(?:used|new|refurbished|renewed|offers) from|(?:standard |estimated |est\.? )?{POSTS}(?: (?:costs?|fee|from))?)\s*:?", re.I)


def worded(text):
    """Is there a word in it that says something else than that this is the price?"""
    return bool(re.search(r"[^\W\d_]", PLAIN.sub(" ", WAS.sub(" ", MONEY.sub(" ", text)))))


def strange(text, m, spots):
    """Does the line of this price name something of its own: "Large $24", "Checked bag €35"? The pieces right beside it are the same line."""
    a, b = text.rfind("\n", 0, m.start()) + 1, (text + "\n").index("\n", m.end())
    n = next((n for n in range(len(spots) - 1, -1, -1) if spots[n][0] <= m.start()), None)
    if n is not None:
        at = spots[n][1]
        if n and one_line(spots[n - 1][1], at) and -3 <= at[0] - spots[n - 1][1][2] < 12:
            a = spots[n - 1][0]
        if n + 1 < len(spots) and one_line(spots[n + 1][1], at) and -3 <= spots[n + 1][1][0] - at[2] < 12:
            b = text.index("\n", spots[n + 1][0]) if "\n" in text[spots[n + 1][0]:] else len(text)
    return worded(text[max(a, m.start() - 300):min(b, m.end() + 300)])          # a line of thousands of prices would be read once for each of them


def costs(found):
    """(price, old price, is it clear) out of what prices() found."""
    if any(p["kind"] == "now" for p in found):
        found = [p for p in found if p["kind"] != "each"]
    else:
        found = [dict(p, kind="now") if p["kind"] == "each" else p for p in found]
    seen, plain = set(), []
    olds = [p for p in found if p["kind"] == "old"]
    for p in found:
        if p["kind"] == "now" and (p["money"], p["value"], p["per"]) not in seen and not (any(o["value"] == p["value"] and o["money"] == p["money"] for o in olds) and any(q["kind"] == "now" and q["money"] == p["money"] and q["value"] < p["value"] for q in found)):     # "149 €, lowest price in 30 days: 149 €" is what it costs
            seen.add((p["money"], p["value"], p["per"]))
            plain.append(p)
        elif p["kind"] == "now" and not p["odd"] and (twin := next((q for q in plain if q["odd"] and (q["money"], q["value"], q["per"]) == (p["money"], p["value"], p["per"])), None)):
            plain.remove(twin)                  # in the long name of its link it stood among other words, and here by itself
            plain.append(p)
    # the same amount once with "a night" behind it and once without is one price
    plain = [p for p in plain if p["per"] or not any(q is not p and q["per"] and q["value"] == p["value"] and q["money"] == p["money"] for q in plain)]
    if any(p["odd"] for p in plain) and not all(p["odd"] for p in plain):
        plain = [p for p in plain if not p["odd"]]              # "€189" and "Checked bag €35". What was left out still counts as the lowest one on it
    whole = [p for p in plain if not p["per"]]
    if whole and len(whole) < len(plain) and not olds and len(whole) == 1 and len(plain) == 2 and plain[0] is whole[0] and beside(*plain) and plain[1]["value"] < plain[0]["value"] <= 3 * plain[1]["value"] and (not plain[0]["at"] or not plain[1]["at"] or one_line(plain[0]["at"], plain[1]["at"])):
        pass                                    # "$180 $142 night" on one line: the first one is struck through. "£600", and "£80 a month" below it, is something else
    elif whole and len(whole) < len(plain) and (all(p["whole"] for p in whole) or any(p["per"] == "night" for p in plain)):
        plain = [p for p in plain if p["per"]]  # "$92 night, $276 total"
    elif whole:
        plain = whole                           # "$799, or $33 a month"
    if not plain:
        return None, olds[0] if olds else None, True
    if len({p["per"] for p in plain}) > 1 and not whole:
        plain = [p for p in plain if p["per"] == plain[0]["per"]]           # "£920 a month, £212 a week"
    if len(plain) == 1:
        old = max((o for o in olds if o["money"] == plain[0]["money"] and o["value"] > plain[0]["value"]), key=lambda o: o["value"], default=None)
        return plain[0], old, not plain[0].get("vague")        # "$3.499" is three and a half dollars at a petrol station, and thousands in Buenos Aires
    if len(plain) == 2 and not olds and plain[0]["money"] == plain[1]["money"] and beside(*plain) and not plain[1]["apart"] and (not plain[0]["odd"] or plain[0]["at"] == plain[1]["at"]):
        less, more = sorted(plain, key=lambda p: p["value"])
        if more["value"] <= 10 * less["value"] and not less["start"] and not less["upto"] and not more["upto"]:
            return less, more, not (less.get("vague") or more.get("vague"))
    return plain[0], olds[0] if olds else None, False


def beside(a, b):
    """Do two prices stand together, on one line or right below each other? Only then one can be the old one of the other."""
    if not a["at"] or not b["at"]:
        return True
    p, q = a["at"], b["at"]
    high = max(p[3] - p[1], q[3] - q[1])
    return max(p[1], q[1]) - min(p[3], q[3]) < .8 * high and max(p[0], q[0]) - min(p[2], q[2]) < 60


def rated(text):
    """(rating, out of, how many people), each None if it is not there."""
    all_ = [rule.search(text) for rule in RATED]
    m = next((m for m in all_ if m), None)
    if not m:
        return None, 5, None
    # the four stars of a hotel are its class: "4 out of 5", and "Scored 8.7" from its guests
    if m is all_[0] and m["r"].isdigit():
        m = all_[1] or next((x for x in all_[2:] if x and not x["r"].isdigit()), m)
    value = float(m["r"].replace(",", "."))
    out_of = int(m.groupdict().get("o") or (5 if value <= 5 and "." in m["r"].replace(",", ".") or value <= 5 and re.search("[★⭐]", m[0]) else 10))
    if value > out_of:
        return None, 5, None
    # "8.7 Excellent, 1,234 reviews" and "4.6 (1,234)": how many it were stands behind it, or in the link right after
    back = text[m.end():m.end() + 60]
    n = VOTES.search(text) or IN_BRACKETS.search(back) or re.match(r"\s*(?:stars?|sternen?)?\s*(?P<n>\d{1,3}(?:[.,]\d{3})+|\d+)(?P<k>[kK])?\s*(?:\n|$)", back)
    return value, out_of, many(n) if n else None


@functools.lru_cache(4096)
def home(address, base=""):
    """The address without what only says where he came from. An advert's own address has the real one in it."""
    address = urljoin(base, address) if base else address
    for _ in range(2):
        inner = next((v for k, v in parse_qsl(urlsplit(address).query) if k in ("url", "u", "adurl", "dest", "redirect", "target") and ("/" in v)), None)
        address = urljoin(address, unquote(inner)) if inner else address
    p = urlsplit(address)
    path = re.sub(r"/(?:ref=|;)[^/]*", "", p.path).rstrip("/")
    asin = re.search(r"/(?:dp|gp/product|itm)/((?=\w*\d)\w+)(?=/|$)", path)          # what stands in front of it is only its name, and that changes
    rest = urlencode(sorted((k, v) for k, v in parse_qsl(p.query) if not IGNORED.match(k)))
    return p.netloc.casefold().removeprefix("www.") + (asin[0] if asin else path) + ("?" + rest if rest else "")


@functools.lru_cache(4096)
def shape(address):
    """The form of an address: things of one list share it, whatever they are called."""
    host, _, rest = home(address).partition("/")
    path, _, query = rest.partition("?")
    steps = path.split("/")
    part = lambda n, x: "-" if re.search(r"[-_%+]", x) or n and n == len(steps) - 1 and not re.search(r"\d", x) else "#" if re.search(r"\d", x) else x if len(x) < 9 else "-"
    return host, tuple(part(n, x) for n, x in enumerate(steps)), tuple(k for k, _ in parse_qsl(query))


def leads(row):
    to = str(row.get("value") or "")
    return row["role"] == "Hyperlink" and bool(to) and not re.match(r"(?:javascript|mailto|tel):", to) and not to.endswith("#")


MEASURE = re.compile(r"\d[\d.,]* ?(?:pts|points|m?g|kg|[mc]?l|oz|lbs?|pcs|pieces|st|stück|miles|km|bids?|beds?)\.?", re.I)


def proper(label):
    """Can this be what a thing is called?"""
    text = " ".join(label.split())
    bare = MONEY.sub("", text)
    return len(re.findall(r"[^\W\d_]", bare)) > 1 and len(text) < 300 and not SURELY.fullmatch(text) and not AD.fullmatch(text) and not SOLD.fullmatch(text) and not MEASURE.fullmatch(text) and not re.fullmatch(r"(?:under|over|from|to|up to|and up|unter|bis|ab|von|about|\W)+", bare.strip(), re.I)


def says(label):
    """Is there something to compare in it?"""
    return bool(MONEY.search(label) or TAKES.search(label) or any(rule.search(label) for rule in RATED[:5]))


def named(rows, title):
    """(its name, the row that carries it)"""
    link = title if title is not None and title["role"] != "Text" and proper(title["label"]) else None
    if link and says(link["label"]) and not any(says(r["label"]) for r in rows if not pages.inside(r["at"], link["at"])):
        link = None                             # one link around all of it. Otherwise it only has a sum in its name: "Gift card $50"
    # one that describes in a sentence of its own what is written inside it
    wraps = lambda x: len({r["label"] for r in rows if r["role"] == "Text" and pages.inside(r["at"], x["at"]) and letters(r["label"]) not in letters(x["label"])}) > 1
    if link and wraps(link):
        link = None
    if not link:
        here = [r for r in rows if leads(r) and proper(r["label"]) and not says(r["label"]) and not NOISE.fullmatch(r["label"]) and not wraps(r)]
        link = max(here, key=lambda r: len(r["label"]), default=None)
    if not link:                                # the only link that is not about doing something
        here = {home(r["value"]): r for r in rows if leads(r) and proper(r["label"]) and not says(r["label"]) and NAMES.fullmatch(r["label"].strip()) and len(r["label"].split()) > 1 and not wraps(r)}
        link = next(iter(here.values())) if len(here) == 1 else None
    if link:
        return " ".join(link["label"].split()), link
    for soft in (False, True):
        for r in rows:
            label = " ".join(r["label"].split())
            if r["role"] == "Text" and proper(label) and not says(label) and not CLOCKS.search(label) and not FREE.search(label) and not STOPS.fullmatch(label) and (soft or not NOISE.fullmatch(label)):
                return label, title if title is not None and leads(title) else next((x for x in rows if leads(x)), r)
    # one link around all of it, that says everything in one go
    r = next((r for r in rows if r["role"] != "Text" and proper(r["label"])), None)
    if r:
        label = " ".join(r["label"].split())
        ends = [m.start() for rule in (MONEY, TAKES, *RATED[:5]) for m in [rule.search(label)] if m]
        name = re.sub(r"(?:\W|\b(?:from|ab|sponsored|was|now|rated|rating)\b)+$", "", label[:min(ends, default=len(label))], flags=re.I)
        name = re.sub(r"^(?:sponsored\W+|(?:ad|new)\s*[·•|:!–-]\s*)", "", name, flags=re.I)
        if proper(name):
            return name[:200], r
    return "", None


BIDS = re.compile(r"\b\d[\d.,]* (?:bids?|gebote?|enchères?|pujas?|lances?)\b|\b(?:current|starting) bid\b|\baktuelles gebot\b", re.I)
AT_ONCE = re.compile(r"\bbuy it now\b|\bbuy now\b|\bsofort.?kaufen\b|\bachat immédiat\b|¡?\bcómpralo ya\b|\bcompralo subito\b", re.I)


def read_card(rows, title=None, edge=None):
    """One thing from its rows. Gives the item and whether all of it was clear."""
    parts = pieces(rows)
    text, spots = "", []
    for label, at in parts:
        spots.append((len(text), at))
        text += label + "\n"
    name, link = named(rows, title)
    # what its name says about money and hours is about something else: "Gift card $50", "24 h candle". Only if the rest says it too
    if link is not None and name == " ".join(link["label"].split()):
        line = card_words(link["label"])
        text = text.replace(line + "\n", " " * len(line) + "\n")
    found = prices(text, spots)
    price, old, clear = costs(found)
    stars, scale, votes = rated(text)
    takes, stops, clocks = TAKES.search(text), STOPS.search(text), CLOCKS.search(text)
    post = next((p["value"] for p in found if p["kind"] == "post"), None)
    free, m = None, FREE.search(text)
    if m:
        line = text[m.start():(text + "\n").index("\n", m.end())]
        more = re.match(r"(?:\n[^\n]{0,24})?\n(?:on|over|for|ab|with) [^\n]*", text[m.start() + len(line):])
        line += more[0].replace("\n", " ") if more and MONEY.search(more[0]) else ""        # "FREE delivery", "Thu, Dec 31" and "on $35 of items" stand below each other
        limit = next(iter(prices(line)), None)
        free = True if not CONDITION.search(line) and not limit else (True if limit and price and limit["money"] == price["money"] and price["value"] >= limit["value"] else None)
    elif post is not None:
        free = post == 0
    timed = bool(clocks or stops)
    given = any(re.fullmatch(r"(?:for )?free|gratis|kostenlos|umsonst|zu verschenken|gratuite?", x.strip(), re.I) and not any(at is not other and one_line(at, other) and other[0] - at[2] < 12 and at[0] - other[2] < 12 for _, other in parts) for x, at in parts)
    clear = clear and not (given and price)     # "Free", and a price: of its neighbour, perhaps
    if given and not found:
        price = dict(value=0.0, money="", per="", upto=None, start=False, kind="now")
    address = str(link.get("value") or "") if link is not None and leads(link) else next((r["value"] for r in rows if leads(r)), "")
    around = box([r["at"] for r in rows])
    item = Item(home(address) if address else "", name, address, at=edge or around, row=link,
                rating=stars, scale=scale, reviews=votes, free=free, post=post, ad=bool(ADVERT.search(address)) or any(AD.fullmatch(x) or re.match(r"(?:Sponsored|Promoted|Ad|Anzeige)\s*[·•|:]", x) for x, _ in parts), sold=bool(SOLD.search(text)), bid=bool(BIDS.search(text) and not AT_ONCE.search(text)),
                minutes=int(takes[1]) * 60 + int(takes[2] or 0) if takes and timed else None, stops=(0 if stops[1] else int(stops[2])) if stops else None, when=" ".join(clocks[0].split()) if clocks else "",
                unit=next((p["text"] for p in found if p["kind"] == "unit"), ""))
    if price:
        lows = [p["value"] for p in found if p["kind"] == "now" and p["money"] == price["money"] and p["per"] == price["per"]]
        item = replace(item, price=price["value"], money=price["money"], per=price["per"], upto=price["upto"], start=price["start"], low=min(lows + [price["value"]]), sure=clear, old=old["value"] if old and old["money"] == price["money"] else None)
    return item, clear


# ---- what belongs together ---------------------------------------------------------------
def boxed(rows):
    """Things that the page itself keeps in a box each: entries of a list, or one link around all of it. Several sizes, several families."""
    kinds = {}
    for n, r in enumerate(rows):
        if r["role"] not in BOXES and not (r["role"] == "Hyperlink" and leads(r)):
            continue
        end = n + 1
        while end < len(rows) and pages.inside(rows[end]["at"], (r["at"][0] - 9, r["at"][1] - 9, r["at"][2] + 9, r["at"][3] + 9)):
            end += 1
        if end - n > 2 or says(r["label"]) and proper(r["label"]):
            kinds.setdefault(r["role"], []).append((n, end, r["at"]))
    for role, some in kinds.items():
        some.sort(key=lambda x: x[2][2] - x[2][0])
        pile = []
        for x in some + [None]:
            if pile and (x is None or (x[2][2] - x[2][0]) - (pile[-1][2][2] - pile[-1][2][0]) > 4):
                pile.sort()
                yield [(rows[a:b], rows[a] if role == "Hyperlink" else None, at) for n, (a, b, at) in enumerate(pile) if not n or a >= pile[n - 1][1]]
                pile = []
            pile.append(x)


def titled(rows):
    """Things without a box of their own: what stands around links of one form, or around whatever comes at the same place before each price."""
    leading = collections.Counter(home(r["value"]) for r in rows if leads(r))
    kinds, anchors = {}, [n for n, r in enumerate(rows) if r["role"] == "Text" and MONEY.search(r["label"])]
    after, before = {}, {}
    k = 0
    for n in range(len(rows)):
        while k < len(anchors) and anchors[k] <= n:
            k += 1
        after[n] = anchors[k] if k < len(anchors) else None
        before[n] = anchors[k - 1] if k and anchors[k - 1] != n else None
    back, last = {}, {}
    for n in range(len(rows) - 1, -1, -1):
        r = rows[n]
        a = after[n]
        if a != last.get("a"):
            back, last["a"] = {}, a
        link = leads(r)
        if not (link or r["role"] == "Text") or not proper(r["label"]) or says(r["label"]) and not link:
            continue
        kind = "link" if link else "text"
        if link:
            kinds.setdefault(("form", shape(r["value"])), []).append(n)
            if leading[home(r["value"])] > 1:   # its picture leads there too. The dots for its other colours do not
                kinds.setdefault(("form", shape(r["value"]), "twice"), []).append(n)
        p = before[n]
        if p is not None and 0 < n - p < 5:         # names below their prices: behind the last price stands one more
            kinds.setdefault(("below", kind, round((r["at"][0] - rows[p]["at"][0]) / 4), round((r["at"][1] - rows[p]["at"][1]) / 40)), []).append(n)
        if a is not None and a - n < 30:
            back[kind] = back.get(kind, 0) + 1
            if back[kind] < 5:
                kinds.setdefault(("before", kind, back[kind]), []).append(n)
            if not NOISE.fullmatch(r["label"]):
                kinds.setdefault(("beside", kind, round((r["at"][0] - rows[a]["at"][0]) / 4), round((r["at"][1] - rows[a]["at"][1]) / 40)), []).append(n)
    for (how, *_), heads in kinds.items():
        heads.sort()
        if how == "form":                       # the picture and the name lead to the same place, and stand together
            once = []
            for n in heads:
                if once and home(rows[once[-1]]["value"]) == home(rows[n]["value"]) and n - once[-1] < 25:
                    if len(rows[n]["label"]) > len(rows[once[-1]]["label"]):
                        once[-1] = n
                    continue
                once.append(n)
            heads = once
        if len(heads) > 1:
            yield cut_up(rows, heads)


def cut_up(rows, heads):
    """Where one ends and the next begins: there, where the boxes around both are smallest, and at about the same height above each name."""
    size = lambda b: (b[2] - b[0] + 8) * (b[3] - b[1] + 8)

    def cost(a, b):
        """What each cut between the names a and b would come to."""
        gap = [r["at"] for r in rows[a + 1:b]]
        left, right = [rows[a]["at"]], [rows[b]["at"]]
        for x in gap:
            left.append(box([left[-1], x]))
        for x in reversed(gap):
            right.append(box([right[-1], x]))
        right.reverse()
        return [size(x) + size(y) for x, y in zip(left, right)]
    first, tables = [], [cost(a, b) if b - a < 200 else None for a, b in zip(heads, heads[1:])]
    lift = lambda b, cut: rows[b]["at"][1] - min(r["at"][1] for r in rows[cut:b + 1])
    for (a, b), t in zip(zip(heads, heads[1:]), tables):
        first.append(a + 1 + min(range(len(t)), key=t.__getitem__) if t else b)
    usual = statistics.median_low([lift(b, cut) for b, cut in zip(heads[1:], first)])
    cuts = []
    for (a, b), t, cut in zip(zip(heads, heads[1:]), tables, first):
        near = [n for n in range(len(t)) if t[n] <= 1.25 * min(t)] if t else []
        if near and rows[b]["at"][0] >= rows[a]["at"][2] - 4 and abs(rows[b]["at"][1] - rows[a]["at"][1]) < 60:      # beside each other: what stands in the column of the next one is not of this one
            other = next((n for n in range(len(t) - 1) if rows[a + 1 + n]["at"][0] >= rows[b]["at"][0] - 4), len(t))
            near = [n for n in near if n <= other] or near
        cuts.append(a + 1 + min(near, key=lambda n: (abs(lift(b, a + 1 + n) - usual) > 14, t[n])) if near else cut)
    begin, h = heads[0], rows[heads[0]]["at"]
    column = max(rows[n]["at"][0] for n in heads) - min(rows[n]["at"][0] for n in heads) < 5
    spans = [box([r["at"] for r in rows[a:b]]) for a, b in zip(cuts, cuts[1:])] or [box([r["at"] for r in rows[heads[0]:cuts[0]]])]
    wide, high = 9999 if column else max(b[2] - b[0] for b in spans), statistics.median_high([b[3] - b[1] for b in spans])
    # as wide as they are on the page, not only as what is written in them: the last one may say more than the others
    at = sorted({rows[n]["at"][0] for n in heads})
    wide = max(wide, min((b - a for a, b in zip(at, at[1:]) if b - a > 100), default=0) - 12)
    while begin and h[1] - usual - 4 <= rows[begin - 1]["at"][1] and rows[begin - 1]["at"][0] >= h[0] - wide and rows[begin - 1]["at"][2] <= h[0] + wide + 8 and rows[begin - 1]["at"][3] <= h[1] + high:
        begin -= 1
    end, h = heads[-1] + 1, rows[heads[-1]]["at"]
    while end < len(rows) and h[1] - usual - 8 <= rows[end]["at"][1] and rows[end]["at"][3] <= h[1] - usual + 1.35 * high and h[0] - wide <= rows[end]["at"][0] and rows[end]["at"][2] <= h[0] + wide + 8:
        end += 1
    edges = [begin] + cuts + [end]
    return [(rows[a:b], rows[n], None) for a, b, n in zip(edges, edges[1:], heads)]


def tried(rows, groups, known=None):
    """How well does this way of cutting it up come out? (points, items)"""
    each, known = [], {} if known is None else known          # many ways to cut it up have most of the things in common
    for group in groups:
        key = id(group[0][0]) if group[0] else 0, len(group[0]), id(group[1]), group[2]
        if key not in known:
            known[key] = read_card(*group)
        each.append((group, *known[key]))
    # what only stands at the same place as the names, before the first or after the last
    while len(each) > 2 and each[0][0][2] is None and any(i.price is not None for _, i, _ in each) and (end := next((n for n in (-1, 0) if each[n][1].price is None and not each[n][1].address), None)) is not None:
        each.pop(end)
    # the line of a table that says what stands below it
    if len(each) > 2 and (x := each[0][1]) and not x.address and not x.sold and x.price is x.rating is x.minutes is x.stops is None and all(i.price is not None for _, i, _ in each[1:]):
        each.pop(0)
    if len(each) < 2:
        return 0, []
    groups, items, clear = zip(*each)
    items = list(items)
    priced = sum(i.price is not None for i in items) >= .5 * len(items)
    # a sum that only stands in what one of them is called, while the others have a price of their own
    sole = [bool(i.price) and not any(r["role"] == "Text" and MONEY.search(r["label"]) for r in some) for i, (some, _, _) in zip(items, groups)]
    if any(sole) and (not priced or sum(sole) < .5 * sum(i.price is not None for i in items)):
        items = [replace(i, price=None, old=None, low=None, name=" ".join(i.row["label"].split()) if i.row else i.name) if x else i for i, x in zip(items, sole)]
    coins = {(i.money, i.per) for i in items if i.price}
    items = [replace(i, money=next(iter(coins))[0], per=next(iter(coins))[1]) if i.price == 0 and not i.money and len(coins) == 1 else i for i in items]        # "Free" among prices in pounds
    good = bad = 0
    jobs = all(g[2] for g in groups) and priced and all(i.per in ("hour", "year") for i in items if i.price)
    for i, ok in zip(items, clear):
        full = i.name and (i.price is not None or not priced and (i.rating is not None or i.minutes is not None))
        good += bool(full and ok)
        unpaid = not full and i.name and priced and jobs         # many jobs do not say what they pay
        good += .5 * bool(unpaid)
        bad += .4 if full and not ok else 0 if full or unpaid else .25 if i.name else 1
    # two names that lead to pages of the same form are two things, and one of them has no price and hides in the other
    for some, _, _ in groups:
        links = [(home(r["value"]), r) for r in some if leads(r)]
        twice = collections.Counter(h for h, _ in links)
        # the dots for its other colours lead there too, but only once, and are called "Red"
        forms = {(shape(r["value"]), h) for h, r in links if proper(r["label"]) and not says(r["label"]) and (twice[h] > 1 or len(r["label"].split()) > 1)}
        bad += len(forms) > len({f for f, _ in forms})
    names = len({(i.name, i.address, i.when, i.price) for i in items})
    if names < .7 * len(items) or len({(i.name, i.when) for i in items}) < max(2, min(8, .6 * len(items))):          # "Paperback, Kindle, Paperback" are no names
        return 0, []
    held = {id(r) for some, _, _ in groups for r in some}
    whole = box([i.at for i in items])
    # a price that belongs to none of them, among them or in line with theirs: then these are not all, and the cheapest may be missing
    tags = [r["at"] for some, _, _ in groups for r in some if r["role"] == "Text" and MONEY.search(r["label"])]
    left, right = {b[0] // 3 for b in tags}, {b[2] // 3 for b in tags}
    forms = collections.Counter(shape(i.address) for i in items if i.address)
    wide, high = (statistics.median(i.at[k + 2] - i.at[k] for i in items) for k in (0, 1))
    others = [r["at"] for r in rows if id(r) not in held and leads(r) and proper(r["label"]) and not says(r["label"]) and any(len(shape(r["value"])[1]) == len(f[1]) for f in forms)]
    # the lower half of one whose name has scrolled out of sight is no such price
    called = lambda at: not forms or any(abs(b[0] - at[0]) < wide + 20 and abs(b[1] - at[1]) < high + 20 for b in others)
    lost = sum(1 for r in rows if r["role"] == "Text" and id(r) not in held and MONEY.search(r["label"]) and
               (pages.inside(r["at"], whole) or (r["at"][0] // 3 in left or r["at"][2] // 3 in right) and called(r["at"])))
    over = sum(1 for a, b in zip(items, items[1:]) if min(a.at[2], b.at[2]) - max(a.at[0], b.at[0]) > 20 and min(a.at[3], b.at[3]) - max(a.at[1], b.at[1]) > 20)
    odd = len(items) - max(forms.values()) if forms and max(forms.values()) >= .5 * len(items) else 0        # "Cart (2)" in front of the kettles leads somewhere else than they do
    big = sum(i.at[2] - i.at[0] > max(1.5 * wide, wide + 150) or i.at[3] - i.at[1] > max(2 * high, high + 60) for i in items)
    # a list without boxes that has scrolled a little: the price above the first name is that of the one before it, and so on down the page
    heads = [(some, title) for some, title, at in groups if at is None and title is not None]
    if len(heads) == len(groups) and max(t["at"][0] for _, t in heads) - min(t["at"][0] for _, t in heads) < 5:
        above = [all(r["at"][3] <= t["at"][1] + 4 for r in some if r["role"] == "Text" and MONEY.search(r["label"])) and not any(MONEY.search(r["label"]) for r in some[next(n for n, r in enumerate(some) if r is t):] if r["role"] == "Text") and any(r["at"][1] >= t["at"][3] - 2 and r["role"] == "Text" for r in some) for (some, title), i in zip(heads, items) if i.price is not None for t in [next((r for r in some if r is i.row), title)]]
        if above and sum(above) > .5 * len(above):
            return 0, []
    elif len(heads) == len(groups):             # one that reaches over two columns has two prices in it
        least = min(i.at[2] - i.at[0] for i in items)
        items = [replace(i, sure=False) if i.at[2] - i.at[0] > 1.8 * least else i for i in items]
    points = good - bad - lost - odd - big - 2 * over
    return points * abs(points) / len(items), items            # one that comes out even is better than one with more in it


PAGING = re.compile(r"(?:(?:go to|current(?:ly on)?|results?|search|to|ir para a|zur) )*(?:(?:page|seite|página|pagina),? )?(\d{1,4})\b(?:,? (?:current|page).*)?|(?:(?:go to|zur|to) )?(?:the )?(?:next|previous|nächste|vorherige|suivant|précédent|seguinte|siguiente|anterior)\b[^\n]{0,24}|[\W_]*", re.I)


def unpaged(rows):
    """Without the numbers of the pages under the list: they would be taken for a part of the last thing in it."""
    end = max((r["at"][3] for r in rows if r["role"] == "Text" and MONEY.search(r["label"])), default=None)
    if end is None:
        return rows
    level, drop = {}, set()
    for r in rows:
        if r["at"][1] >= end - 4 and (m := PAGING.fullmatch(" ".join(r["label"].split()))):
            level.setdefault((r["at"][1] + r["at"][3]) // 24, []).append((r, m[1] and r["role"] in ("Hyperlink", "Button") and int(m[1])))
    for some in level.values():
        ns = {n for _, n in some if n}
        if any(n + 1 in ns for n in ns):
            drop |= {id(r) for r, _ in some}
    return [r for r in rows if id(r) not in drop]


def cards(rows, view=None):
    """The things in the biggest list on this page, in the order of the page: [Item]. None if there is none, or it is not clear what belongs together.
    rows: Page.body, or every() for all of the page. view: (left, top, right, bottom) of what can be seen; left out, it is as large as the rows. () means that nothing is cut off."""
    # readable() folds nonbreaking spaces too. Preserve grouped prices first,
    # without running a price expression on an unbounded page label.
    def grouped(row):
        label = row["label"]
        if isinstance(label, str) and len(label) <= 1500 and ("\u00a0" in label or "\u202f" in label):
            return dict(row, label=card_words(label))
        return row
    rows = words.readable(grouped(r) for r in rows if r["at"][2] - r["at"][0] > 1 and r["at"][3] - r["at"][1] > 1 and r["role"] != "TabItem" and not r.get("win"))
    if len(rows) < 4 or not any(says(r["label"]) for r in rows):
        return None
    # a sum in what a link is called is no price where the same words stand once more without the link: headings do that
    rows = [dict(r, label=HEARD.sub("", r["label"])) if HEARD.search(r["label"]) else r for r in rows]
    links = {r["label"] for r in rows if leads(r) and MONEY.search(r["label"]) and proper(r["label"])}
    rows = [dict(r, label=MONEY.sub("", r["label"])) if r["role"] == "Text" and r["label"] in links else r for r in rows]
    # a dot or a heart that leads somewhere is no name, whatever it is called: "Red", "Save"
    rows = [dict(r, label="") if leads(r) and n + 1 < len(rows) and rows[n + 1]["role"] == "Text" and pages.inside(rows[n + 1]["at"], r["at"]) and re.fullmatch(r"[\W_]+", rows[n + 1]["label"]) and
            not (n + 2 < len(rows) and pages.inside(rows[n + 2]["at"], r["at"])) else r for n, r in enumerate(rows)]
    rows = unpaged(rows)
    # "Customers also bought" is another list, however much its things look the same
    parts, now = [], []
    for r in rows:
        if r["role"] == "Text" and (ELSE.fullmatch(r["label"]) or FOUND.fullmatch(r["label"])) and len(now) > 3:
            parts.append(now)
            now = []
        now.append(r)
    best = []
    for part in parts + [now]:
        if len(part) < 4 or ELSE.fullmatch(part[0]["label"]):
            continue
        known = {}
        tries = [tried(part, groups, known) for way in (boxed, titled) for groups in way(part)]
        points, items = max(tries, key=lambda x: (round(x[0], 3), sum(min(len(i.name), 60) for i in x[1])), default=(0, []))        # the dots for its colours fit as well as its name, and are shorter
        if points < 1.6 or points < .45 * len(items):
            continue
        had = {(i.name, i.price) for i in items}
        form = {shape(i.address) for i in items if i.address}
        for more_points, more in sorted(tries, key=lambda x: len(x[1])):         # the same ones, and at the end one more that has no price: sold out, or cut off
            if more_points > 0 and len(more) > len(items) and len(form) == 1 and had <= {(i.name, i.price) for i in more} and all(i.address for i in more) and {shape(i.address) for i in more} == form and len({home(i.address) for i in more}) == len(more):
                items = more
        best.append((points, items))
    if not best:
        return None
    best.sort(key=lambda x: -x[0])
    if len(best) > 1 and best[1][0] > .8 * best[0][0]:
        return None                             # two lists of one size: which does he mean?
    items = best[0][1]
    for r in rows:                              # the word can stand right under the link that is all of it
        if AD.fullmatch(r["label"]) and (i := next((i for i in items if i.at[0] - 4 <= r["at"][0] < i.at[2] and 0 <= r["at"][1] - i.at[3] < 40), None)):
            i.ad = True
    if view != ():
        view = view or box([r["at"] for r in rows])
        # what is above the edge has taken its name along, and "Part-time" or "Queen Room" is what is left: where do the others have theirs?
        named_at = lambda i: next((r["at"][1] - i.at[1] for r in rows if letters(r["label"]) == letters(i.name) and pages.inside(r["at"], i.at)), None)
        usual = [d for i in items if i.at[1] >= view[1] for d in [named_at(i)] if d is not None]
        usual = statistics.median_low(usual) if usual else 0
        items = [i for i in items if i.at[1] >= view[1] or i.at[1] + usual >= view[1] - 4 or named_at(i) is not None and abs(named_at(i) - usual) < 8]
        full = [i for i in items if i.price is not None or i.rating is not None]
        if not full:
            return None
        high = statistics.median_high([i.at[3] - i.at[1] for i in full])
        priced = sum(i.price is not None for i in items) > .3 * len(items)
        for i in items:
            short = high - (i.at[3] - i.at[1])
            if (not i.name or priced and i.price is None and not i.sold) and (i.at[3] + max(0, short) > view[3] - 6 or i.at[1] - max(0, short) < view[1] + 6 and i.at[1] < view[1] + high):
                i.cut = True
            elif short > 12 and i.at[3] > view[3] - 30:             # the price that shows may be the old one, and the new one is right below
                i.cut = True
    return numbered([i for i in items if i.name and not GHOST.fullmatch(i.name)])


def numbered(items):
    """Gives each its place and its key. An address that several different things share says nothing about them."""
    names = {}
    for i in items:
        names.setdefault(i.key, set()).add((i.name, i.price, i.when))
    out, seen = [], {}
    for i in items:
        if not i.key or len(names[i.key]) > 1 and len(names) < .8 * len(items):
            i.key = f"{letters(i.name)}|{i.when}|{i.money}{i.price}"
            seen[i.key] = seen.get(i.key, 0) + 1
            i.key += f"|{seen[i.key]}" if seen[i.key] > 1 else ""
        out.append(i)
    return merge(out)


def merge(*lists):
    """Several readings as one list: screens of one page, or page after page. The same thing is counted once, and what one reading did not see is filled in from another."""
    out = {}
    for i in (i for some in lists for i in some or ()):
        old = out.get(i.key)
        if old is None:
            out[i.key] = replace(i)
            continue
        first, second = (i, old) if old.cut and not i.cut or old.price is None and i.price is not None else (old, i)
        gaps = {k: getattr(second, k) for k in ("rating", "scale", "reviews", "free", "post", "minutes", "stops") if getattr(first, "rating" if k in ("scale", "reviews") else k) is None}
        out[i.key] = replace(first, ad=old.ad or i.ad, sold=old.sold or i.sold, bid=old.bid or i.bid, cut=old.cut and i.cut, **gaps)
    return [replace(i, place=n) for n, i in enumerate(out.values(), 1)]


# ---- what he wants to know ---------------------------------------------------------------
BY = {"price": "cheapest", "dear": "most expensive", "rating": "best rated", "reviews": "most reviewed", "time": "quickest"}


def money_of(n, sign):
    whole = f"{n:,.0f}" if n == int(n) else f"{n:,.2f}"
    return f"{sign}{whole}" if sign and not sign[-1].isalpha() else f"{whole} {sign}".strip()


def fits(i, w):
    """Does this one fit? None: the page does not say."""
    say = []
    if w.get("under") is not None or w.get("over") is not None:
        say.append(None if i.price is None else (w.get("under") is None or i.price <= w["under"] if w.get("incl") else w.get("under") is None or i.price < w["under"]) and (w.get("over") is None or i.price > w["over"]))
    if w.get("free"):
        say.append(i.free)
    if w.get("stars"):
        say.append(None if i.stars is None else i.stars * (10 if w["stars"] > 5 else 5) >= w["stars"] - 1e-9)
    if w.get("votes"):
        say.append(None if i.reviews is None else i.reviews >= w["votes"])
    if "ad" in w:
        say.append(i.ad == w["ad"])
    if "sold" in w:
        say.append(i.sold == w["sold"])
    if w.get("direct"):
        say.append(None if i.stops is None else i.stops == 0)
    return False if False in say else None if None in say else True


def chosen(items, want):
    """Those that surely fit. What the page does not say is not counted as a yes."""
    return [i for i in items if not i.cut and fits(i, want)]


def value(i, by):
    return dict(price=i.price, dear=i.price and -(i.upto or i.price), rating=i.stars and -i.stars, reviews=i.reviews and -i.reviews, time=i.minutes)[by]


def torn(i):
    """Does it show more than one price that could be the one?"""
    return i.low is not None and i.low < i.price or not i.sure


def pick(items, by, most=1):
    """The best ones by "price", "dear", "rating", "reviews" or "time". Raises Unsure where a comparison would be wrong. A sold out one is never the best."""
    some = [i for i in items if not i.cut and not i.sold and value(i, by) is not None]
    if by in ("price", "dear") and some:
        if len({(i.money, i.per) for i in some}) > 1:
            raise Unsure("the prices here are not all of one kind")
    votes = lambda i: (value(i, by), -(i.reviews or 0) if by == "rating" else 0, i.place)
    some.sort(key=votes)
    if by == "price" and some and any(i.low <= some[min(most, len(some)) - 1].price and torn(i) for i in some):
        raise Unsure("some of these show several prices")
    if by == "dear" and some and any(torn(i) for i in some):
        raise Unsure("some of these show several prices")
    return some[:most]


def short(name, most=70):
    """The first part of a long name: shops write whole sentences."""
    if len(name) <= most:
        return name
    cut = re.split(r"\s[-–|]\s|, | \(", name)[0]
    return cut if 12 <= len(cut) <= most else name[:most].rsplit(" ", 1)[0]


def tell(i, more=True):
    """One thing in a few words."""
    out = [short(i.name) + (f", {i.when}" if i.when else "")]
    if i.price is not None and torn(i):
        out.append(f"several prices, the lowest {money_of(min(i.low, i.price), i.money)}")
    elif i.price is not None:
        out.append(("from " if i.start or i.upto else "") + money_of(i.price, i.money) + (f" a {i.per}" if i.per and i.per != "hour" else " an hour" if i.per else "") + " bid so far" * i.bid + (f", down from {money_of(i.old, i.money)}" if i.old and more else ""))
    elif not i.sold:
        out.append("no price shown")
    if i.rating is not None:
        out.append(f"{i.rating:g} out of {i.scale}" + (f" from {i.reviews:,} review{'s' * (i.reviews != 1)}" if i.reviews else ""))
    if i.minutes and more:
        out.append(f"{i.minutes // 60} hours" + (f" {i.minutes % 60} minutes" if i.minutes % 60 else ""))
    if i.stops is not None and more:
        out.append("nonstop" if not i.stops else f"{i.stops} stop{'s' * (i.stops > 1)}")
    if more and (i.free or i.post):
        out.append("free delivery" if i.free else f"{money_of(i.post, i.money)} delivery")
    return ", ".join(out + ["sponsored"] * i.ad + ["sold out"] * i.sold)


def described(w, sign=""):
    """What he asked for, in words: "under $100 with free delivery"."""
    out = []
    if w.get("under") is not None:
        out.append(f"{'up to' if w.get('incl') else 'under'} {money_of(w['under'], sign)}")
    if w.get("over") is not None:
        out.append(f"over {money_of(w['over'], sign)}")
    if w.get("free"):
        out.append("with free delivery")
    if w.get("stars"):
        out.append(f"rated {w['stars']:g} or more")
    if w.get("votes"):
        out.append(f"with {w['votes']:,} reviews or more")
    if "ad" in w:
        out.append("sponsored" if w["ad"] else "not sponsored")
    if "sold" in w:
        out.append("sold out" if w["sold"] else "not sold out")
    if w.get("direct"):
        out.append("that are nonstop")
    return " and ".join(out) if len(out) < 3 else ", ".join(out)


def looked(items, whole):
    n = sum(not i.cut for i in items)
    return f"the {n} on this page" if whole else f"the {n} I can see"


def sorted_out(items, want):
    """Those that fit, after a look whether his limit is in the money of this page."""
    base = [i for i in items if not i.cut]
    signs = {i.money for i in base if i.price is not None}
    if want.get("under") is not None or want.get("over") is not None:
        meant = SPOKEN.get(want.get("money") or "")
        if len(signs) > 1:
            raise Unsure("the prices here are in more than one currency")
        if meant and signs and not signs & meant:
            raise Trouble(f"the prices on this page are in {WORD.get(min(signs), min(signs))}, so I did not compare them with {want['money']}s")
        if len({i.per for i in base if i.price is not None}) > 1:
            raise Unsure("the prices here are not all for the same time")
        if any(torn(i) for i in base if i.price is not None):
            raise Unsure("some of these show several prices")
        if not signs:
            raise Unsure("no prices here")
    return base, chosen(items, want), min(signs, default="")


def answer(items, want, whole=False):
    """What he hears. want: act (best, count, list, compare), by, n, and what they have to fit: under, over, incl, money, free, stars, votes, ad, sold, direct."""
    act, by, n = want["act"], want.get("by"), want.get("n") or 1
    base, some, sign = sorted_out(items, want)
    of, said = looked(items, whole), described(want, sign)
    if act == "count":
        if not said:
            return f"There are {len(base)} {'on this page' if whole else 'that I can see'}."
        unsaid = sum(fits(i, want) is None for i in base)
        return f"{len(some) or 'None'} of {of} {'is' if len(some) < 2 else 'are'} {said}.".replace(" that are nonstop", " nonstop").replace("are with", "come with").replace("is with", "comes with") + (f" {unsaid} {'does' if unsaid == 1 else 'do'} not say." if unsaid else "")
    if act == "compare" or act == "list" and not by:
        some = [i for i in (some if said else base)][:n]
        if len(some) < min(n, 2):
            raise Unsure("there are not that many here")
        lines = " ".join(f"{k}: {tell(i, act == 'compare')}." for k, i in enumerate(some, 1))
        return (f"Only {len(some)} here. " if len(some) < n else "") + lines + (contrast(some) if act == "compare" else "")
    if said and not some:
        return f"None of {of} is {said}, as far as the page says.".replace(" that are nonstop", " nonstop").replace("is with", "comes with")
    top = pick(some, by, n)
    if not top:
        raise Unsure(f"nothing here says how {'long it takes' if by == 'time' else 'it is rated' if by in ('rating', 'reviews') else 'much it costs'}")
    if n > 1:
        return f"The {len(top)} {BY[by]} of {of}{' ' + said if said else ''}. " + " ".join(f"{k}: {tell(i, False)}." for k, i in enumerate(top, 1))
    best, more = top[0], []
    same = [i for i in some if i is not best and not i.sold and value(i, by) == value(best, by) and (by != "rating" or i.reviews == best.reviews)]
    if same:
        more.append(f"{len(same)} more {'is' if len(same) == 1 else 'are'} the same there.")
    if best.ad and (real := pick([i for i in some if not i.ad], by)):
        more.append(f"The {BY[by]} that is not an advert is {tell(real[0], False)}.")
    if best.bid and by == "price" and (real := pick([i for i in some if not i.bid], by)):
        more.append(f"The {BY[by]} with a fixed price is {tell(real[0], False)}.")
    blank = sum(value(i, by) is None and not i.sold for i in some)
    if blank:
        more.append(f"{blank} {'shows' if blank == 1 else 'show'} no {dict(time='duration', rating='rating', reviews='reviews').get(by, 'price')}.")
    quiet = sum(fits(i, want) is None and not i.sold and value(i, by) is not None and value(i, by) < value(best, by) for i in base)
    if quiet:
        more.append(f"{quiet} {'is' if quiet == 1 else 'are'} {dict(price='cheaper', rating='rated higher').get(by, 'ahead of it')}, but {'does' if quiet == 1 else 'do'} not clearly say so.".replace("say so", "say that delivery is free" if want.get("free") else "say whether the rest fits"))
    return " ".join([f"The {BY[by]} of {of}{' ' + said if said else ''} is {tell(best)}."] + more)


def contrast(some):
    """The one line that a comparison is for. Nothing where it cannot be said."""
    out = []
    for by in ("price", "rating", "time"):
        try:
            top = pick(some, by, 2)
        except Unsure:
            continue
        if len(top) > 1 and value(top[0], by) != value(top[1], by) and all(value(i, by) is not None for i in some):
            out.append(f"number {some.index(top[0]) + 1} is the {BY[by]}")
    return " " + (", ".join(out[:-1]) + " and " + out[-1] if len(out) > 1 else out[0]).capitalize() + "." if out else ""


# ---- his words ---------------------------------------------------------------
NOUN = r"(?:one|option|item|product|result|listing|offer|deal|thing|choice)"
PLACE = r"(?: (?:here|there|of (?:these|those|them|all)|of the bunch|on (?:here|this page|the page|this list|the list|the screen)|in (?:this|the) list|(?:that )?(?:you|i|we) (?:can )?see))?"
SORT = r"(?:flight|hotel|job|room|place|stay|car|bike|apartment|flat|house|ticket|train|book|phone|laptop|seller)"       # with these he has to say that he means the page: "the cheapest flight" alone is a question about the world
THESE = rf"(?:{NOUN}s?{PLACE}|{SORT}s? (?:here|of (?:these|those|them)|on (?:here|this page|the page|this list|the list)|in this list))"
CHEAP, DEAR, GOOD, KNOWN, FAST = r"cheapest|lowest priced|least expensive|most affordable", r"most expensive|priciest|highest priced", r"(?:best|highest|top)(?: |-)rated|best reviewed", r"most reviewed", r"fastest|quickest"
BEST = rf"(?:(?P<price>{CHEAP})|(?P<dear>{DEAR})|(?P<rating>{GOOD})|(?P<reviews>{KNOWN})|(?P<time>{FAST}))"
HAS = r"(?:(?P<price>(?:the )?(?:lowest|best|cheapest) price)|(?P<dear>(?:the )?highest price)|(?P<rating>(?:the )?(?:best|highest|top) (?:ratings?|reviews|score|stars))|(?P<reviews>(?:the )?most (?:reviews|ratings)))"
FEW = r"(?P<n>two|three|four|five|six|seven|eight|nine|ten|[2-9]|10)"
TAIL = r"(?P<tail>(?: .+)?)"
ASKS = [(act, re.compile(rule)) for act, rule in (
    ("best", rf"(?:(?:and )?(?:what|which)(?:'s| is| one is| one's)|tell me|show me|find(?: me)?|give me) (?:the )?{BEST}(?: {THESE})?{TAIL}"),
    ("best", rf"(?:the )?{BEST} {THESE}{TAIL}"),
    ("best", rf"(?:the )?{BEST}(?P<tail> (?:with|under|below|over|less|that|without|for under|rated|which|up to).+)"),
    ("best", rf"(?:which|what) (?:one|of (?:these|those|them)|{NOUN}|{SORT}(?= .+ (?:here|on this page)$)){PLACE} (?:has|have|has got|comes with|got) {HAS}(?: (?:here|on this page))?{TAIL}"),
    ("best", rf"(?:which|what) (?:one|of (?:these|those|them)|{NOUN}){PLACE} (?:is|are)(?: rated)? (?:the )?(?:(?P<price>cheapest)|(?P<dear>most expensive)|(?P<rating>(?:best|highest)(?: rated)?(?<=rated|ghest))|(?P<time>fastest|quickest)){TAIL}"),
    ("list", rf"(?:(?:what|which)(?:'re| are)|tell me|show me|give me|read(?: me)?(?: out)?|list) (?:the )?{FEW} {BEST}(?: {THESE})?{TAIL}"),
    ("list", rf"(?:(?:what|which)(?:'re| are)|tell me|read(?: me)?(?: out)?|list) (?:the )?{BEST} {FEW}{TAIL}"),
    ("list", rf"(?:read(?: me)?(?: out)?|tell me|what are) (?:the )?(?:top|first) {FEW}(?: {THESE})?{TAIL}"),
    ("compare", rf"compare (?:the )?(?:top|first) {FEW}(?: {THESE})?{TAIL}"),
    ("count", rf"how many(?: (?:of (?:these|those|them)|{THESE}))? (?:are|cost|have|come with|has|ship|do(?: you see)?)(?P<tail> .+)"),
    ("count", rf"how many (?:results|items|products|listings|offers) (?:are there|are here|do you see|can you see|are on this page|are there on this page){TAIL}"),
    ("open", rf"(?:open|click(?: on)?|go to|take me to|bring up|pull up) (?:the )?{BEST}(?: {THESE})?{TAIL}"),
    ("open", rf"(?:open|click(?: on)?|go to|take me to|bring up|pull up) (?:the )?(?:one|{NOUN}) with {HAS}{TAIL}"))]
RATE, LEAST = r"(?:(?:rated|a rating|ratings?|a score) )", r"(?:(?:over|above|of at least|at least|of|better than|higher than) )"
MORE = r"(?: (?:or (?:more|better|higher|above)|and (?:up|above|over|higher)|plus))"
ONES = r"(?:\d|one|two|three|four|five|six|seven|eight|nine)"
FIGURES = rf"{ONES}(?: (?:point )?{ONES}| and a half)?"
COINS = r"(?P<money>dollar|buck|euro|pound|quid|yen|rupee|franc|kroner|crown|zloty)s?"
SUM = r"(?P<sum>[\w. ]+?)"
WITH = [(what, re.compile(rf"(?:(?:and|that's|that are|that|which|who|is|are|has|have|with|but|also|still|cost|costs|priced|come|comes|go|goes|for) )*{rule}(?= |$)")) for what, rule in (
    ("incl", rf"(?:up to|at most|no more than|max(?:imum)?) {SUM}(?: {COINS})?(?= (?:and|with|that|but|rated|or)\b|$)"),
    ("under", rf"(?:under|below|less than|cheaper than) {SUM}(?: {COINS})?(?= (?:and|with|that|but|rated|or)\b|$)"),
    ("votes", r"(?:over|more than|at least) (?P<sum>[\w. ]+?) (?:reviews|ratings)"),
    ("stars", rf"{RATE}?{LEAST}?(?P<sum>{FIGURES}) stars?{MORE}?"), ("stars", rf"{RATE}{LEAST}?(?P<sum>{FIGURES}){MORE}?"),
    ("over", rf"(?:over|above|more than|at least) {SUM}(?: {COINS})?(?= (?:and|with|that|but|rated|or)\b|$)"),
    ("free", r"free (?:delivery|shipping|postage)"), ("free", r"(?:ships?|shipped|delivered) (?:for )?free"),
    ("noad", r"(?:not sponsored|not an ad|not ads|isn't (?:an ad|sponsored)|aren't (?:ads|sponsored)|without (?:the )?ads|no ads?|not an advert)"), ("ad", r"(?:sponsored|ads|adverts|promoted)"),
    ("nosold", r"(?:in stock|(?:still )?available|not sold out)"), ("sold", r"(?:sold out|out of stock)"), ("direct", r"(?:non ?stop|direct)"),
    ("", r"(?:here|on this page|on the page|of (?:these|those|them)|on here|in this list|(?:you|i) can see|there)"))]
MAYBE = re.compile(r"\b(?:cheap|price|rated|rating|reviews?|reviewed|score|stars|expensive|affordable|how many|compare|top|first|fastest|quickest)")


def figure(text):
    """"a hundred and fifty", "1500", "four and a half", "4 5" (that is how 4.5 arrives)."""
    text = text.strip()
    if m := re.fullmatch(r"(\d) (\d)", text):
        return float(f"{m[1]}.{m[2]}")
    t = count.tokens(text)
    got = count.number(t, 0) if t else None
    return got[0] if got and got[1] == len(t) else None


def limits(tail):
    """What the end of his sentence asks for: {} for nothing, None if a word of it is not understood."""
    out, tail = {}, tail.strip()
    while tail:
        for what, rule in WITH:
            m = rule.match(tail)
            if not m:
                continue
            more, n = {}, figure(m["sum"]) if "sum" in m.groupdict() else None
            if what in ("incl", "under", "votes", "stars", "over"):
                if n is None or what == "stars" and not 0 < n <= 10:
                    continue
                more = {"under" if what == "incl" else what: n} | ({"incl": True} if what == "incl" else {}) | ({"money": m["money"]} if m.groupdict().get("money") else {})
            elif what:
                more = {"noad": {"ad": False}, "nosold": {"sold": False}}.get(what, {what: True})
            if any(k in out for k in more):
                continue
            out, tail = out | more, tail[m.end():].strip()
            break
        else:
            return None
    return out


def meant(said):
    """His words as a step, or None. said: as reflex.plain gives it."""
    if not MAYBE.search(said) or len(said) > 110 or not re.search(r"(?:best|highest|top) rated$", said) and said.split()[-1] in reflex.UNFINISHED | {"and", "than", "over", "under", "least", "about", "free", "rated", "most", "not", "or", "point", "with", "that", "is", "are", "have", "has"}:
        return None
    flat = re.sub(r"\b(hundred|thousand) and (?=\w)", r"\1 ", said)
    flat = re.sub(r"\band a half\b", "and_a_half", flat)
    if re.search(r"\b(?:then|but not|or|and (?!has\b|with\b|under\b|over\b|free\b|rated\b|up\b|above\b|in stock\b|at least\b|is\b|what|which))\b", flat.replace("or more", "").replace("or better", "").replace("or higher", "").replace("or above", "")):
        return None                             # two things in one go are for the brain
    flat = flat.replace("and_a_half", "and a half")
    for act, rule in ASKS:
        m = rule.fullmatch(flat)
        if not m:
            continue
        got = m.groupdict()
        want = limits(got.get("tail") or "")
        if want is None or act == "count" and "tail" in got and not want and got["tail"].strip() and not re.search(r"\b(?:here|this page)\b", got["tail"]):
            continue
        by = next((k for k in BY if got.get(k)), None)
        if by in ("time", "reviews") and not want and not re.search(rf"\b(?:{NOUN}|{SORT}|most (?:reviews|ratings))", flat):
            return None                         # "what's the fastest": way to the airport?
        n = int(figure(got["n"])) if got.get("n") else None
        step = dict(do="results", act=act, **(dict(by=by) if by else {}), **(dict(n=n) if n else {}), **want)
        return step | dict(more=True)           # "with free delivery" may still come, and "open the cheapest under twenty" may go on with "five"
    return None


# ---- on the page ---------------------------------------------------------------
def every(page):
    """All rows of the page, also those one would have to scroll to, with the boxes of lists in them: Page.body leaves those out."""
    a = pages.client()
    return pages.rows_of(page.doc.FindAllBuildCache(4, a.kinds, a.wanted), pages.Known.of(page.at["window_id"]), True)


class Results:
    DO, WHOLE = {"results"}, True
    PROMPT = """
    {"do":"results","act":"best","by":"price"}     finds the best in a list of results (shop, flights, stays) and says it. "by": price, dear, rating, reviews, time. Limits: "under":100, "stars":4, "free":true (delivery), "ad":false. "act" also: open, list or compare with "n":3, count."""
    SHORT = '''results: {"do":"results","act":"best","by":"price"} in this list; or rating. "under":100.'''

    def __init__(self, host):
        self.host, self.opened = host, ""

    def quick(self, said, window):
        if window is None or not hasattr(window, "tap") or str(window.app).casefold() not in reflex.BROWSERS:
            return None
        whole = reflex.START.sub("", " ".join(words.clean(said)) + " ").strip()          # with "on this page", which plain() takes away and which decides here
        return meant(whole) or meant(reflex.plain(said))

    def read(self, page):
        """(the things, whether that was all of the page)"""
        page.steady()
        if not page.doc:
            raise Unsure("there is no page here")
        self.host.terppilot.check()
        for tries in range(2):
            try:
                items = cards(every(page), ())
                if items:
                    return items, True
                break
            except pages.comtypes.COMError:     # it changed while it was read
                time.sleep(.1)
        items = cards(page.steady().body, pages.box_of(page.doc))
        if not items or not any(not i.cut for i in items):
            raise Unsure("it is not clear what the results on this page are")
        return items, False

    def serve(self, step, window):
        if window is None or not hasattr(window, "tap"):
            raise Trouble("there is no web page in front")
        want = self.asked(step)
        items, whole = self.read(window)
        self.opened = ""
        return answer(items, want, whole) if want["act"] != "open" else self.open(window, items, want, whole)

    @staticmethod
    def asked(step):
        """The step with nothing in it that was not checked: a brain writes it too."""
        want = dict(act=str(step.get("act") or "best"))
        if want["act"] not in ("best", "count", "list", "compare", "open"):
            raise Trouble(f"there is no results step {want['act'][:30]!r}")
        for k in ("under", "over", "stars", "votes", "n"):
            if step.get(k) is not None:
                try:
                    want[k] = float(step[k]) if k != "n" else max(1, min(10, int(step[k])))
                except (TypeError, ValueError):
                    raise Trouble(f'"{k}" has to be a number')
        want |= {k: bool(step[k]) for k in ("ad", "sold") if step.get(k) is not None} | {k: True for k in ("free", "direct", "incl") if step.get(k) is True}
        if step.get("money"):
            want["money"] = str(step["money"]).casefold().rstrip("s")
        by = step.get("by")
        if by is not None and by not in BY:
            raise Trouble('"by" is price, dear, rating, reviews or time')
        if by or want["act"] in ("best", "open"):
            want["by"] = by or "price"
        if want["act"] in ("list", "compare"):
            want.setdefault("n", 3)
        elif want["act"] != "count":
            want["n"] = 1
        if want["act"] == "compare" and want.get("by"):
            raise Trouble("compare takes the first ones of the list, without \"by\"")
        return want

    def open(self, page, items, want, whole):
        _, some, sign = sorted_out(items, want)
        top = pick(some, want["by"])
        if not top:
            raise (Trouble if some or described(want) else Unsure)(f"none of {looked(items, whole)} is {described(want, sign) or 'priced or rated'}, as far as the page says")
        best = top[0]
        if not best.address or best.row is None or not leads(best.row):
            raise Unsure(f"{short(best.name)} has no link of its own")
        me = self.host.terppilot
        me.check()
        try:
            surf.seen(page, best.row)
        except Trouble:
            raise Trouble(f"I found {short(best.name)}, but the page does not show it")
        page.steady()
        # the page may have moved or changed meanwhile, so it is looked for again, by where it leads
        row = page.rows.get(best.row["id"])
        if row is None or home(str(row.get("value") or "")) != home(best.address):
            row = next((r for r in page.body if leads(r) and home(r["value"]) == home(best.address) and r["id"] in page.rows), None)
        if row is None:
            raise Trouble(f"I found {short(best.name)}, but its link is not there any more")
        what = me.risk(dict(do="click", id=row["id"]), page) or trail.deeds(row["value"]) and f"Open {words.shown(best.name)[:80]}, though its address can do more than show a page"
        if what:
            if not self.host.approve(what):
                raise Trouble("I left it")
            now = page.steady().rows.get(row["id"])         # a page can change while he thinks, and his yes was for what stood there
            if not now or (now["label"], now.get("value")) != (row["label"], row.get("value")):
                raise Trouble("the page changed while I asked, so I left it")
            row = now
        me.check()
        before = page.url
        page.click(row)
        end = time.perf_counter() + 8
        while time.perf_counter() < end:
            me.check()
            time.sleep(.08)
            try:
                now = page.steady().url
            except pilot.Stop:                  # between two pages
                continue
            if now and now != before:
                if bad := webstate.wrong(page):
                    raise Trouble(f"I pressed {short(best.name)}. {bad.rstrip('.')}")
                self.opened = tell(best, False)
                return None
        raise Trouble(f"I pressed {short(best.name)}, but no other page came")

    # ---- the rest of what an add-on has -------------------------------------
    def around(self):
        return ""

    def told(self, step):
        return f"Opened {self.opened}" if self.opened else "Looked through the results"

    def stop(self):
        pass                                    # it asks before every move whether he said stop

    def close(self):
        pass
