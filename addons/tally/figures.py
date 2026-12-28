"""Finds the numbers in a line of text, each with what it counts: "Blue mug, was €1.250,00, now 999,- €" has two prices, and the first is an old one.

    figures(text)   every number that can be told, as Figure. Dates, times, phone numbers, order numbers and versions are none
    settle(all)     what 1.234 means is not in the number itself: the other numbers of the window may tell. Where they do not, the second way to read it is kept in .other

Exact all the way: the letters become a Decimal, never a float.
"""
import re
from dataclasses import dataclass, field
from decimal import Decimal

# code: (one, many, how it stands on a page). Words and signs in any case, three letters only as capitals: "try 5" is no Turkish lira.
MONEY = dict(
    CAD=("Canadian dollar", "Canadian dollars", r"CAD?\$|C\$|CAD\b"), AUD=("Australian dollar", "Australian dollars", r"AU?\$|AUD\b"), NZD=("New Zealand dollar", "New Zealand dollars", r"NZ\$|NZD\b"),
    HKD=("Hong Kong dollar", "Hong Kong dollars", r"HK\$|HKD\b"), SGD=("Singapore dollar", "Singapore dollars", r"S\$|SGD\b"), MXN=("Mexican peso", "Mexican pesos", r"MX\$|MXN\b"), BRL=("real", "reais", r"R\$|BRL\b|(?i:reais\b)"),
    USD=("dollar", "dollars", r"US ?\$|\$|USD\b|(?i:dollars?\b)"), EUR=("euro", "euros", r"€|EUR\b|(?i:euros?\b)"), GBP=("pound", "pounds", r"£|GBP\b"), CHF=("franc", "francs", r"CHF\b|(?i:franken\b|francs?\b)"),
    JPY=("yen", "yen", r"[¥￥]|JPY\b|円|(?i:yen\b)"), CNY=("yuan", "yuan", r"CNY\b|RMB\b|元"), INR=("rupee", "rupees", r"₹|INR\b|Rs\.?(?![^\W\d])|(?i:rupees?\b)"), PLN=("zloty", "zloty", r"zł|PLN\b"), CZK=("Czech crown", "Czech crowns", r"Kč|CZK\b"),
    SEK=("Swedish crown", "Swedish crowns", r"SEK\b"), NOK=("Norwegian crown", "Norwegian crowns", r"NOK\b"), DKK=("Danish crown", "Danish crowns", r"DKK\b"), KR=("crown", "crowns", r"kr\b\.?"),
    TRY=("lira", "lira", r"₺|TRY\b"), KRW=("won", "won", r"₩|KRW\b"), RUB=("rouble", "roubles", r"₽|RUB\b"), UAH=("hryvnia", "hryvnia", r"₴|UAH\b"), ILS=("shekel", "shekels", r"₪|ILS\b"), HUF=("forint", "forint", r"HUF\b|Ft\b"))
CUR = "(?:" + "|".join(rf"(?<![^\W\d_]){look}" for _, _, look in MONEY.values()) + ")"
UNITS = "kg g mg km cm mm m ml cl l lb lbs oz ft kWh Wh W GB MB TB KB hours hour hrs h minutes min days nights °C °F".split()
ONE = {"hour": "hours", "hrs": "hours", "h": "hours", "minutes": "min", "lbs": "lb"}

ENGLISH = set("USD GBP CAD AUD NZD HKD SGD MXN INR JPY CNY KRW ILS".split())             # money that is written 1,234.50

GAP = "\u00a0\u202f\u2009"
NUM = re.compile(rf"\d+(?:[.,'\u2019{GAP}]\d+| \d{{3}}(?!\d))*")
MONTHS = r"(?:jan(?:uary|uar)?|feb(?:ruary|ruar)?|m[aä]r(?:ch|z)?|apr(?:il)?|may|mai|june?|juni|july?|juli|aug(?:ust)?|sept?(?:ember)?|o[ck]t(?:ober)?|nov(?:ember)?|de[cz](?:ember)?)\b\.?"
NOT = re.compile(rf"(?i)https?://\S+|www\.\S+|\S+@\S+|\b\d{{4}}-\d\d-\d\d(?:T\S+)?|(?<![\d.,])\d{{1,2}}([./-])\d{{1,2}}\1(?:\d{{4}}|\d\d)(?![\d.,]\d|\d)|\b\d{{1,2}}:\d\d(?::\d\d)?(?: ?[ap]\.?m\b)?|\b\d{{1,2}} ?[ap]m\b|"
                 rf"\b\d{{1,2}}(?:st|nd|rd|th|\.)? {MONTHS}(?: (?:19|20)\d\d\b)?|\b{MONTHS} \d{{1,2}}(?:st|nd|rd|th)?\b(?![.,]\d)(?:,? (?:19|20)\d\d\b)?|\b{MONTHS} (?:19|20)\d\d\b|\+\d[\d ()/-]{{7,}}+(?![.,]\d| ?{CUR})")
BEFORE = re.compile(rf"(?P<far>(?:^|(?<=[\s(]))[-\u2212\u2013](?P<room> ?))?(?P<cur>{CUR})? ?(?P<near>[-\u2212])?$")
STAR = r"(?:★|⭐|stars?\b|stern(?:e|en)?\b|étoiles?\b|estrellas?\b|stelle\b)"
OUTOF = re.compile(rf"(?i)\s?(?P<by>/|out of|of|von|sur|de|su) ?(?P<most>100|10|5)(?![\d.,]?\d)(?P<star>\s?{STAR})?")
RATED = re.compile(r"(?i)(?:★|⭐|☆|\b(?:rated|ratings?|score|bewertung)\b)[\s:]*$")
BIG = re.compile(r"(?:(?P<k>[kK])|(?P<m>[mM])|(?P<b>[bB]n?)|(?P<t>T))\b(?! ?[²2³3])| ?(?:(?P<k3>[kK])|(?P<m3>M))(?= ?(?:[€$£]|EUR\b))| ?(?i:(?P<k2>thousand|tsd\.?)|(?P<m2>millions?|millionen|millones|mio\.?|mln\.?)|(?P<b2>billions?|milliarden?|milliards?|mrd\.?)|(?P<t2>trillions?)|(?P<l2>lakhs?|lacs?)|(?P<c2>crores?))(?![^\W\d_])")
SCALE = dict(k=10 ** 3, m=10 ** 6, b=10 ** 9, t=10 ** 12, l=10 ** 5, c=10 ** 7)
PER = re.compile(r"(?i)\s?(?:/|per\b|pro\b|je\b) ?(?:(?P<unit>\d* ?(?:kg|kilo|g|100g|l|lit(?:er|re)|ml|oz|ounce|lb|pound|m[²2]|sqm|sq ?ft|unit|count|piece|stück|stk|wash|sheet|kwh))|(?P<time>month|mo|monat|year|yr|jahr|week|woche|night|nacht|day|tag|hour|hr|h|stunde))\b")
SPAN = re.compile(rf"\s*(?:{CUR})?\s*(?:-|\u2013|\u2014|to|bis|à)\s*(?:{CUR})?\s*")
TIMES = dict(mo="month", monat="month", yr="year", jahr="year", woche="week", nacht="night", tag="day", hr="hour", h="hour", stunde="hour")

TIMED = re.compile(r"(?i)(?:(?<![.,\d])\d+ ?(?:x|\u00d7|@|for|für)|\b(?:qty|quantity|menge|anzahl)\W*\d+)[\s:.,]*$")
MANY = re.compile(r"(?i)\s?(?:x|\u00d7) ?\d+\b")

# What stands right in front of a price and says that it is none to be counted
OLD = re.compile(r"(?i)\b(?:was|list(?: price)?|rrp|msrp|uvp|statt|instead of|old price|reg(?:ular)?(?: price)?|before|previous(?:ly)?|original(?:ly)?(?: price)?|typical(?: price)?|avant|antes|bisher|zuvor)[\s:.]*$")
SAVED = re.compile(r"(?i)\b(?:saves?|you saved?|savings?|discount|rabatt|ersparnis|gutschein|coupon|voucher)[\s:.\u2212\u2013-]*(?:of |up to )?$")
BACK = re.compile(r"(?i)\b(?:refund(?:ed)?|returned|cash ?back|erstattung|rückerstattung|gutschrift|remboursement|reembolso|rimborso|less)[\s:.\u2212\u2013-]*$")
OFF = re.compile(r"(?i)\s?(?:off|discount|rabatt|saved|cheaper)\b")
LIMIT = re.compile(r"(?i)\b(?:over|above|under|below|more than|less than|up to|at least|minimum|min\.|mindestens|unter|über|bis zu|bis)[\s:]*$")
LEAST = re.compile(r"(?i)\s?(?:& (?:above|up|under)|and (?:above|up|under|over)|or (?:more|less))\b")
SINCE = re.compile(r"(?i)\b(?:from|starting at|ab|à partir de|desde)[\s:]*$")
TOTAL = re.compile(rf"(?i)(?:\b(?:(?:sub|grand|order|cart|sous)?[- ]?totale?s?|(?:gesamt|zwischen|end)(?:summe|betrag|preis)|gesamt|summe|suma|soma|somme|rechnungsbetrag|(?:amount|balance) due|(?:amount|you) paid|(?:you|to) pay|items? ?\(\d+(?=\))|zu zahlen)\b)"
                   rf"(?:\b(?:price|amount|costs?|sum|items?|articles?|artikel|products?|for|of|the|due|to|pay|incl|excl|including|excluding|vat|tax(?:es)?|mwst|order|today|is|so|far|before|paid|ttc|ht|tva|iva|incluido|inclus[ao]?|compris[ea]?)\b|{CUR}|[\W\d_])*$")
TOTALLED = re.compile(r"(?i)\s?(?:in )?(?:total|altogether|insgesamt)\W*$")
BALANCE = re.compile(r"(?i)\b(?:balance|kontostand|saldo)\W*$")
SENDING = re.compile(r"(?i)^\W*(?:[^\W\d]+ ){0,2}(?:shipping|delivery|postage|versand\w*|lieferung|livraison|envío|spedizione)(?: (?:costs?|fees?|charges?|and handling|kosten))*\W*$")
SENT = re.compile(r"(?i)\s?(?:for )?(?:shipping|delivery|postage|versand)\b")
TAX = re.compile(r"(?i)^\W*(?:(?:sales|estimated|plus|zzgl\.?|\d+ ?%) )*(?:vat|tax(?:es)?|mwst|ust|iva|tva)(?: (?:rate|amount|to be collected)| ?\(?\d+(?:[.,]\d+)? ?%\)?)*\W*$")
SIDE = re.compile(r"\s?(DR|CR|Dr|Cr)\b\.?")
HELD = re.compile(r"(?i)^\W*(?:of which|incl(?:uded|udes|uding)?|inkl|davon|enthalten\w*|dont)\b.*\b(?:vat|tax(?:es)?|mwst|ust|iva|tva)\b")


@dataclass
class Figure:
    value: Decimal
    kind: tuple                 # ("money", "EUR"), ("rating", 5), ("percent", ""), ("unit", "kg"), ("plain", "")
    said: str                   # as it stands there
    other: Decimal = None       # the second way to read it
    why: str = ""               # why it is left out: total, old, saving, refund, limit, range, unit, held, balance, bracket, twice, button, box
    also: set = field(default_factory=set)      # what is worth telling though it counts: rough, from, sending, tax, times, DR, CR
    every: str = ""             # month, night ...
    lone: bool = False          # nothing else stands in its text
    sure: str = ""              # which sign before the decimals it proves: "." or ","
    at: tuple = None
    line: int = 0
    label: str = ""


def value(raw):
    """(the number, the second way to read it or None, the decimal sign it proves). Nothing when these digits are no number, as in 1.2.3."""
    raw = re.sub(rf"['\u2019{GAP}]", "", raw) if re.fullmatch(rf"\d{{1,3}}(?:['\u2019{GAP}]\d{{3}})+(?:[.,]\d+)?|[\d., ]+", raw) else ""
    if " " in raw:                              # "1 234,50": a thousand, or a 1 in front of 234,50
        whole, tail = value(raw.replace(" ", "")), value(raw.rsplit(" ", 1)[1])
        return whole and tail and len(raw.split(" ")[0]) < 4 and (whole[0], tail[0], whole[2])
    if not raw or sum(x.isdigit() for x in raw) > 18:
        return None
    if raw.isdigit():
        return Decimal(raw), None, ""
    signs = sorted(set(raw) - set("0123456789"), key=raw.rindex)
    last = signs[-1]
    head, tail = raw.rsplit(last, 1)
    if len(signs) == 2:                         # 1.234,50 and 1,234.50. The first sign parts thousands, or hundreds as in 1,23,456.00
        if head.count(last) or not re.fullmatch(rf"\d{{1,3}}(?:\{signs[0]}\d{{3}})+|\d{{1,2}}(?:,\d\d)+,\d{{3}}", head):
            return None
        return Decimal(re.sub(r"\D", "", head) + "." + tail), None, last
    if raw.count(last) > 1:                     # 1.234.567
        return (Decimal(raw.replace(last, "")), None, ",." [last == ","]) if re.fullmatch(rf"\d{{1,3}}(?:\{last}\d{{3}})+|\d{{1,2}}(?:,\d\d)+,\d{{3}}", raw) else None
    if len(tail) == 3 and re.fullmatch(r"[1-9]\d{0,2}", head):          # 1.234 and 1,234 can be both
        return Decimal(head + tail), Decimal(f"{head}.{tail}"), ""
    return Decimal(f"{head}.{tail}"), None, last


def currency(text):
    return next((code for code, (_, _, look) in MONEY.items() if re.search(rf"(?<![^\W\d_])(?:{look})", text or "")), None)


def post(text, b):
    """The currency behind a number, if it is not the one in front of the next number: (code, where it ends)."""
    m = re.compile(rf"[ {GAP}]?({CUR})").match(text, b)
    if not m:
        return None, b
    after = re.compile(rf"([ {GAP}]?)\d[\d.,]*(?:[ {GAP}]?({CUR}))?").match(text, m.end())
    if after and not (m.start(1) == b and after[1]) and not (after[2] and currency(after[2]) == currency(m[1])):
        return None, b
    return currency(m[1]), m.end()


def figures(text):
    """All numbers in this text, from left to right."""
    text = NOT.sub(lambda m: "_" * len(m[0]), " ".join(re.split(r"[ \t\r\n]+", str(text).translate({0xFF08: "(", 0xFF09: ")"}))).strip())
    text = re.sub(rf"({CUR}) ?\((\d[\d.,]*)\)", r"(\1\2)", text)          # "USD (45.10)" is "(USD 45.10)"
    text = re.sub(r"(\d ?[kKM])(?=[€$£])", r"\1 ", text)
    out, used, was, paid = [], 0, 0, 0                   # used: how far the last number and its unit went; was: the same for the last one that counts; paid: for the last price
    todo = [m.span() for m in NUM.finditer(text)]
    while todo:
        a, b = todo.pop(0)
        front = text[used:a]
        pre = BEFORE.search(front)
        code = currency(pre["cur"])
        far = pre["far"] and (pre.start("far") or not used) and (not pre["room"] or pre["far"][0] == "\u2212" or not text[:used + pre.start("far")].strip())        # "mug - €5" has a dash in it and no minus
        minus = bool(far or pre["near"] and (code or used + pre.start("near") == 0 or text[used + pre.start("near") - 1:][:1] in " ("))
        lead = front[:pre.start("far") if far else pre.start("cur") if code else pre.start("near") if minus else len(front)]
        end = b + bool(m := re.compile(r"[.,][-\u2013\u2014]{1,2}(?!\d)").match(text, b)) * (len(m[0]) if m else 0)          # 12,- and 12.-
        behind = re.compile(rf"[-\u2212](?= ?(?:{CUR})? ?$)").match(text, b) if re.search(r"[.,]\d\d$", text[a:b]) else None          # 12,50- in a bank's list
        end = behind.end() if behind else end
        big = BIG.match(text, end)
        after, to = post(text, big.end() if big else end)
        big = big if big and (code or after) else None
        if not big:
            after, to = post(text, end)
        code = after if after and (not code or code == "USD" and after != "EUR") else code              # "$20 CAD"
        if " " in text[a:b] and not code and text != text[a:b]:         # "2 500 g" with words around it is two numbers
            cut = text.rindex(" ", a, b) + 1
            a, lead = cut, text[used:cut]
            minus = False
        if not code and (re.search(r"[\w#/:]$|[^\W\d_][-.]$", text[:a][-2:]) and not minus or re.match(r"[^\W\d_]|[/:]\d|-[^\W\d_]", text[b:]) and not re.match(rf"(?:{'|'.join(UNITS)}|x)\b|/(?:5|10|100)\b", text[b:]) or re.match(r"0\d", text[a:b])):
            used = b                            # part of a word, a code or a date
            continue
        got = value(text[a:b])
        if not got:
            used = b
            continue
        x = Figure(got[0], ("plain", ""), text[a:b], got[1], sure=got[2])
        rate = OUTOF.match(text, b)
        if code:
            x.kind, x.said = ("money", code), text[used + pre.start("cur") if pre["cur"] else a:to].strip()
            if big:
                name = next(k for k, v in big.groupdict().items() if v)[0]
                x.value, x.other = (x.other if x.other else x.value) * SCALE[name], None
                x.also.add("rough")
            if re.fullmatch(r"[-\u2212] ?", text[to:]) and re.search(r"[.,]\d\d$", text[a:b]):
                behind, to = True, to + 1
            if per := PER.match(text, to):
                x.why, x.every, to = "unit" * bool(per["unit"]), TIMES.get((per["time"] or "").casefold(), (per["time"] or "").casefold()), per.end()
        elif rate and (rate["by"].casefold() == "out of" or rate["star"] or "." in x.said or "," in x.said or RATED.search(lead)) and (x.other or x.value) <= int(rate["most"]):
            x.kind, to = ("rating", int(rate["most"])), rate.end()
            todo = [t for t in todo if t[0] >= to]
        elif m := re.compile(rf"(?i)[ {GAP}-]?{STAR}").match(text, b):
            x.kind, to = ("rating", 0), m.end()
        elif RATED.search(lead):
            x.kind = "rating", 0
        elif m := re.compile(rf"(?i)[ {GAP}]?(?:%|percent\b|prozent\b)").match(text, b):
            x.kind, to = ("percent", ""), m.end()
        elif m := re.compile(rf"[ {GAP}]?({'|'.join(sorted(UNITS, key=len, reverse=True))})(?![\w²³/])").match(text, b):
            x.kind, to = ("unit", ONE.get(m[1], m[1])), m.end()
        minus = minus or bool(behind)
        x.value = -x.value if minus else x.value
        x.other = -x.other if minus and x.other is not None else x.other
        x.lone = not re.search(r"\w", text[:used + len(lead)] + text[to:])
        x.other = None if x.lone and " " in text[a:b] else x.other          # nothing in front of it that the first digits could belong to
        x.said = text[a:to].strip() if x.kind[0] != "money" else x.said
        whole, rest = text[:used + len(lead)][-120:], text[to:to + 30]
        since = text[paid:used + len(lead)][-120:]          # "VAT 19%: €4.79": the 19 parts nothing
        x.why = x.why or why(x, whole, lead, since, rest)
        if x.why == "" and x.kind[0] == "money":
            x.also |= {"from"} if SINCE.search(lead) or rest[:1] == "+" else set()
            x.also |= {"sending"} if SENDING.search(since) or SENT.match(rest) else {"tax"} if TAX.search(since) else set()
            x.also |= {side[1].upper()} if (side := SIDE.match(rest)) else set()
            x.also |= {"times"} if TIMED.search(whole) or MANY.match(rest) else set()
        if x.lone and re.fullmatch(r"\W*\(.*\)\W*", text) and not minus and not x.why:
            x.why = "bracket"
        elif x.kind[0] == "money" and not minus and not x.why and re.search(r"\($", text[:used + len(lead)].rstrip()) and re.match(r" ?\)", text[to:]) and not paid:
            x.why = "bracket"                   # "Refund (€30)"
        if out and SPAN.fullmatch(text[was:a]) and re.search(r"[-\u2013\u2014]|[^\W\d_]", text[was:a]) and (out[-1].kind == x.kind or out[-1].kind[0] == "plain" and x.kind[0] != "plain" and not pre["cur"]):
            x.why = out[-1].why = "range"
        elif out and out[-1].kind == x.kind and out[-1].value == x.value and x.kind[0] == "money" and not text[used:a].strip(" ").replace(pre["cur"] or " ", "").strip():
            x.why = x.why or "twice"            # once for the eye and once for a screen reader
        out.append(x)
        used = was = max(to, b)
        paid = used if x.kind[0] == "money" else paid
    return out


def why(x, whole, lead, since, rest):
    """Why this number is not one of those to be added, from the words around it."""
    if TOTAL.search(whole) or TOTALLED.match(rest):
        return "total"
    if x.kind[0] == "money":
        for name, rule in (("balance", BALANCE), ("old", OLD), ("limit", LIMIT), ("held", HELD)):
            if rule.search(since if name == "held" else lead):
                return name
        if x.value > 0 and (SAVED.search(lead) or OFF.match(rest)):
            return "saving"
        if x.value > 0 and BACK.search(lead):
            return "refund"
        if LEAST.match(rest):
            return "limit"
    return ""


def settle(all_):
    """1.234 is 1234 where another number shows that a comma stands before the decimals here, and the other way round. Without such a number it stays open."""
    signs = {x.sure for x in all_ if x.sure}
    for x in all_:
        sign = next((s for s in re.sub(r"[^., ]", "", re.sub(CUR, "", x.said)) if s in ".,"), "")
        if x.other is None:
            continue
        if x.kind[0] == "money" and x.kind[1] in ENGLISH and "," in x.said:
            x.other = None                      # $1,200 is no dollar and twenty cents
        elif x.why == "unit":                   # petrol for 1.659 a litre
            x.value, x.other = x.other, x.value
        if x.other is None or " " in NUM.search(x.said)[0] or not sign or len(signs) != 1:
            continue
        if sign in signs and x.kind[0] != "money":              # a price with three decimals is rare, so that one stays open
            x.value, x.other = x.other, None
        elif sign not in signs:
            x.other = None
    return all_
