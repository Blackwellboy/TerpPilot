"""A web page's own filters and its order, by voice and without a model: "cheapest first", "only show size 42", "under 50 dollars", "take that filter off".

The first half takes rows and words and gives an answer, and touches nothing: what an entry such as "Preis aufsteigend" does, which choices a page
offers and in which group they stand, and which one of them he means. If two fit equally well, or none does, the planner takes over.
Something is only pressed on a page that shows it lists things to choose from: "Blue" in a quiz and "42" on the page of one pair of shoes are no filters."""
import re
import time
from collections import namedtuple
from urllib.parse import parse_qsl, urlsplit

import reflex
import undo
import webstate
import words
from pilot import Private, Stop, Unsure
from pc import Trouble

any_of = lambda *x: "|".join(x)
# ---- what an entry of a sort menu does, in English, German, French, Spanish, Italian and Dutch ------------------------------------------------
SORT = r"(?:sort(?:ed|ing)?|order|arrange|sortier\w*|sortierung|tri(?:er|é|ée|és)?|classer|ordenar|ordenado|ordina\w*|sorte?er\w*|gesorteerd)"
LEAD = re.compile(rf"^(?:{SORT})\b(?: (?:results|products|items|ergebnisse|produkte|résultats|resultados|risultati|resultaten))?(?: (?:by|nach|par|por|per|op))?\b ?")
UP = any_of(r"(?:from )?low(?:est)?(?: price)? (?:to )?high(?:est)?(?: price)?", "low(?:est)? first", r"cheap(?:est)? to (?:most )?expensive", "ascending", "asc", "aufsteigend", "niedrigste[rn]?(?: preis)? zuerst", "niedrig (?:nach |bis )?hoch", "croissante?s?",
            "(?:de )?menor a mayor", "(?:más )?bajo a (?:más )?alto", "ascendente", "crescente", "dal più basso(?: al più alto)?", "(?:dal )?(?:più )?basso (?:all? )?(?:più )?alto", "oplopend", "laag (?:naar )?hoog", "laagste eerst")
DOWN = any_of(r"(?:from )?high(?:est)?(?: price)? (?:to )?low(?:est)?(?: price)?", "high(?:est)? first", r"(?:most )?expensive to cheap(?:est)?", "descending", "desc", "absteigend", "höchste[rn]?(?: preis)? zuerst", "hoch (?:nach |bis )?niedrig", "décroissante?s?",
              "(?:de )?mayor a menor", "(?:más )?alto a (?:más )?bajo", "descendente", "decrescente", "dal più alto(?: al più basso)?", "(?:dal )?(?:più )?alto (?:all? )?(?:più )?basso", "aflopend", "hoog (?:naar )?laag", "hoogste eerst")
WAYS = [(False, re.compile(rf"\b(?:{UP})(?!\w)")), (True, re.compile(rf"\b(?:{DOWN})(?!\w)"))]
FRONT = r"(?: (?:ones |items |products )?(?:first|zuerst|d'abord|en premier|primero|prima|per primi|eerst))?"
WHOLE = [(by, down, re.compile(rf"(?:{rule}){FRONT}")) for by, down, rule in (        # these say by themselves which way it goes
    ("price", False, any_of("(?:the )?cheap(?:est|er)?", "(?:the )?lowest prices?", "least expensive", "(?:das |die )?(?:günstigste|billigste)[ns]?", "niedrigster preis", "günstigster preis", "(?:les )?moins chers?", "prix les plus bas", "(?:lo |los )?más baratos?", "precio más bajo", "(?:i )?(?:meno cari|più economici)", "prezzo più basso", "(?:de )?goedkoopste", "laagste prijs")),
    ("price", True, any_of("(?:the )?(?:most expensive|priciest|dearest)", "(?:the )?highest prices?", "(?:die )?teuerste[ns]?", "höchster preis", "(?:les )?plus chers?", "(?:lo |los )?más caros?", "precio más alto", "(?:i )?più cari", "prezzo più alto", "(?:de )?duurste", "hoogste prijs")),
    ("date", True, any_of("(?:the )?(?:newest|latest|most recent)(?: arrivals| listed)?", "new arrivals", "(?:newly|recently|just) (?:added|listed)", "(?:die |das )?neu(?:e?ste)[ns]?", "neuheiten", "(?:les )?plus récente?s?", "nouveautés", "(?:los |lo )?más (?:recientes?|nuevos?)", "novedades", "(?:i )?più recenti", "novità", "(?:de )?nieuwste")),
    ("date", False, any_of("(?:the )?oldest", "(?:die )?älteste[ns]?", "(?:les )?plus anciens?", "(?:los )?más antiguos", "(?:i )?(?:più vecchi|meno recenti)", "(?:de )?oudste")),
    ("rating", True, any_of("(?:the )?(?:top|best|highest) (?:rated|reviewed|ratings?|reviews?)", "beste(?:r)? bewertung(?:en)?", "(?:am )?beste?(?:n)? bewertet(?:e)?", "(?:les )?mieux notés", "meilleure?s? (?:notes?|avis)", "(?:los )?mejor valorados", "mejores (?:valoraciones|opiniones)", "(?:i )?più votati", "migliori recensioni", "(?:de )?best beoordeelde?", "beste beoordeling(?:en)?")),
    ("rating", False, any_of("(?:the )?(?:lowest|worst) rated")),
    ("name", False, any_of("a (?:to |bis |à |- )?z", "alphabetical(?:ly)?", "alphabetisch", "(?:ordre )?alphabétique", "alfabético", "alfabetico")), ("name", True, "z (?:to |bis |à |- )?a"),
    ("popular", True, any_of("most popular", "(?:the )?best ?sell(?:ing|ers?)", "beliebteste", "bestseller", "meilleures ventes", "(?:les )?plus (?:vendus|populaires)", "(?:los )?más (?:vendidos|populares)", "(?:i )?più (?:venduti|popolari)", "(?:de )?(?:meest )?(?:populairste?|verkochte?)", "best verkocht")),
    ("discount", True, any_of("biggest (?:discounts?|savings?)", "höchster rabatt")), ("distance", False, any_of("(?:the )?(?:nearest|closest)")))]
KEYS = [(by, re.compile(rf"\b(?:{rule})(?!\w)")) for by, rule in (
    ("price", any_of("prices?", "preise?", "prix", "precios?", "prezz[oi]", "prijs", "prijzen")), ("date", any_of("date(?: (?:added|listed|posted))?", "datum", "fecha", "data", "newness", "recency")),
    ("rating", any_of("(?:avg |average )?(?:customer )?(?:ratings?|reviews?)", "(?:kunden)?bewertung(?:en)?", "notes?", "avis(?: clients?)?", "valoraci(?:ón|ones)", "opiniones", "valutazion[ei]", "recensioni", "voto", "beoordeling(?:en)?")),
    ("popular", any_of("popularity", "popular", "beliebtheit", "popularité", "popularidad", "popolarità", "populariteit", "populair")), ("relevance", any_of("relevance", "best match", "relevanz", "pertinence", "relevancia", "rilevanza", "pertinenza", "relevantie")),
    ("featured", any_of("featured", "recommended", "our picks", "empfohlen", "empfehlungen?", "recommandés?", "destacados", "recomendados", "consigliati", "in evidenza", "aanbevolen")), ("name", any_of("(?:product )?name", "nom", "nombre", "nome", "naam", "title")),
    ("discount", any_of("discount", "savings", "rabatt", "remise", "descuento", "sconto", "korting")), ("distance", any_of("distance", "entfernung", "distancia", "distanza", "afstand")))]
NATURAL = dict(price=False, name=False, distance=False)         # and everything else the best, the newest, the most first
SHIPPING = re.compile(r"\b(?:shipping|delivery|postage|p p|versand|livraison|envío|spedizione|verzending)\b")
FILLS = re.compile(r"\b(?:avg|average|customer|by|the|in|order|and|with|incl|inkl|with|selected|ausgewählt|sélectionné|nach|par|por|per|op|le|la|les|i)\b")
Order = namedtuple("Order", "by down plus")                      # down: None if it only says "Price". plus: with something else in it, such as the postage


def flat(text):
    """Small letters (casefold would make "Grösse" of "Größe") and single spaces, "$ 1,299.50" as 1299.50, and nothing that is only there to be looked at."""
    text = words.shown(text)[:1500].lower().replace("\u2019", "'").replace("\u202f", " ").replace("\xa0", " ")
    text = re.sub(r"(?<=\d)[., '](?=\d{3}(?!\d))", "", text)
    text = re.sub(r"(?<=\d),(?=\d)", ".", text)
    return " ".join(re.sub(r"[^\w'.+]|_|\.(?!\d)|(?<!\d)\.", " ", text).split())


def order(label):
    """What pressing an entry with these words does to the list, or nothing if it is no such entry."""
    label = str(label or "")
    if len(label) > 70:
        return None
    arrow = False if re.search("[\u2191\u25b2\u2b06]", label) else True if re.search("[\u2193\u25bc\u2b07]", label) else None
    text = LEAD.sub("", flat(label))
    text = re.sub(r"^(?:by|nach|par|por|per|op) ", "", text)
    for by, down, rule in WHOLE:
        if rule.fullmatch(text):
            return Order(by, down, 0)
    down = None
    for way, rule in WAYS:
        if m := rule.search(text):
            down, text = way, (text[:m.start()] + " " + text[m.end():]).strip()
            break
    key = next(((by, m) for by, rule in KEYS if (m := rule.search(text))), None)
    if not key:
        return None
    rest = text[:key[1].start()] + " " + text[key[1].end():]
    for by, way, rule in WHOLE if down is None else ():        # "Date: newest first", "Name A-Z"
        if by == key[0] and rule.fullmatch(" ".join(rest.split())):
            return Order(by, way, 0)
    plus = bool(SHIPPING.search(rest))
    if re.search(r"\w", FILLS.sub(" ", SHIPPING.sub(" ", rest))):
        return None
    return Order(key[0], arrow if down is None and key[0] in ("price", "name", "date", "rating") else down, int(plus))


# ---- what the groups of filters are called, and what is the same in other words ----------------------------------------------------------------
GROUPS = {kind: re.compile(rf"(?:{rule})") for kind, rule in dict(
    size=any_of("(?:shoe |clothing |eu |us |uk )?sizes?", "(?:schuh|kleider)?größen?", "tailles?", "pointures?", "tallas?", "tagli[ae]", "misure?", "numero", "(?:schoen)?mat(?:en)?", "maat"), colour=any_of("(?:main )?colou?rs?(?: family)?", "farben?", "couleurs?", "colore?s?", "colori", "kleur(?:en)?"),
    brand=any_of("brands?", "marken?", "marques?", "marcas?", "march(?:io|i|e|a)", "merk(?:en)?", "manufacturers?", "hersteller"), price=any_of("prices?(?: range)?", "preis(?:spanne|e)?", "(?:tranche de |fourchette de )?prix", "(?:rango de )?precios?", "(?:fascia di )?prezzo", "prijs(?:klasse)?"),
    rating=any_of("(?:customer |average |avg |star |guest |user )?(?:ratings?|reviews?|stars)", "(?:kunden)?bewertung(?:en)?", "sterne", "avis(?: clients?)?", "notes?(?: des clients)?", "évaluations?", "valoraci(?:ón|ones)", "opiniones", "valutazion[ei]", "recensioni", "beoordeling(?:en)?"),
    delivery=any_of("delivery(?: options?)?", "shipping(?: options?)?", "versand", "lieferung", "livraison", "envío", "spedizione", "consegna", "verzending", "bezorging", "levering"), material="materials?|materiale?|matières?|materia(?:al|les)", condition=any_of("(?:item )?condition", "zustand", "état", "estado", "condizion[ei]", "staat"),
    stock=any_of("availability", "verfügbarkeit", "disponibilité", "disponibilidad", "disponibilità", "beschikbaarheid"), offers=any_of("(?:special )?offers?", "deals?(?: (?:and|&) discounts?)?", "discounts?", "angebote", "promotions?", "ofertas", "offerte", "aanbiedingen"),
    gender="gender|geschlecht|genre|género|genere|geslacht", type="(?:product )?types?|categor(?:y|ies)|kategorien?|catégories?|categorías?|categori[ae]|department|style").items()}
SAME = [(name, re.compile(rf"(?:{rule})(?!\w)")) for name, rule in (
    ("freedelivery", any_of(r"\bfree (?:standard )?(?:delivery|shipping|postage)", r"\bships free", r"\b(?:kostenlose[rn]?|gratis) ?(?:versand|lieferung)", r"\bversandkostenfrei", r"\b(?:livraison|expédition) (?:gratuite|offerte)", r"\benvío gratis|\benvío gratuito", r"\bspedizione (?:gratuita|gratis)", r"\bgratis (?:verzending|bezorging)")),
    ("instock", any_of(r"\b(?:in stock|available now)", r"\b(?:auf lager|sofort lieferbar|verfügbar)", r"\ben stock", r"\bdisponibili?", r"\bop voorraad")),
    ("onsale", any_of(r"\bon (?:sale|offer|special)", r"\bsale(?: items)?", r"\bdiscounted(?: items)?", r"\breduced", r"\b(?:im angebot|reduziert|sale artikel)", r"\ben (?:promotion|promo|solde|oferta)", r"\bin (?:offerta|promozione|de aanbieding)")),
    *((en, rf"\b(?:{rule})") for en, rule in dict(blue="blue|blau|bleue?|azul|blu|blauw", red="red|rot|rouge|rojo|rosso|rood", green="green|grün|verte?|verde|groen", black="black|schwarz|noire?|negro|nero|zwart", white="white|weiß|blanche?|blanco|bianco|wit", grey="gr[ae]y|grau|gris|grigio|grijs",
        yellow="yellow|gelb|jaune|amarillo|giallo|geel", brown="brown|braun|marron|marrón|marrone|bruin", pink="pink|rosa|rose|roze", purple="purple|lila|violett?e?|morado|viola|paars", orange="orange|naranja|arancione|oranje", beige="beige", silver="silver|silber|argent|plata|argento|zilver", gold="gold(?:en)?|dorée?|dorado|oro|goud").items()))]
COLOURS = "blue|red|green|black|white|gr[ae]y|yellow|brown|pink|purple|orange|beige|silver|gold|navy blue|navy|light blue|dark blue|light grey|dark grey|dark green|light green"
FACTS = r"free (?:delivery|shipping|postage)|(?:things |items |ones )?(?:that are )?(?:in stock|on sale|on offer)|discounted(?: items)?|(?:next|same) day delivery"
COUNTED = re.compile(r"(?<!\s)\s*[(\[]\s*([\d.,\u202f\xa0 ]+)\+?\s*[)\]]\s*$")
FILTERS = re.compile(r"\b(?:filters?|refine|narrow(?: by| down| your)|filtern?|filtrer|filtres?|affiner|filtrar|filtros?|filtra|filtri|affina|filteren|verfijn(?:en)?)\b")
THINGS = r"results?|products?|items?|properties|homes|jobs|hotels|stays|articles?|matches|listings?|ergebnisse?|treffer|artikel[ns]?|produkte?|angebote|résultats?|produits?|resultados?|productos?|artículos?|risultat[oi]|prodott[oi]|articol[oi]|resulta(?:at|ten)|product(?:en)?"
BASKET = r"(?:cart|basket|bag|trolley|warenkorb|panier|cesta|carrito|carrello|carrinho|winkelwagen)\b"
FOUND = re.compile(rf"(?:.*\b(?:of|von|sur|de|di|van|out of)\b )?(?:over |more than |about |über |plus de |más de |oltre |ruim )?(\d+)\+? (?:{THINGS})(?: (?:found|shown|gefunden|trouvés?|encontrados?|trovati|gevonden|with ads|match\w*\b.*|(?:for|für|pour|para|per|voor|in|im) (?!your|(?:the )?{BASKET}|votre|su |il ).+))?")
NOTHING = re.compile(rf"(?:sorry )?(?:(?:there are |we found )?(?:no|0) (?:{THINGS})|nothing (?:found|matches)|keine? (?:{THINGS})|aucune? (?:{THINGS})|sin (?:{THINGS})|nessun (?:{THINGS})|geen (?:{THINGS}))\b(?! (?:in|im|dans|en|nel|no) (?:(?:your|the|my|den|votre|le|tu|el|tuo|je) )?{BASKET}).*")
APPLY = re.compile(rf"apply(?: (?:filters?|selection|changes))?|update(?: results)?|(?:show|see|view)(?: all)?(?: \d+)? (?:{THINGS})|(?:auswahl |filter )?(?:übernehmen|anwenden)|(?:\d+ )?(?:{THINGS}) (?:an)?zeigen|appliquer(?: les filtres)?|(?:voir|afficher)(?: les)?(?: \d+)? (?:{THINGS})|"
                   rf"aplicar(?: filtros)?|(?:ver|mostrar)(?: los)?(?: \d+)? (?:{THINGS})|applica(?: filtri)?|(?:mostra|vedi)(?: i)?(?: \d+)? (?:{THINGS})|toepassen|(?:toon|bekijk)(?: de)?(?: \d+)? (?:{THINGS})")
GO = re.compile(r"go|ok|okay|done|fertig|los|ir|vai|ga")
CLEAR = re.compile(r"(?:clear|reset|remove|delete)(?: all)?(?: (?:the )?filters?)?|(?:alle )?(?:filter )?(?:zurücksetzen|löschen|entfernen)|(?:tout |tous les filtres )?(?:effacer|réinitialiser|supprimer)(?: (?:tout|(?:tous )?les filtres))?|(?:borrar|limpiar|eliminar|quitar)(?: todo| (?:todos )?(?:los )?filtros)?|"
                   r"(?:cancella|azzera|rimuovi)(?: tutto| (?:tutti )?i? ?filtri)?|(?:alles |alle filters )?(?:wissen|verwijderen)|wis (?:alles|(?:alle )?filters)")
TAKES = r"(?:remove|clear|delete|entfernen?|löschen?|supprimer|retirer|quitar|eliminar|rimuovi|elimina|verwijder(?:en)?)"
CHIP = re.compile(rf"{TAKES}(?: (?:the )?filters?)? (.+)|(.+) (?:signthatremoves|{TAKES})")
MONEY = re.compile(r"(?:from |ab |now |jetzt |à partir de |desde |da |vanaf )?(?:([$\u00a3\u20ac]) ?(\d[\d.,\u202f\xa0' ]*)|(\d[\d.,\u202f\xa0' ]*) ?([$\u00a3\u20ac]))(?: ?/ ?\w+)?", re.I)
PER_UNIT = re.compile(r"/ ?(?:fl|oz|lbs?|pounds?|kg|g|mg|ml|cl|l|lit(?:er|re)|count|ct|each|ea|units?|pieces?|pcs?|st|stk|stück|sheets?|m|m2|m²|qm|tabs?|tablets?|\d+(?:(?-i:g)|kg|mg|ml|cl|l|oz)|100\w*)\.?$", re.I)
STARS = re.compile(r"(?:rated )?(\d(?:\.\d)?)(?: out of 5)?(?: ?(?:stars?|sterne?n?|étoiles?|estrellas?|stelle?|sterren))?(?P<up> ?(?:\+(?: stars?)?|(?:and|und|et|y|e|en)?(?: ?(?:up|above|more|higher|better|mehr|plus|más|più|oltre|hoger|meer))| or (?:more|higher|better|above)| (?:oder|ou|o|of) (?:mehr|höher|plus|más|più|meer|hoger)))?")
CURRENCY = {"$": "$", "dollar": "$", "dollars": "$", "bucks": "$", "\u20ac": "\u20ac", "euro": "\u20ac", "euros": "\u20ac", "\u00a3": "\u00a3", "pound": "\u00a3", "pounds": "\u00a3", "quid": "\u00a3"}
PRESS = {"Button", "Hyperlink", "SplitButton", "CheckBox", "RadioButton", "TabItem", "MenuItem", "ListItem", "TreeItem"}
Choice = namedtuple("Choice", "row group names on")             # names: what it is called, without the number of things behind it


def stars(label):
    """(4, True) for "4 Stars & Up", (5, False) for "5 stars", else nothing."""
    text = flat(re.sub("([\u2605\u2b50]\ufe0f?)[\u2605\u2b50\ufe0f\u2606 ]*", lambda m: f"{len(re.findall('[★⭐]', m[0]))} stars ", COUNTED.sub("", str(label or ""))))
    m = STARS.fullmatch(text)
    return (float(m[1]), bool(m["up"])) if m and (m["up"] or re.search(r"[a-zé]{4}", text)) and 0 < float(m[1]) <= 5 else None


def band(label):
    """The price that a choice stands for: (None, 25) for "Under $25", (25, 50) for "$25 to $50"."""
    raw = COUNTED.sub("", str(label or ""))
    text = re.sub(r"[$\u00a3\u20ac]|\b(?:eur|usd|gbp|euros?|dollars?|pounds?)\b", " ", flat(re.sub(r"\s*[-\u2013\u2014]\s*", " to ", raw)))
    text = " ".join(text.split())
    if not re.search(r"[$\u00a3\u20ac]|\b(?:eur|usd|gbp)\b", raw, re.I):
        return None
    n = r"(\d+(?:\.\d+)?)"
    if m := re.fullmatch(rf"(?:under|below|less than|up to|bis(?: zu)?|unter|moins de|jusqu'à|menos de|hasta|meno di|fino a|tot|onder|minder dan|to) {n}", text):
        return None, float(m[1])
    if m := re.fullmatch(rf"(?:over|above|more than|from|ab|über|plus de|más de|desde|oltre|vanaf|meer dan) {n}|{n} (?:and |und |et |y |e |en )?(?:above|over|up|more|mehr|plus|más|oltre|meer|\+)|{n}\+", text):
        return float(next(x for x in m.groups() if x)), None
    m = re.fullmatch(rf"(?:from |between |von |de |entre |da |van |tussen )?{n} (?:to|bis|and|à|a|y|e|et|tot|en) {n}", text)
    return (float(m[1]), float(m[2])) if m else None


def canon(text, group=""):
    """The words that count, with "bleu" and "blue" the same. Without the name of its group in front: "Size 42" in the group of sizes is 42."""
    text = flat(re.sub(r"^\s*(?:show )?only\b", "", str(text or ""), flags=re.I))
    for name, rule in SAME:
        text = rule.sub(name, text)
    out = [x for x in text.split() if x not in ("the", "and", "&", "in", "with", "for", "items", "products", "ones", "only", "show", "me", "+")]
    if group in GROUPS and len(out) > 1:
        out = [x for x in out if not GROUPS[group].fullmatch(x)] or out
    return out


def headed(label):
    """Which group of filters these words stand over, if they do."""
    text = re.sub(r"^(?:filter|refine|filtern|filtrer|filtrar|filtra|filteren)(?: (?:by|nach|par|por|per|op))? | (?:filters?|\d+|any|all|alle)$", "", flat(COUNTED.sub("", str(label or ""))))
    return next((k for k, rule in GROUPS.items() if rule.fullmatch(text)), None) if len(text) < 40 else None


def tidied(rows):
    """Without the words that a control has as its own name, and without lines that only hold what follows them."""
    out = []
    holds = lambda a, b: a[0] >= b[0] - 3 and a[1] >= b[1] - 3 and a[2] <= b[2] + 3 and a[3] <= b[3] + 3
    for r in rows:
        text = " ".join(str(r["label"] or "").split())
        if r["role"] in ("Text", "Image") and (not text or any(holds(r["at"], o["at"]) and (o["role"] == r["role"] and o["label"] == r["label"] or o["role"] in PRESS and text.casefold() in str(o["label"]).casefold()) for o in out[-4:])):
            continue
        if r["role"] in ("Group", "DataItem") or r["role"] == "ListItem" and not text:
            continue
        out.append(r)
    return out


def number_of(rows):
    """How many things the page says it lists, or nothing. The words can be in pieces: "1-12 of", "128", "results"."""
    texts = [r for r in rows if r["role"] == "Text" and 0 < len(r["label"]) < 90]
    for n, r in enumerate(texts):
        line = [r]
        for x in texts[n + 1:n + 4]:
            if abs(x["at"][1] - r["at"][1]) > 10 or not -4 <= x["at"][0] - line[-1]["at"][2] < 24:
                break
            line.append(x)
        for size in range(len(line), 0, -1):
            text = flat(re.sub(r"(?<=\d)\s*[-\u2013]\s*(?=\d)", " to ", " ".join(x["label"] for x in line[:size])))
            text = re.sub(r"^(?:showing|viewing|zeige|affichage)\s+(?:de )?", "", text)
            if NOTHING.fullmatch(text):
                return 0
            if m := FOUND.fullmatch(text):
                return int(m[1])
    return None


def prices(rows):
    """The prices of the list from first to last, one for each thing: of "£20.50 £14.99" the lower one."""
    out, last = [], None
    for r in rows:
        m = MONEY.fullmatch(" ".join(r["label"].split())) if r["role"] == "Text" and len(r["label"]) < 30 else None
        if not m:
            continue
        if PER_UNIT.search(m[0]):         # "$0.12/oz" goes another way than the prices do
            continue
        try:
            n = float(re.sub(r"[^\d.]", "", flat(m[2] or m[3])))
        except ValueError:
            continue
        if last and abs(r["at"][1] - last[1]) < 34 and -130 < r["at"][0] - last[0] < 130:
            out[-1] = min(out[-1], n)
        else:
            out.append(n)
        last = r["at"]
    return out


def runs(numbers):
    """Which way a list of prices goes: False for low to high, True for high to low, nothing if it does neither. One advert in between does not change it."""
    steps = [b - a for a, b in zip(numbers, numbers[1:]) if a != b]
    if len(steps) < 3:
        return None
    up = sum(s > 0 for s in steps) / len(steps)
    return False if up >= .75 else True if up <= .25 else None


def choices(rows, url="", start=""):
    """Everything on the page that can be one of its filters, each with the group it stands in. start: the group that was just opened, when these rows are what came."""
    out, group, head, sorts = [], start, None, {r["id"] for r, _ in orders(rows)}
    here = urlsplit(url or "")
    near = lambda r, h: h and -30 <= r["at"][1] - h[3] < 700 and r["at"][0] < h[2] + 420 and r["at"][2] > h[0] - 60
    for n, r in enumerate(rows):
        role, label, after = r["role"], " ".join(str(r["label"] or "").split()), rows[n + 1] if n + 1 < len(rows) else None
        beside = after if after and after["role"] == "Text" and abs(after["at"][1] - r["at"][1]) < 14 and 0 <= after["at"][0] - r["at"][2] < 40 else None
        if role == "CheckBox" and not label and beside:
            label = beside["label"]
        if r["id"] in sorts or role != "Text" and LEAD.match(flat(label)):
            continue
        kind = headed(label) if role in ("Text", "Button", "Hyperlink", "ComboBox") and r.get("selected") is None else None
        if kind:
            group, head = kind, r["at"]
            continue
        if head and not near(r, head):
            group, head = start, None
        if role == "Text":
            mine = out and near(r, out[-1].row["at"]) and flat(label) in flat(out[-1].row["label"])
            if not mine and re.search(r"[^\W\d]", label) and after and after["role"] in ("CheckBox", "RadioButton") and not beside_of(rows, n):
                group, head = flat(label), r["at"]      # a group that has a name of its own: "Heel height"
            continue
        if not label or role not in PRESS or len(label) > 60 or r.get("enabled") is False or APPLY.fullmatch(flat(label)) or CLEAR.fullmatch(flat(label)):
            continue
        counted = COUNTED.search(label) or beside and COUNTED.fullmatch(beside["label"].strip())
        if role == "Hyperlink":
            to = urlsplit(str(r.get("value") or ""))
            same = here.path and (to.netloc, to.path) == (here.netloc, here.path) and to.query != here.query
            fits = counted or same or group in GROUPS and (band(label) or stars(label))
        else:
            fits = role in ("CheckBox", "RadioButton") or r.get("selected") is not None and role != "TabItem" or group in GROUPS and role in ("Button", "ListItem", "MenuItem", "TreeItem")
        if not fits:
            continue
        bare = COUNTED.sub("", label)
        names = [bare] + [x for x in [re.sub(r"\s+\d[\d.,]*$", "", bare)] if x != bare and re.search(r"[^\W\d]", x)]        # "Blue 24"; but "iPhone 14" keeps its whole name as well
        out.append(Choice(r, group, names, bool(r.get("selected"))))
    return out


def beside_of(rows, n):
    """Do these words stand behind a box for a tick, as its name?"""
    r, before = rows[n], rows[n - 1] if n else None
    return bool(before and before["role"] in ("CheckBox", "RadioButton") and abs(before["at"][1] - r["at"][1]) < 14 and before["at"][0] <= r["at"][0])


def lists(rows, some=()):
    """Is this a page with things to choose from? It says how many there are, or it has the word filter, or numbers behind its choices."""
    return number_of(rows) is not None or any(r["role"] in ("Text", "Button", "Hyperlink") and len(r["label"]) < 40 and FILTERS.search(flat(r["label"])) for r in rows) or sum(bool(COUNTED.search(c.row["label"])) for c in some) > 2


def match(some, ask):
    """Those of the choices that are what he asked for. More than one: it cannot be told."""
    act, group = ask["act"], ask.get("group") or ""
    if act == "rating":
        want = [(c, stars(c.row["label"])) for c in some]
        exact = [c for c, s in want if s and s[0] == ask["least"] and s[1] == bool(ask.get("up"))]
        return exact or [c for c, s in want if s and s[0] == ask["least"] and s[1] and not ask.get("up")]
    if act == "price":
        want = ask.get("low"), ask.get("high")
        return [c for c in some if band(c.row["label"]) == want]
    want = canon(ask["text"], group)
    pool = [c for c in some if not group or c.group == group or c.group not in GROUPS]
    whole = [c for c in pool if any(canon(x, c.group or group) == want for x in c.names)]
    if whole:
        return [c for c in whole if canon(c.names[0], c.group or group) == want] or whole
    # "EU 42" when he says size 42, "Acme Tools" when he says brand Acme. Without the group it would be a guess
    return [c for c in pool if c.group == group and any(set(want) <= set(canon(x, group)) for x in c.names)] if want and group in ("size", "brand") else []


def orders(rows, asked=False):
    """The entries on the page that sort it. A menu with "Best sellers" and "New arrivals" at the top of a shop is none: either the word sort stands before them,
    or one of them is the price. asked: a menu to sort by was just opened, and these are what is new."""
    found = [(n, r, o) for n, r in enumerate(rows) if r["role"] in PRESS and r["role"] != "SplitButton" and r.get("enabled") is not False and not LEAD.match(flat(r["label"])) for o in [order(r["label"])] if o]
    piles = []
    for x in found:
        if piles and x[0] - piles[-1][-1][0] <= 4 and abs(x[1]["at"][1] - piles[-1][-1][1]["at"][1]) < 80:
            piles[-1].append(x)
        else:
            piles.append([x])
    word = lambda n: any(r["role"] == "Text" and len(r["label"]) < 40 and LEAD.match(flat(r["label"])) for r in rows[max(0, n - 4):n])
    return [(r, o) for pile in piles if asked or len(pile) > 1 and (word(pile[0][0]) or any(o.by == "price" for _, _, o in pile)) for _, r, o in pile]


def best(offers, ask):
    """The one entry of these (thing, Order) that sorts as he wants. Nothing if none does, or if two do."""
    natural = NATURAL.get(ask["by"], True)
    down = natural if ask.get("down") is None else ask["down"]
    mine = [(x, o) for x, o in offers if o.by == ask["by"]]
    fits = [(x, o) for x, o in mine if o.down == down] or [(x, o) for x, o in mine if o.down is None and (o.by in ("price", "name", "date", "rating") or down == natural)]
    least = min((o.plus for _, o in fits), default=0)
    fits = [(x, o) for x, o in fits if o.plus == least]
    return fits[0] if len(fits) == 1 else None


def sorters(rows):
    """What opens or holds the ways to sort: a drop-down, or a button that says so."""
    out = []
    for n, r in enumerate(rows):
        if r["role"] in ("ComboBox", "Button", "SplitButton", "Hyperlink") and r.get("enabled") is not False and len(r["label"]) < 80:
            text, before = flat(r["label"]), rows[n - 1] if n else None
            if before and n > 1 and rows[n - 2]["role"] in PRESS and before["label"] in rows[n - 2]["label"]:
                before = None                   # "Sort by: Best match" on the button before this one is not about this one
            word = before and before["role"] == "Text" and len(before["label"]) < 30 and LEAD.match(flat(before["label"]))
            if LEAD.match(text) or re.search(r"\b(?:and|und|et|y|e|en) (?:sort|sortieren|trier|ordenar|ordina|sorteren)$", text) or (r["role"] == "ComboBox" or word) and (order(r["label"]) or order(r.get("value")) or word):
                out.append(r)
    return out


def folds(rows, kind):
    """What has to be opened before this kind of filter shows: its own group, or all the filters."""
    sorts = {r["id"] for r, _ in orders(rows)}      # "Price" in a row of links to sort by opens nothing
    may = [r for r in rows if r["role"] in ("Button", "SplitButton", "Hyperlink") and r.get("enabled") is not False and len(r["label"]) < 40 and r["id"] not in sorts]
    own = [r for r in may if headed(r["label"]) == kind and (r["role"] != "Hyperlink" or str(r.get("value") or "").endswith("#"))] if kind else []
    every = [r for r in may if re.match(FILTERS.pattern, flat(r["label"])) and not headed(r["label"]) and not CLEAR.fullmatch(flat(r["label"])) and len(flat(r["label"]).split()) < 5 or re.fullmatch(r"(?:show |all |alle |more |tous les |todos los |tutti i )(?:the )?(?:filters?|filtres|filtros|filtri)", flat(r["label"]))]
    return own[:1] if len(own) == 1 else every[:1] if len(every) == 1 and not own else []


def boxes(rows, start=""):
    """The boxes for the lowest and the highest price, and the button that belongs to them."""
    low, high, group, head = None, None, start, 0
    for n, r in enumerate(rows):
        if r["role"] in ("Text", "Button", "Hyperlink") and (kind := headed(r["label"])):
            group, head = kind, n
        if r["role"] not in ("Edit", "Spinner") or r.get("is_password") or r.get("enabled") is False:
            continue
        before = rows[n - 1]["label"] if n and rows[n - 1]["role"] == "Text" and len(rows[n - 1]["label"]) < 20 else ""
        for name in (r["label"], r.get("hint"), before):
            text = re.sub(r"[-_]", " ", flat(re.sub(r"[-_]", " ", str(name or ""))))
            priced = any(rule.search(text) for rule in [re.compile(r"\b(?:price|preis|prix|precio|prezzo|prijs)")]) or group == "price" and (n - head < 14 or bool(start))
            text = re.sub(r"\b(?:price|preis|prix|precio|prezzo|prijs|eur|usd|gbp|in|the|enter|range|filter)\b|[^\w ]", " ", text)
            side = "low" if re.fullmatch(r"\s*(?:min(?:imum|imo|deste\w*)?|minimal\w*|from|von|ab|de|du|desde|da|dal|van|lowest|low)\s*", text) else "high" if re.fullmatch(r"\s*(?:max(?:imum|imo)?|massimo|máximo|höchst\w*|maximal\w*|to|bis|à|au|hasta|a|al|tot|highest|high|up to)\s*", text) else ""
            if priced and side:
                low, high = (low or r, high) if side == "low" else (low, high or r)
                break
    last = max((n for n, r in enumerate(rows) if r is low or r is high), default=None)
    go = next((r for r in rows[last + 1:last + 7] if r["role"] == "Button" and (GO.fullmatch(flat(r["label"])) or APPLY.fullmatch(flat(r["label"])))), None) if last is not None else None
    return low, high, go


def apply_of(rows, after=None):
    """The button that makes a ticked box count, if the page has one behind it."""
    start = next((n for n, r in enumerate(rows) if after and r["id"] == after["id"]), 0)
    return next((r for r in rows[start + 1:start + 60] if r["role"] in ("Button", "Hyperlink") and r.get("enabled") is not False and APPLY.fullmatch(flat(r["label"]))), None)


def chips(rows):
    """What the page shows as switched on, each with something to press that takes it off: (row, its words)."""
    out = []
    for r in rows:
        if r["role"] in ("Button", "Hyperlink") and 1 < len(r["label"]) < 70 and r.get("selected") is None:
            text = flat(re.sub("[\u00d7\u2715\u2716\u2a2f\u2573]", " signthatremoves ", r["label"]))        # an x that is only a letter is part of a name: "Xbox Series X"
            m = CHIP.fullmatch(text)
            if m and not CLEAR.fullmatch(text) and not re.search(r"\b(?:cart|basket|bag|wishlist|saved|warenkorb|panier|account)\b", text):
                out.append((r, re.sub(r"^(?:signthatremoves|filters?) | (?:signthatremoves|filters?)$", "", m[1] or m[2])))
    return out


def clearer(rows):
    """The one button that takes every filter off. "Clear all" can also stand over a list of messages, so without the word filter one has to stand near it."""
    near = lambda r, n: any(o["role"] in ("Text", "Button", "Hyperlink") and FILTERS.search(flat(o["label"])) for o in rows[max(0, n - 12):n + 3] if o is not r) or any(abs(c["at"][1] - r["at"][1]) < 60 for c, _ in chips(rows)) or any(o["role"] == "Button" and APPLY.fullmatch(flat(o["label"])) for o in rows[max(0, n - 2):n + 3])
    all_ = [(r, bool(FILTERS.search(flat(r["label"])))) for n, r in enumerate(rows) if r["role"] in ("Button", "Hyperlink") and r.get("enabled") is not False and CLEAR.fullmatch(flat(r["label"])) and (FILTERS.search(flat(r["label"])) or near(r, n))]
    sure = [r for r, named in all_ if named] or [r for r, _ in all_]
    return sure[0] if len(sure) == 1 else None


# ---- his words -------------------------------------------------------------------------------------------------------------------------
TELLS = re.compile(r"sort|order|first|zuerst|abord|primero|prima|eerst|trie|ordena|ordina|only|just|filter|under|below|less|cheap|expensive|over\b|above|more than|at least|at most|up to|max|min|between|stars?|limit|narrow|low|from")
VERB = (r"(?:(?:only|just) (?:show|display)(?: me)?|(?:show|list|display|give)(?: me)? (?:only|just)|filter(?: (?:it|them|these|this|those|the (?:results|list|products|items)))?(?: down)? (?:by|for|to|on)|(?:limit|narrow|restrict) (?:it|them|this|these|the (?:results|list|price))(?: down)? to|only|just)")
WHAT = r"(?:(?:the |any |all )?(?:ones|things|items|products|stuff|results|everything|anything|something)(?: (?:that (?:is|are|cost)|which are|for|with|priced))? )?"
SUM = r"(\d+(?:\.\d+)?|[a-z]+(?: [a-z]+){0,4}?)"
COIN = r"(?: (dollars?|bucks|euros?|pounds?|quid))?"
PRICE = [(way, re.compile(rf"(?P<verb>{VERB} |show me )?{WHAT}(?:(?:a |the )?price (?:of |is )?)?(?:{how}) {SUM}{COIN}(?: only)?")) for way, how in (
    ("high", r"under|below|less than|cheaper than|up to|at most|no more than|not more than|max(?:imum)?(?: price)?(?: of)?"), ("low", r"over|above|more than|at least|no less than|min(?:imum)?(?: price)?(?: of)?|starting (?:at|from)"))]
BETWEEN = re.compile(rf"(?P<verb>{VERB} |show me )?{WHAT}(?:(?:a |the )?price )?(?:between {SUM}{COIN} and|from {SUM}{COIN} to) {SUM}{COIN}(?: only)?")
RATED = re.compile(rf"(?P<verb>{VERB} |show me )?{WHAT}(?:the )?(?P<least>at least |a minimum of |min(?:imum)? )?(?:rated |a rating of )?(?P<n>\d(?:\.\d)?|one|two|three|four|five)(?P<a> stars?)?(?P<up> (?:and|or) (?:up|more|higher|above|better)| plus| minimum)?(?P<b> stars?)?(?: (?:ones|items|products|ratings?|reviews?|only))*")
OFF = re.compile(r"(?:(?:take|turn|switch) off|remove|clear|drop|get rid of|undo|delete) (?:the |that |this |my |that last |the last )(?P<a>[\w. ]+? )??filter(?: again)?|(?:take|turn|switch) (?:the |that |this |my |that last |the last )(?P<b>[\w. ]+? )??filter (?:off|away)(?: again)?")
CLEARS = re.compile(r"(?:(?:clear|remove|reset|delete|drop|get rid of|undo|(?:take|turn|switch) off) (?:all(?: of)? )?(?:the |my |these |those |every |all )?filters|(?:clear|reset|remove) every filter|(?:take|turn|switch) (?:all(?: of)? )?(?:the |my |these |those )?filters (?:all )?off)(?: again)?")
SORTS = re.compile(r"(?:(?:sort|order|arrange)(?: (?:it|this|these|them|everything|all|(?:the |these |those )?(?:results|list|products|items|shoes|page)))?(?: again)? (?:by|from)|sort(?: (?:it|this|these|them))?|sortiere?(?: (?:es|das|die (?:ergebnisse|treffer|liste|artikel|produkte|angebote|schuhe)))? nach|tri(?:e|er|ez)(?:-les)?(?: les (?:résultats|articles|produits|offres|annonces|chaussures))? par|ordena(?:r|los)?(?: los (?:resultados|productos|artículos|zapatos))? por|ordina(?:re|li)?(?: i (?:risultati|prodotti))? per|sorteer(?: \w+)? op) (?P<x>.+)")
AHEAD = re.compile(r"(?:(?:show|list|put|give|display)(?: me)? (?:the )?|(?:the )?)?(?P<x>.+ (?:first|zuerst|d'abord|en premier|primero|per primi|eerst))")
ONES = re.compile(rf"(?P<v>{VERB}) (?:the |things |items |products |anything |stuff )?(?:that are |that is |which are |in (?!stock\b)|with |from )?(?P<x>.+?)(?P<ones> (?:ones|items|products|things|only))?")
LABELS = re.compile(r"(?P<g>size|colou?r|brand|material)s? (?P<x>.+)|(?P<y>.+) (?P<h>size|colou?r|brand)")
# "Only show unread" belongs to a mail program, "only show me the first page" to nobody here
ELSE = re.compile(r"\b(?:unread|read|starred|flagged|important|e ?mails?|mails?|messages?|chats?|dms?|inbox|notes?|files?|folders?|photos?|pictures?|videos?|songs?|tabs?|windows?|apps?|desktop|screens?|pages?|rows?|columns?|cells?|tables?|today|tomorrow|yesterday|week|month|monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
                  r"what|where|when|who|why|how|which|if|because|i|i'm|you|your|my|mine|me|us|we|he|she|they|it|its|this|that|these|those|his|her|him|them|first|second|third|last|next|previous|top|bottom|left|right|one|summary|answers?|time|not|no|don't|without|except|kidding|joking|checking|asking|looking|thinking|a|an|"
                  r"comments?|headlines?|titles?|links?|text|images?|lyrics|subtitles|captions|minutes?|seconds?|hours?|days?|bit|little|more|less|for|to|of|or)\b")
# "Only open the new ones", "only delete the red ones": to be done by the planner, no words of a filter. "Open box" and "like new" are
DOES = re.compile(r"(?:open|click|press|tap|hit|buy|order|get|delete|remove|erase|like|unlike|follow|unfollow|take|pick|choose|select|deselect|keep|leave|skip|ignore|play|watch|hear|tick|check|uncheck|untick|mark|highlight|circle|underline|download|upload|save|copy|paste|cut|move|drag|drop|"
                  r"count|translate|change|edit|rename|replace|fix|repair|use|run|test|try|send|post|share|reply|write|type|say|add|put|insert|include|accept|approve|decline|reject|merge|close|start|stop|want|need|bring|go|look|find|search|fill|print|archive|block|mute|cancel|do|make|draw|turn|switch|let|see|call|book|pay|pin|explain|compare)\b(?! (?:box|new\b(?! ones)))")
SUMS = {**{w: n for w, n in reflex.NUMBERS.items()}, **reflex.TENS, "a": 1}


def amount(text):
    """"One hundred and fifty", "a hundred", "1.5 thousand" or 150."""
    if re.fullmatch(r"\d+(?:\.\d+)?", text or ""):
        return float(text)
    total, now, last = 0, 0, ""
    for x in (text or "").split():
        if x == "and" and last in ("hundred", "thousand"):
            pass
        elif x == "hundred" and 0 < now < 100:
            now *= 100
        elif x == "thousand" and now:
            total, now = total + now * 1000, 0
        elif x in SUMS and (not last or last in ("hundred", "thousand", "and") or last in reflex.TENS and SUMS[x] < 10) and not (x == "a" and last):
            now += SUMS[x]
        else:
            return None
        last = x
    return float(total + now) if last not in ("", "a", "and") else None


def heard(text):
    """His words, small and plain, with "$50" as 50 dollars and "4+" as 4 and up."""
    text = str(text or "").lower().replace("\u2019", "'")
    for sign, name in (("$", "dollars"), ("\u20ac", "euros"), ("\u00a3", "pounds")):
        text = re.sub(rf"{re.escape(sign)} ?(\d[\d.,]*\d|\d)|(\d[\d.,]*\d|\d) ?{re.escape(sign)}", lambda m: f"{m[1] or m[2]} {name}", text)
    text = flat(re.sub(r"\ba-z\b", "a to z", re.sub(r"(\d)\+(?: stars?)?", r"\1 stars and up", text)).replace("+", " "))
    bare = reflex.START.sub("", text + " ").strip()
    if re.search(r"\bjust the $", text[:len(text) - len(bare)] + "the ") and re.match(r"the .+ ones\b", bare):
        bare = "only " + bare                   # "just the blue ones": there the word is no politeness
    return reflex.END.sub("", bare).strip()


def wants(text):
    """What he asks of the page's filters, or nothing. Certain means that every word is understood; whether the page has it is seen later."""
    if len(text) > 90 or not TELLS.search(text.casefold()):
        return None
    said = heard(text)
    end = said.split()[-1:] or [""]
    if end[0] in reflex.UNFINISHED | {"by", "and", "or", "from", "is", "not", "than", "between", "only", "just", "and up to"}:
        return None
    if CLEARS.fullmatch(said) or re.fullmatch(r"(?:please )?no (?:more )?filters(?: please)?", flat(text)):     # there "no" is no politeness
        return dict(act="clear")
    if m := OFF.fullmatch(said):
        what = (m["a"] or m["b"] or "").strip()
        return None if ELSE.search(what) or len(what.split()) > 3 else dict(act="off", **({"text": what} if what else {}))
    m = SORTS.fullmatch(said)
    o = order(m["x"]) if m else None
    if not m:
        m = AHEAD.fullmatch(said) if not re.match(r"order\b", said) else None         # that would be buying it
        o = order(m["x"]) if m else order(said) if re.search(rf"\b(?:{UP}|{DOWN})$", said) and not re.match(r"order\b", said) else None
    if o and not o.plus:
        return dict(act="sort", by=o.by, **({} if o.down is None else {"down": o.down}))
    coin = lambda x: {"coin": CURRENCY[x]} if x else {}
    if m := BETWEEN.fullmatch(said):
        a, b = amount(m[2] or m[4]), amount(m[6])
        if a is not None and b is not None and a < b:
            c = m[3] or m[5] or m[7]
            return dict(act="price", low=a, high=b, **coin(c)) if c or m["verb"] or m[2] else None
    for way, rule in PRICE:
        if m := rule.fullmatch(said):
            n, c = amount(m[m.re.groups - 1]), m[m.re.groups]
            if n is not None and (c or m["verb"] or " price " in f" {said}"):
                return {"act": "price", way: n, **coin(c)}
    if (m := RATED.fullmatch(said)) and (m["a"] or m["b"]):
        n = float(amount(m["n"]))
        up = bool(m["up"] or m["least"])
        return dict(act="rating", least=n, up=up) if n <= 5 and (up or m["verb"]) else None
    if reflex.JOINED.search(said):
        return None
    if not (m := ONES.fullmatch(said)):
        return None
    x, verb = m["x"], m["v"]
    group = ""
    if g := LABELS.fullmatch(x):
        group, x = (g["g"] or g["h"]).replace("color", "colour"), g["x"] or g["y"]
    known = group or re.fullmatch(rf"{COLOURS}|{FACTS}", x)
    if ELSE.search(x) and not known or len(x.split()) > 4 or not re.search(r"\w", x) or x in ("size", "colour", "color", "brand", "price", "rating", "date") or (re.match(r"[\d.]+(?: |$)", x) or amount(x) is not None) and not group:
        return None
    if verb in ("only", "just") and not known and DOES.match(x):
        return None
    if verb in ("only", "just") and not (m["ones"] or known) or verb == "just" and not m["ones"]:
        return None
    return dict(act="filter", text=x, **({"group": group} if group else {"group": "colour"} if re.fullmatch(COLOURS, x) else {}))


def kind_of(ask):
    """The group of filters in which this would stand, as far as the words say."""
    if ask["act"] in ("price", "rating"):
        return ask["act"]
    return ask.get("group") or dict(freedelivery="delivery", instock="stock", onsale="offers").get("".join(canon(ask.get("text"))), "")


def plainly(ask):
    n = lambda x: f"{x:g}"
    if ask["act"] == "price":
        c = ask.get("coin", "")
        return f"{c}{n(ask['low'])} to {c}{n(ask['high'])}" if ask.get("low") is not None and ask.get("high") is not None else f"under {c}{n(ask['high'])}" if ask.get("high") is not None else f"from {c}{n(ask['low'])}"
    return f"{n(ask['least'])} stars" + (" and up" if ask.get("up") else "") if ask["act"] == "rating" else f"{ask['group']} {ask['text']}" if ask.get("group") in ("size", "brand") else str(ask.get("text") or "")


# ---- the part that presses -------------------------------------------------------------------------------------------------------------
ELSEWHERE = re.compile(r"^(?:https?://)?(?:docs|sheets|mail|drive|calendar|outlook|photos)\.|(?:^|\.)(?:office|sharepoint|notion|airtable|onedrive|slack|discord)\.|^view-source:", re.I)     # tables and mail have sorting of their own
WAIT = 5                                        # seconds until the list has to be a new one
Seen = namedtuple("Seen", "url many links prices")


def seen_in(rows, url):
    return Seen(url, number_of(rows), tuple(r["label"] for r in rows if r["role"] == "Hyperlink"), tuple(prices(rows)))


class Sift:
    DO, WHOLE = {"sift"}, True                  # quick() gets his words as they came: "$1,200.50" does not survive being cut to plain words
    PROMPT = """
    {"do":"sift","act":"sort","by":"price","down":false}     a shop's or site's own sort order: price, date, rating, popular, name.
    {"do":"sift","act":"filter","text":"blue","group":"colour"}     its own filters. Also {"act":"price","low":10,"high":50}, {"act":"rating","least":4,"up":true}, "off" with text, "clear"."""
    SHORT = '''sift: {"do":"sift","act":"sort","by":"price"} or "act":"filter","text":"blue": the site's own.'''

    def __init__(self, host):
        self.host, self.last, self.outcome, self.opened = host, None, "", []

    def check(self):
        self.host.terppilot.check()

    def quick(self, said, window):
        if not (window is not None and hasattr(window, "tap") and str(window.app).casefold() in reflex.BROWSERS) or self.foreign(window):
            return None
        ask = wants(said)
        # more to come, perhaps: "only show size 42 ... in blue", "sort by price ... high to low", "clear all filters ... except the size"
        return ask and dict(do="sift", **ask, **({} if ask.get("down") is not None else dict(more=True)))

    def foreign(self, window):
        return bool(ELSEWHERE.search(urlsplit(getattr(window, "url", "") or "").netloc))

    def serve(self, step, page):
        if page is None or not hasattr(page, "tap"):
            raise Unsure("there is no web page in front")
        ask = {k: v for k, v in step.items() if k not in ("do", "more", "mark")}
        act, self.outcome, self.opened = str(ask.get("act") or ""), "", []
        ask["act"] = act
        for k in ("low", "high", "least"):
            if ask.get(k) is not None:
                ask[k] = float(ask[k])
        if act == "price" and ask.get("low") is None and ask.get("high") is None or act == "filter" and not ask.get("text") or act == "rating" and ask.get("least") is None or act == "sort" and not ask.get("by"):
            raise Trouble("that says not what to look for")
        self.read(page)
        if self.foreign(page):
            raise Unsure("this page has its own way to do that")
        does = dict(sort=self.sort, filter=self.filter, price=self.filter, rating=self.filter, off=self.off, clear=self.clear).get(act)
        if not does:
            raise Trouble(f"there is no sift step {act!r}")
        does(page, ask)

    # ---- looking and pressing ---------------------------------------------
    def read(self, page):
        page.steady()
        return tidied(page.body)

    def whole(self, page):
        """All of the page, also what he has scrolled past: the filters are mostly at the top."""
        import page as pages                    # here, because it needs Windows, and the first half of this file does not
        a = pages.client()
        if not page.doc:
            return []
        try:
            return tidied(pages.rows_of(page.doc.FindAllBuildCache(4, a.kinds, a.wanted), pages.Known.of(page.at["window_id"]), True))
        except pages.comtypes.COMError:
            return []

    def looks(self, page):
        """First what he sees, then the whole page."""
        yield self.read(page)
        self.check()
        yield self.whole(page)

    def ready(self, page, row):
        """The control as it is now, in view, if it still says the same."""
        if row["id"] not in page.rows:
            import surf
            surf.seen(page, row)
            page.steady()
        now = page.rows.get(row["id"])
        if not now or now["label"] != row["label"]:
            raise Trouble("the page changed while I was at it")
        return now

    def allowed(self, page, step):
        """The same question as for every other press. What it asks is answered by him and by nobody else."""
        what = self.host.terppilot.risk(step, page)
        if what and not self.host.approve(what):
            raise Trouble("I left it as it is")
        self.check()

    def press(self, page, row):
        self.check()
        row = self.ready(page, row)
        self.allowed(page, dict(do="click", id=row["id"]))
        page.steady()
        row, was = self.ready(page, row), row       # a page can change while he thinks, and his yes was for what stood there
        if row["role"] == "Hyperlink" and row.get("value") != was.get("value"):
            raise Trouble("the page changed while I was at it")
        self.host.terppilot.touch(row)
        page.click(row)

    def write(self, page, row, value):
        self.check()
        row = self.ready(page, row)
        self.allowed(page, dict(do="set", id=row["id"], value=value))
        self.host.terppilot.touch(row)
        page.set(row, value)

    def names_in(self, page, row):
        """The entries of a drop-down. One that is closed may not tell them, so it is opened, read and closed again."""
        row = self.ready(page, row)
        if names := page.options.get(row["id"]):
            return names
        import knobs
        p = knobs.opener(row["el"])
        if not p:
            return []
        had = {r["id"] for r in page.body}
        try:
            p.Expand()
            knobs.until(lambda: knobs.elements(row["el"], 50007) or any(r["id"] not in had and r["role"] in ("ListItem", "MenuItem") for r in page.steady().body), 1.2)
            time.sleep(.05)
            names = [e.CurrentName or "" for e in knobs.elements(row["el"], 50007)] or [r["label"] for r in page.steady().body if r["id"] not in had and r["role"] in ("ListItem", "MenuItem")]
            p.Collapse()
        except knobs.COMError:
            return []
        knobs.until(lambda: not p.CurrentExpandCollapseState, .4)
        page.steady()
        return names

    def grown(self, page, had, test, most=2.5):
        """What is new on the page after something was opened, as soon as it passes the test and stands still."""
        end, last = time.perf_counter() + most, None
        while time.perf_counter() < end:
            self.check()
            rows = self.read(page)
            new = [r for r in rows if r["id"] not in had]
            now = [(r["id"], r["at"]) for r in new]
            if new and now == last and test(new):
                return rows, new
            last = now
            time.sleep(.06)
        return self.read(page), []

    def until(self, page, test, most=WAIT):
        """Read until this holds and the page stands still. Gives the rows, or nothing."""
        end, last = time.perf_counter() + most, None
        while time.perf_counter() < end:
            self.check()
            try:
                rows = self.read(page)
            except Private:
                raise
            except Stop:                        # between two pages there is nothing to read
                time.sleep(.06)
                continue
            if bad := webstate.wrong(page):     # another list than before, but not one of things
                raise Trouble(bad.rstrip("."))
            now = seen_in(rows, page.url)
            if test(rows, now) and now == last:
                return rows
            last = now
            time.sleep(.12)
        return None

    def left(self, rows):
        n = number_of(rows)
        return "" if n is None else ", and nothing is left" if n == 0 else f", {n} result{'s' * (n != 1)}"

    # ---- the order ----------------------------------------------------------
    def sort(self, page, ask):
        for whole, rows in enumerate(self.looks(page)):
            for box in [r for r in sorters(rows) if r["role"] == "ComboBox"][:3]:
                was = str(box.get("value") or "")
                names = self.names_in(page, box)
                offers = [(x, o) for x in names for o in [order(x)] if o]
                if len(offers) < 2:
                    continue
                hit = best(offers, ask)
                if not hit:
                    raise Unsure(f"the page sorts only by: {', '.join(names)[:300]}")
                before = seen_in(self.read(page), page.url)
                if flat(was) == flat(hit[0]):
                    return self.sorted(page, ask, hit, before, None, already=True)
                self.write(page, box, hit[0])
                shows = lambda rows: any(r["role"] == "ComboBox" and flat(hit[0]) in (flat(r.get("value")), flat(r["label"])) for r in rows)
                return self.sorted(page, ask, hit, before, shows, back=was if order(was) else "")
            offers = orders(rows)
            if hit := best(offers, ask):
                return self.entry(page, ask, hit, rows)
            for b in [r for r in sorters(rows) if r["role"] != "ComboBox"][:1]:
                had = {r["id"] for r in rows}
                self.press(page, b)
                self.opened.append(b["label"])
                _, new = self.grown(page, had, lambda new: len(orders(new, True)) > 1)
                offers = orders(new, True)
                if hit := best(offers, ask):
                    return self.entry(page, ask, hit, rows, opener=b)
                raise Unsure(f"I opened {b['label']!r}, and none of what it offers is certainly that")
            if offers:
                raise Unsure("the page has no such order, or two of them")
        raise Unsure("this page has nothing to sort it by")

    def entry(self, page, ask, hit, rows, opener=None):
        """Press one entry, and look what became of it."""
        row, o = hit
        before = seen_in(rows, page.url)
        if row.get("selected") and o.down is not None and not opener:
            return self.sorted(page, ask, (row["label"], o), before, None, already=True)
        self.press(page, row)
        name = flat(row["label"])

        def chosen(rows):
            if any(r["role"] in PRESS and r.get("selected") and flat(r["label"]) == name for r in rows):
                return True
            return opener is not None and any(r["role"] in PRESS and r["label"] != opener["label"] and flat(r["label"]).endswith(name) and LEAD.match(flat(r["label"])) for r in rows)
        shows = chosen
        if opener and (go := apply_of(self.read(page), row)):
            self.press(page, go)                # a drawer that waits for "Show 48 results"
            shows = None
        return self.sorted(page, ask, (row["label"], o), before, shows, again=None if opener else row)

    def sorted(self, page, ask, hit, before, shows, already=False, back="", again=None):
        """Say so only when the page shows it. The prices themselves have the last word: "cheapest first" with the dearest on top is not done."""
        name, o = hit
        natural = NATURAL.get(ask["by"], True)
        want = natural if ask.get("down") is None else ask["down"]
        # other links alone can be an advert that turns over
        changed = lambda rows, now: now.url != before.url or now.prices != before.prices or now.links != before.links and (not before.prices or bool(shows and shows(rows)))
        rows = self.read(page) if already else self.until(page, changed, 2.5 if shows else WAIT) or shows and self.until(page, lambda rows, now: shows(rows), 1)
        if not rows:
            raise Trouble(f"I chose {name!r}, but the list did not change")
        if ask["by"] == "price":
            way = runs(prices(rows))
            if way is not None and way != want and o.down is None and again:
                now = seen_in(rows, page.url)       # one that only says "Price" turns round at each press
                fresh = next((r for r, x in orders(rows) if x == o and flat(r["label"]) == flat(again["label"])), None)
                if fresh:
                    self.press(page, fresh)
                    rows = self.until(page, lambda _, x: x.prices != now.prices) or rows
                    way = runs(prices(rows))
            if way is not None and way != want:
                raise Trouble(f"I chose {name!r}, but the prices do not go from {'high to low' if want else 'low to high'}")
            if way is None and o.down is None:
                raise Trouble(f"it is sorted by {name!r} now, but I cannot tell which way")
            name = name if o.down is not None else f"{name}, {'high to low' if want else 'low to high'}"
        if back:
            undo.note(self.host, "setting", "the sort order", self.here(page, lambda: self.reorder(page, back)))
        self.outcome = f"{'It was already sorted' if already else 'Sorted'} by {name}{self.left(rows)}."

    def here(self, page, back):
        """For undo: only while the same list is showing. Another shop has a "Blue" as well."""
        at = lambda: urlsplit(page.url)[1:3]
        was = at()

        def run():
            self.read(page)
            if at() != was:
                raise undo.Gone("That list is not showing any more.")
            back()
        return run

    def reorder(self, page, name):
        """Undo: the entry of the drop-down that was chosen before."""
        rows = self.read(page)
        box = next((r for r in sorters(rows) if r["role"] == "ComboBox"), None)
        if not box:
            raise undo.Gone("That list is not showing any more.")
        self.write(page, box, name)

    # ---- the filters --------------------------------------------------------
    def coins(self, rows, ask):
        """Fifty dollars are not fifty euros."""
        signs = {m[1] or m[4] for r in rows if r["role"] == "Text" and len(r["label"]) < 30 for m in [MONEY.fullmatch(" ".join(r["label"].split()))] if m}
        if ask.get("coin") and signs and ask["coin"] not in signs:
            raise Unsure(f"the prices here are in {' and '.join(sorted(signs))}, not in {ask['coin']}")

    def filter(self, page, ask):
        kind, there = kind_of(ask), False
        for whole, rows in enumerate(self.looks(page)):
            new, start = [], ""
            for _ in range(3):
                some = choices(rows, page.url)
                fresh = {r["id"] for r in new}
                some = choices(new, page.url, start) + [c for c in some if c.row["id"] not in fresh]
                there = there or lists(rows, some)
                if there:
                    if ask["act"] == "price":
                        self.coins(rows, ask)
                    hits = match(some, ask)
                    if len(hits) > 1:
                        raise Unsure(f"{len(hits)} choices here fit {plainly(ask)}: " + ", ".join(repr(c.row["label"][:40]) for c in hits[:4]))
                    if hits:
                        return self.choose(page, ask, hits[0], rows)
                    if ask["act"] == "price":
                        low, high, go = boxes(new, start) if start == "price" else boxes(rows)
                        if (low or ask.get("low") is None) and (high or ask.get("high") is None):
                            return self.span(page, ask, low, high, go, rows)
                fold = next((f for f in folds(rows, kind) if f["label"] not in self.opened), None) if there and not any(c.group == kind and kind for c in some if ask["act"] != "price") else None
                if not fold:
                    break
                self.press(page, fold)
                self.opened.append(fold["label"])
                had = {r["id"] for r in rows}
                rows, new = self.grown(page, had, lambda new: bool(new), 1.5)
                start = headed(fold["label"]) or ""
        raise Unsure(f"this page has no filter that is just {plainly(ask)}" + (f". I opened {' and '.join(self.opened)}" if self.opened else ""))

    def stands(self, rows, ask):
        """Does the page show this filter as switched on?"""
        return any(c.on for c in match(choices(rows, ""), ask)) or any(self.is_chip(text, ask) for _, text in chips(rows))

    def is_chip(self, text, ask):
        if ask["act"] == "price":
            n = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)]
            return bool(n) and all(x in n for x in (ask.get("low"), ask.get("high")) if x is not None)
        if ask["act"] == "rating":
            rating = stars(text)
            return bool(rating and rating[0] == ask["least"] and (rating[1] or not ask.get("up")))
        group = ask.get("group") or ""
        return canon(text, group) == canon(ask["text"], group)

    def choose(self, page, ask, c, rows):
        if c.on:
            self.outcome = f"{c.names[0]} is on already{self.left(rows)}."
            self.last = page.at["window_id"], ask, time.time(), ""
            return
        before = seen_in(rows, page.url)
        name = next((x for x in c.names[::-1] if ask["act"] == "filter" and canon(x, c.group) == canon(ask["text"], c.group)), c.names[0])
        self.press(page, c.row)
        self.finish(page, ask, name, before, c.row, group=c.group)
        undo.note(self.host, "setting", f"the filter {name}", self.here(page, lambda: self.off(page, dict(ask, act="off", was=ask))))

    def finish(self, page, ask, name, before, row, kept=None, group=""):
        """After a choice: the list has to be another one, or the page has to show that it is on. If it waits for its button, that is pressed."""
        moved = lambda now: now.url != before.url or now.many != before.many or now.prices != before.prices
        other = lambda now: moved(now) or now.links != before.links
        go = apply_of(self.read(page), row)
        rows = self.until(page, lambda rows, now: other(now), .8 if go else 2.5)
        if not rows or go and any(r["id"] == go["id"] for r in rows) and (self.opened or not other(seen_in(rows, page.url))):
            go = apply_of(self.read(page), row)
            if go:
                was = seen_in(self.read(page), page.url)
                self.press(page, go)
                rows = self.until(page, lambda rows, now: now != was or all(r["id"] != go["id"] for r in rows), WAIT) or rows
        rows = rows or self.read(page)
        now = seen_in(rows, page.url)
        on = self.stands(rows, ask) or bool(kept and kept(rows))
        # A changed result count cannot confirm a different rating shown by the page.
        if not on and (not moved(now) or ask["act"] == "rating" and any(stars(text) for _, text in chips(rows))):
            raise Trouble(f"I chose {name!r}, but the page does not show that it took it")
        self.last = page.at["window_id"], ask, time.time(), before.url
        more = [x for _, x, g in self.on(rows, page) if g and g == group and canon(x, g) != canon(name, g)]       # two sizes at once show both
        self.outcome = f"Filtered by {name}{', and still by ' + more[0] if more else ''}{self.left(rows)}." if other(now) else f"{name} is on, but the list is still the same{self.left(rows)}."

    def span(self, page, ask, low, high, go, rows):
        """Two boxes for the price. What the page had in the other box stays, unless it cannot go with this."""
        before, last = seen_in(rows, page.url), high or low
        for box, value in ((low, ask.get("low")), (high, ask.get("high"))):
            if box and value is not None:
                self.write(page, box, f"{value:g}")
                last = box
        if go:
            now = next((r for r in self.read(page) if r["id"] == go["id"]), None)
            if not now:
                raise Trouble("I filled in the price, but its button is gone")
            self.press(page, now)
        elif not self.until(page, lambda rows, now: now != before, 1.2) and not apply_of(self.read(page), last):
            self.allowed(page, dict(do="key", keys="enter"))
            page.key("enter")
        fits = lambda rows: (lambda n: len(n) > 2 and before.prices != tuple(n) and sum((ask.get("low") or 0) <= x <= (ask.get("high") or 1e12) for x in n) > .8 * len(n))(prices(rows))
        self.finish(page, ask, plainly(ask), before, last, fits)

    # ---- taking them off ------------------------------------------------------
    def on(self, rows, page):
        """What is switched on, each once: (row to press, its words, its group). A tick that can be taken out comes before a cross: that one asks first."""
        out = [(c.row, c.names[-1] if c.group in ("colour", "brand", "delivery") else c.names[0], c.group) for c in choices(rows, page.url) if c.on and c.row["role"] in ("CheckBox", "Button") and (c.group in GROUPS or COUNTED.search(c.row["label"]) or lists(rows))]
        known, groups = [canon(name, group) for _, name, group in out], {" ".join(canon(x, c.group)): c.group for c in choices(rows, page.url) for x in c.names if c.group in GROUPS}
        return out + [(r, text, groups.get(" ".join(canon(text)), "")) for r, text in chips(rows) if canon(text) not in known]

    def found_on(self, page):
        """The rows, and what is on in them. Some pages show it only in the drawer with all the filters."""
        for rows in self.looks(page):
            if lists(rows) or chips(rows):
                if some := self.on(rows, page):
                    return rows, some
                if clearer(rows):
                    return rows, []
                if fold := folds(rows, ""):
                    self.press(page, fold[0])
                    self.opened.append(fold[0]["label"])
                    rows, _ = self.grown(page, {r["id"] for r in rows}, bool, 1.5)
                    if some := self.on(rows, page):
                        return rows, some
        return self.read(page), []

    def off(self, page, ask):
        text = str(ask.get("text") or "")
        recent = self.last if self.last and self.last[0] == page.at["window_id"] and time.time() - self.last[2] < 900 else None
        was = ask.get("was") or (recent[1] if recent and not text else None)
        if recent and was == recent[1] and (back := self.way_back(page, recent[3])):
            before = seen_in(self.read(page), page.url)
            self.press(page, back)
            rows = self.until(page, lambda rows, now: now.url != before.url)
            if not rows:
                raise Trouble("the page did not go back to how it was")
            self.last, self.outcome = None, f"{plainly(was)} is off{self.left(rows)}."
            return
        rows, some = self.found_on(page)
        if not some:
            raise Unsure("I see no filter that is on")
        if was and was["act"] != "filter":
            hits = [x for x in some if self.is_chip(x[1], was)]
        elif was or text:
            group, want = (was or ask).get("group") or "", str((was or ask).get("text") or "")
            hits = [x for x in some if canon(x[1], x[2] or group) == canon(want, x[2] or group)] or [x for x in some if x[2] and x[2] == headed(want)]
        else:
            hits = some
        if len(hits) != 1:
            raise Unsure("these filters are on: " + ", ".join(x[1] for x in some[:8]))
        self.gone(page, hits[0], rows)

    def stuck(self, rows, page):
        """Round buttons that are on: those cannot be taken out, only changed for another one."""
        return [c.names[0] for c in choices(rows, page.url) if c.on and c.row["role"] == "RadioButton" and c.group in GROUPS and not re.match(r"(?:all|any|alle|tou[st]|todos?|todas?|tutt[ie])\b", flat(c.names[0]))]

    def way_back(self, page, url):
        """Where filters are links, the one that is on leads to the address from before."""
        at = lambda x: (urlsplit(x).netloc, urlsplit(x).path, sorted(parse_qsl(urlsplit(x).query)))
        hits = [r for r in self.read(page) if r["role"] == "Hyperlink" and r["label"] and at(str(r.get("value") or "")) == at(url)] if url and at(url) != at(page.url) else []
        return hits[0] if len(hits) == 1 else None

    def gone(self, page, hit, rows, use=True):
        """Take one off. use: also press the button that a drawer waits for."""
        row, name, group = hit
        before = seen_in(rows, page.url)
        self.press(page, row)
        def still(rows):
            return any(canon(label, kind or group) == canon(name, group) for _, label, kind in self.on(rows, page)
                       if use or not group or not kind or kind == group)
        rows = self.until(page, lambda rows, now: not still(rows) and now != before, 1 if apply_of(rows, row) else 2.5) or self.until(page, lambda rows, now: not still(rows), .6)
        if rows is None:
            raise Trouble(f"{name} is still on")
        if use:
            rows = self.used(page, rows, before)
            self.last, self.outcome = None, f"{name} is off{self.left(rows)}."

    def used(self, page, rows, before):
        now = seen_in(rows, page.url)
        if (go := apply_of(rows)) and (self.opened or now == before):
            self.press(page, go)
            rows = self.until(page, lambda rows, x: x != now or all(r["id"] != go["id"] for r in rows)) or self.read(page)
        return rows

    def clear(self, page, ask):
        rows, some = self.found_on(page)
        button = clearer(rows)
        if not some and not button:
            raise Unsure("I see no filter that is on")
        before = seen_in(rows, page.url)
        if button:
            self.press(page, button)
            rows = self.until(page, lambda rows, now: now != before or some and not self.on(rows, page), 3) or self.read(page)
        for _ in range(8):                      # one after the other: without such a button, or what it left on
            if not (some := self.on(rows, page)):
                break
            self.gone(page, some[0], rows, use=False)
            rows = self.read(page)
        if some := [x[1] for x in self.on(rows, page)] + self.stuck(rows, page):
            raise Trouble("some filters are still on: " + ", ".join(some[:5]))
        rows = self.used(page, rows, before)
        self.last, self.outcome = None, f"All filters are off{self.left(rows)}."

    # ---- the rest of what an add-on has -------------------------------------
    def around(self):
        return ""

    def told(self, step):
        return words.shown(self.outcome).rstrip(".") or "Did it"

    def stop(self):
        pass                                    # it asks before every move whether he said stop

    def close(self):
        pass
