"""The mistakes in a letter that a program can prove: no model, no window. redpen.py reads the letter and shows them.

A weekday against its date, a total against its lines, the name in the greeting against the people it goes to, "attached" against what is attached,
and what was left to fill in. A false alarm costs more trust than a miss, so every check keeps quiet as soon as there is one sensible way to read the text
in which it is right. English, German, French, Spanish, Portuguese and Italian.
"""
import calendar
import datetime
from decimal import Decimal, localcontext
import itertools
import re
import unicodedata

import tongue

# ---- words in six languages ------------------------------------------------
DAYS = dict(en="Monday Tuesday Wednesday Thursday Friday Saturday Sunday", de="Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag", fr="lundi mardi mercredi jeudi vendredi samedi dimanche",
            es="lunes martes miércoles jueves viernes sábado domingo", pt="segunda-feira terça-feira quarta-feira quinta-feira sexta-feira sábado domingo", it="lunedì martedì mercoledì giovedì venerdì sabato domenica")
MONTHS = dict(en="January February March April May June July August September October November December", de="Januar Februar März April Mai Juni Juli August September Oktober November Dezember",
              fr="janvier février mars avril mai juin juillet août septembre octobre novembre décembre", es="enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre",
              pt="janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro", it="gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre")
SMALL = dict(en="the and you is we for to it", de="und der die das ich wir nicht ist", fr="le les et nous vous est pour je", es="el los y que para es con por", pt="os e que para com nao uma voce", it="il che per con non una sono di")


def level(text):
    """Small letters without accents, every letter still in its place."""
    text = re.sub("[\u2018\u2019\u02bc]", "'", re.sub("[\u00a0\u202f\u2009]", " ", text))
    return text.lower() if text.isascii() else "".join(" " if ch in "\u00a0\u202f" else x if len(x) == 1 else ch for ch in text for x in [unicodedata.normalize("NFD", ch)[0].lower()])


def either(words):
    return "|".join(sorted(map(re.escape, words), key=len, reverse=True))


DAY = {level(n): i for names in DAYS.values() for i, n in enumerate(names.split())} | {level(n).removesuffix("-feira"): i for i, n in enumerate(DAYS["pt"].split())} | dict(sonnabend=5)
WHOLE = either(DAY)
DAY |= dict(mon=0, tue=1, tues=1, wed=2, weds=2, thu=3, thur=3, thurs=3, fri=4, sat=5, sun=6)
MONTH = {level(n): i for names in MONTHS.values() for i, n in enumerate(names.split(), 1)}
MONTH |= dict(jan=1, feb=2, mar=3, apr=4, jun=6, jul=7, aug=8, sep=9, sept=9, oct=10, okt=10, nov=11, dec=12, dez=12, setiembre=9)
VERBS = "may", "mar", "march"                   # months only with a capital: "Friday 12 may be better"

W, M = rf"\b(?P<w>{either(DAY)})\b(?!')\.?", rf"(?P<m>{either(MONTH)})\b\.?"
GAP = r"(?: ?[,(] ?| )(?:(?:on|the|den|dem|der|le|el|dia|il|a|em) )?"
D = r"(?P<d>\d{1,2})(?:st|nd|rd|th|er|[oa\u00ba\u00b0]\b|\.)?(?![\d%]|[:.,/]\d)"
Y = r"(?:,? (?:de |del |do )?(?P<y>(?:19|20)\d\d)\b(?![.,]\d))?"
OF = r" ?(?:of |de |di |d')?"
WHEN = [re.compile(x) for x in (
    rf"{W}{GAP}{D}{OF}{M}{Y}", rf"{W}{GAP}{M} {D}{Y}", rf"(?<![\d.,:/-]){D}{OF}{M}{Y},? \((?:an? )?{W}\)", rf"\b{M} {D}{Y},? \((?:an? )?{W}\)",
    rf"{W}{GAP}(?P<y>20\d\d)-(?P<b>\d\d)-(?P<a>\d\d)\b",
    rf"{W}{GAP}(?P<a>\d{{1,2}})(?P<s>[./])(?P<b>\d{{1,2}})(?:(?P=s)(?P<y>20\d\d|\d\d)\b|(?P<e>\.)(?!\d)|\b)(?![\d%:]| ?(?:day|price|hour|off|an?|of|cup|uhr|h)\b)")]
# "Friday the 12th", without a month. Only in front of what follows a date: not "Friday the 3rd time" or "Friday, 5th Avenue".
BARE = re.compile(rf"{W}{GAP}(?P<d>\d{{1,2}})(?:st|nd|rd|th)\b(?= ?(?:[.,;:!?)\u2013-]|$|\n)| (?:at|from|to|until|till|and|or|if|is|for|with|we|i|in|works|would)\b)|"
                  rf"\b(?P<w2>{WHOLE}),? (?:den|dem|der) (?P<d2>\d{{1,2}})\.(?! ?\d)|"
                  rf"\b(?P<w3>{WHOLE}),? (?:dia |le )?(?P<d3>\d{{1,2}})(?= ?(?:[;!?)]|[.,](?!\d)|$|\n)| (?:a|as|a las|alle|dalle) \d)")
# A full year ends the date even in mid-sentence. Keep the punctuation check for a bare month and day.
NEVER = [re.compile(rf"(?<![\d.,:/-]){D}{OF}{M}{Y}"), re.compile(rf"(?:\b(?:on|by|until|from|before|after) |{W}{GAP})(?P<at>){M} {D}{Y}(?(y)|(?= ?(?:[.,;:!?)]|$|\n)| at\b))")]
NEXT = {0: "today heute aujourd'hui hoy hoje oggi", 1: "tomorrow morgen demain manana amanha domani"}
RELATIVE = either(x for v in NEXT.values() for x in v.split())
SOON = re.compile(rf"\b(?P<r>{RELATIVE})(?: ?\((?P<w1>{WHOLE})\)|, (?P<w2>{WHOLE})(?=,)| (?P<w3>{WHOLE})\b(?!'|-)(?= (?:at|um) |[.,!?)]|$|\n))|\b(?P<w4>{WHOLE}) \((?P<r2>{RELATIVE})\)")
AHEAD = re.compile(r"\b(?:will|won't|let's|shall|next|upcoming|due|deadline|until|join|confirm|book|see you|looking forward|are you|plan\w*|werden|wird|treffen|bis|sehen uns|prochain|rendez-vous|proximo|nos vemos|quedamos|vemo-nos|prossimo|ci vediamo)\b|'ll\b")
BEHIND = re.compile(r"\b(?:was|were|had|did|last|ago|since|met|sent|held|took|received|paid|bought|ordered|dated|war|waren|hatte|hatten|letzte\w*|vom|dernier|passe|etait|pasado|fue|passado|foi|scorso|era)\b")

HELLO = re.compile(r"\s*[\"'*_]*(?:hi|hello|hey|dear|good (?:morning|afternoon|evening|day)|hallo|liebe[rs]?|sehr geehrte[rs]?|guten (?:tag|morgen|abend)|moin|bonjour|bonsoir|salut|chere?s?|hola|buen(?:os|as) (?:dias|tardes|noches)|estimad[oa]s?|querid[oa]s?|ola|oi|bom dia|boa tarde|boa noite|car[oa]|prezad[oa]|ciao|gentile|buongiorno|buonasera|egregio),? (?=[a-z])")
BIG = r"[^\W\d_a-z\u00df-\u00f6\u00f8-\u00ff][\w'\u2019.-]*"
CALLED = re.compile(rf"{BIG}(?:(?: | and | & | und | et | y | e ){BIG}){{0,5}}(?! ?(?:here|from|and|und)\b)|[a-z]+(?=,|\n|$)")
TITLE = set("mr mrs ms miss mister dr doctor prof professor sir herr herrn frau monsieur madame mme mlle senor senora sr sra dona don signor signora sig dott dottore dottoressa ing and und et y e".split())
# First names that belong together, and others that are certainly one. Only between names it knows is it sure that somebody else is greeted.
NICK = """thomas tom tommy|robert rob bob bobby robbie|william will bill billy liam willy|richard rick dick richie|james jim jimmy jamie|john johnny jack jon|jonathan jon johnny|michael mike mick micky mikey|david dave davey|joseph joe joey|daniel dan danny
matthew matt|anthony tony|christopher chris|christian chris|christina chris tina christine|christine chris tina christina|charles charlie chuck|edward ed eddie ted ned|theodore ted theo teddy|andrew andy drew|andreas andi andy|andrea andi andy andie|anton antonia toni tony|Sam harry hank hal|harold harry hal|stephen steve steven|stefan steve|steven steve stephen|nicholas nick nico
nicolas nick nico|benjamin ben benny|samuel sam sammy|samantha sam|samir sam|alexander alex sasha sandy al|alexandra alex sasha sandra|alejandro alex ale|alessandro alex ale|gregory greg|geoffrey geoff jeff|jeffrey jeff|kenneth ken kenny|ronald ron|donald don|patrick pat paddy|patricia pat patty tricia trish
peter pete|philip phil|phillip phil|philipp phil|timothy tim timmy|tim timo|zachary zach zack|joshua josh|jacob jake jakob|nathan nate|nathaniel nate|raymond ray|lawrence larry|leonard leo len|frederick fred freddy|friedrich fritz fred|johannes hannes jo johann hans|maximilian max|maxwell max|sebastian seb basti|tobias tobi
elizabeth liz beth lizzie eliza betty lisa|elisabeth lisa elli|katherine kate katie kathy kat|catherine kate cathy cat|katharina kathi kat|kathleen kathy|margaret maggie meg peggy|jennifer jen jenny|jessica jess jessie|rebecca becky becca|susan sue susie|deborah deb debbie|victoria vicky tori|abigail abby|pamela pam|barbara barb|judith judy
amanda mandy|kimberly kim|cynthia cindy|sandra sandy|francisco paco pancho|jose pepe|ignacio nacho|giuseppe peppe beppe|guadalupe lupe|dolores lola|gabriel gabe|gabriela gaby|vincent vince vinnie|vincenzo enzo|lorenzo enzo renzo|antonio toni tony|manuel manu manny|emmanuel manu|dominic dom|dominik dom|oliver ollie|olivia liv|isabella bella izzy|isabel izzy bella
natalie nat|natalia nat talia|veronica ronnie vero|roberto beto|eduardo edu|rafael rafa|fernando nando|martin marty|marcus marc mark|markus mark|arthur art|albert al bert|alan al|allison ali|alison ali|susanne susi|ursula uschi|angelina angie|angela angie|melissa mel|melanie mel|lucia lucy"""
NICKS = [set(x.split()) for x in re.split(r"[|\n]", NICK)]
NAMES = set().union(*NICKS) | set("""aaron adam adrian ahmed aisha alice amir amy ana andrea angelika anita anja anna anne annie anton ashley bernd bianca brandon brian bruno camille carl carla carlos carmen carol caroline chloe claire clara claudia colin craig daniela diana diego dieter dmitri dylan elena eli ella ellen emily emma eric erik ethan eva
fabian fatima felix fiona florian francesca frank franz gary george gerard gianni giulia grace guillaume hannah hans harry heather heidi heike helen helena Sam holly hugo ian igor ines ingrid irene ivan jan jana jane janet jason javier jean joanna joanne jordan jorge juan julia julian julie julien jurgen justin karen karim karin karl kelly
kevin klaus kyle lars laura lea lena leon leonie linda logan louis louise luca lucas lucia lucy luis luisa luke lydia maria marie marina mario marta martha martina mary mateo maya megan mehmet mia miguel mila mohamed monica monika nadia nancy nina noah nora omar oscar owen pablo paola paul paula paulo pedro petra pierre priya rachel
rahul ralf raj ravi rosa ruth ryan sabine sara sarah scott sean sergio silvia simon sofia sofie sonia sophia sophie stefanie stella sven sylvia tanja tara teresa theresa thierry thorsten toby tracy trevor uwe valentina valeria vanessa vera viktor walter wendy werner wolfgang yusuf yuki zoe""".split())
NOBODY = set("info sales support hello team office contact admin mail noreply reply hr billing service kontakt post help jobs press marketing accounts orders finance buchhaltung empresa ventas".split())
AROUND = re.compile(r"(?i)\b(?:to|cc|bcc|recipients?|from|remove|delete|add|press|contacts?|an|von|entfernen|para|de|quitar|remover|rimuovi|supprimer|empfänger|selected|expand|address)\b|[<>()\[\]\"']")

INTEGER = r"(?:\d{1,3}(?:[ \u00a0\u202f.,'\u2019]\d{3}){1,5}|\d{1,15})"
NUM = rf"{INTEGER}(?:[.,]\d{{1,2}})?(?!\d)"
CUR = r"(?:[$\u20ac\u00a3\u00a5\u20b9]|\b(?:usd|eur|gbp|chf|euros?|dollars?|pounds?|francs?|franken|bucks|reais)\b)"
ENDS = re.compile(rf"(?P<dash>(?<!\w)[-\u2212] ?)?(?P<c>{CUR})? ?(?<![\d:/.,])(?P<n>{NUM}) ?(?P<u>%|{CUR})?[ .;,]*$")
TOTAL = re.compile(r"[^\w\d]*(?:(?:grand|overall|all in all|in|the) )*(?P<sub>sub-?|zwischen|sous-)?(?:total|gesamt(?:summe|betrag|preis)?|summe|insgesamt|somme|suma|soma|totale|somma)\b(?! (?:number|von|of|de)\b)")
ALSO = re.compile(r"[\W_]*(?:(?:costs?|amount|price|sum|hours|value|to pay|payable|for|all|the|in|kosten|betrag|preis|stunden|a pagar|a payer|da pagare|generale?|general|geral|" + CUR + r")\b[\W_]*)*")          # "total last month" and "total budget" are another thing than the lines above
ROUGH = re.compile(r"\b(?:tax\w*|vat|mwst|ust|iva|tva|incl\w*|excl\w*|inkl\w*|zzgl|net|netto|gross|brutto|plus|approx\w*|about|around|roughly|circa|ca|rund|etwa|environ|unos|cerca|avg|average|before|after|left|remaining|due|rounded|so far|bisher)\b|[~\u2248]")
LESS = re.compile(r"\b(?:discount|less|minus|credit|deposit|refund|voucher|coupon|paid|rabatt|abzug|gutschein|anzahlung|gutschrift|remise|descuento|desconto|sconto)\b")
TIMES = r"[x\u00d7*]|(?<= )(?:times|mal)(?= )"
AT = r"@|(?<= )(?:at|a|je|zu)(?= )"
PLUS, MINUS = r"\+|(?<= )plus(?= )", r"(?<= )[-\u2212\u2013](?= )"
OP = re.compile(rf"(?P<by>{TIMES})|(?P<at>{AT})|(?P<plus>{PLUS})|(?P<minus>{MINUS})")
UNIT = rf"(?: ?(?:{CUR}|(?!(?:times|mal|plus|at|a|je|zu|x)\b)[a-z]{{1,12}}\b))?"
# A product can have more fractional places than either factor. Only
# arithmetic gets this wider grammar, never dates or invoice numbers.
FACTOR = rf"{INTEGER}(?:[.,]\d{{1,12}})?(?!\d)"
SUM = re.compile(rf"(?<![\w.,/:-])(?P<x>{CUR}? ?{FACTOR}{UNIT}(?: ?(?:{TIMES}|{AT}|{PLUS}|{MINUS}) ?(?:{CUR} ?)?{FACTOR}{UNIT}){{1,8}}) ?(?P<e>=|\b(?:is|are|makes|equals|ist|sind|macht|font|son|sao|fanno)\b) ?(?P<r>{CUR}? ?{FACTOR})(?![.,]\d)(?P<u> ?(?:{CUR}|%|[a-z]{{1,12}}\b))?(?! ?[x\u00d7*+/=]| ?[-\u2212] ?\d)")
SHARE = re.compile(rf"(?<![\w.,])(?P<p>\d+(?:[.,]\d+)?) ?(?:%|percent|prozent) (?:of|von|de|di) (?:{CUR})? ?(?P<n>{FACTOR}) ?(?:{CUR} )?(?:=|is|are|ist|sind|son|sao|est|e) (?P<r>{CUR}? ?{FACTOR})(?![.,]\d)(?! ?%)")
ONES = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
BIGS = dict(thousand=10 ** 3, million=10 ** 6, billion=10 ** 9, trillion=10 ** 12)
COUNTED = rf"(?:{either([*ONES, *TENS, *BIGS, 'hundred'])})"
SPELLED = re.compile(rf"\b(?<!point )(?P<w>(?:a )?{COUNTED}(?:[ -](?:and |a )?{COUNTED}){{0,20}}) \((?P<n>\d[\d,]*)\)")

NUMBERED = set("page part step phase table chapter question exercise day week room section volume level round item number team group unit lesson task version game act scene".split())

TWICE = re.compile(r"\b(the|an?|and|of|for|with|my|your|our|from|und|mit|von|fur|eine|ist|et|les|une?|avec|el|los|con|para|una|il|di|per|com|uma) (\1)\b")
BLANK = re.compile(r"(?i)(?<![\w\])`])\[ ?(?:(?:your|insert|enter) [^\]\n]{1,40}|(?:(?:recipient|first|last|full|company|client|customer|contact|product|project|sender|hiring manager)(?:'s)? )?(?:name|date|address|amount|company)|recipient|client|customer|"
                   r"(?:(?:dein|ihr)e? |vor|nach|firmen)?name|datum|firma|x{2,}|tbd|nombre|nome|nom|data|fecha) ?\]|\{\{[\w .-]{1,40}\}\}|lorem ipsum")
TYPED = re.compile(r"(?i)[\w.+-]+@(?:(?:g(?:mial|mai|mal|amil|nail|mil)|h(?:otmial|otmal|otmai|otnail)|outl(?:ok|oook|uk)|y(?:aho|hoo|ahooo)|icl(?:uod|oud))(?:\.(?:com|de|net))?|(?:gmail|yahoo|hotmail|outlook|icloud)\.(?:con|co|cmo|comm|ocm|cim|vom))$")

DOCUMENT = re.compile(r"\b(?:files?|documents?|docs?|reports?|invoices?|contracts?|cv|resume|pdfs?|photos?|pictures?|images?|screenshots?|forms?|slides|deck|presentation|spreadsheet|sheet|lists?|copy|copies|agenda|notes|drafts?|receipts?|quote|offer|letter|plans?|statement|summary|details|logos?|designs?|proposal|tickets?|schedule|minutes|recording|video|transcript|scans?|attachments?)\b")
ATTACHED = re.compile(r"\battached\b(?!-)(?! to (?!(?:this|the) (?:e-?mail|mail|message)\b))|\b(?:see|find|in|check|open|review|with) (?:the |my |this )?attachments?\b|\battachments? (?:is|are|has|have|contains?|shows?|below)\b|\benclosed (?:is|are|please|you|the)\b|"
                      r"\b(?:im|als) anhang\b|\banbei\b|\bangehangt\b|\bbeigefugt|\bin der anlage\b|\bci-jointe?s?\b|\ben (?:piece jointe|pj)\b|\bj'ai joint\b|\badjunto (?:te|le|el|la|los|las|encontraras|encontrara)\b|\b(?:te|le|os) adjunto\b|\b(?:archivo|documento|factura|informe) adjunt[oa]\b|\ben (?:el )?(?:archivo )?adjunto\b|"
                      r"\bem anexo\b|\bseguem? (?:em )?anex[oa]s?\b|\banexei\b|\bin allegato\b|\ballego\b|\bho allegato\b")
SENT = re.compile(r"(?:find|see|check|review|have a look at|take a look at)\b(?: \w+){0,4} $|\b(?:i|we)(?:'ve| have)(?: also| just)? $|^\W*$")
NONE = re.compile(r"\b(?:not|no|never|nothing|without|\w+n't|cannot|forgot|if|strings|emotionally|kein\w*|nicht|ohne|pas|sans|sin|nao|sem|senza|non)\b")
OTHERS = re.compile(r"(?:\b(?:you|he|she|they|tu|vous|du|sie|voce)(?:'ve| have| had| also| just| hast| haben| has| avez)* |\b(?:your|his|her|their|dein\w*|ihr\w*|euer\w*|votre|ton|tu|su|seu|sua|tuo|suo) (?:\w+ )?|\bthank(?:s| you)(?: so much| a lot)? for (?:the |this )?|\b(?:i|we)(?:'ve| have)? (?:got|received|read|saw|opened|signed) (?:the )?)$")
EARLIER = re.compile(r"\b(?:you sent|resend|(?:from|by) you|too (?:big|large)|yesterday|last|earlier|previous|gestern|hier|ayer|ontem|ieri)\b|https?:|www\.")
# "I attached last month's sales report": the report is that old, not the mail it went with.
PERIOD = re.compile(rf"^ (?:(?:is|are) )?(?:last (?:week|month|quarter|year)'s (?:\w+ ){{0,2}}{DOCUMENT.pattern}|(?:\w+ ){{0,3}}{DOCUMENT.pattern} for last (?:week|month|quarter|year)\b)")
QUOTE = re.compile(r"(?m)^(?:on .{5,200}\bwrote ?:|am .{5,150}\bschrieb\b.{0,120}:|le .{5,150}\ba ecrit ?:|el .{5,150}\bescribio ?:|em .{5,150}\bescreveu ?:|il .{5,150}\bha scritto ?:|-{2,} ?(?:original message|forwarded message|ursprungliche nachricht|weitergeleitete nachricht|message d'origine|mensaje original|mensagem original|messaggio originale).*|_{10,}|(?:from|von|de|da): .+\n(?:sent|date|to|gesendet|datum|an|envoye|enviado|para|data|inviato|a): .+) *$")


class Slip:
    """One mistake. quote: the wrong words as they stand there; at: where in the text of its box; say: the sentence; note: what stands beside the ring; rank: 0 is the worst."""

    def __init__(self, kind, quote, at, say, note, rank, box="body"):
        self.kind, self.quote, self.at, self.say, self.note, self.rank, self.box = kind, quote, at, say, note, rank, box
        self.key = kind, box, " ".join(quote.split()).casefold()

    end = property(lambda self: self.at + max(1, len(self.quote)))


class Letter:
    """What he has written. to, cc: whom it goes to, as it stands there. subject: None if there is no such box. files: is anything attached. mail: is it one at all, and not a chat. text: his own part. thread: with the mail he answers."""

    def __init__(self, text="", to=(), cc=(), subject=None, files=False, mail=None):
        self.thread = re.sub(r"\r\n?", "\n", text).replace("\u200b", " ").replace("\ufeff", " ").replace("\u2028", "\n")
        cut = QUOTE.search(level(self.thread))
        self.text = re.sub(r"(?m)^ ?>.*$", lambda m: " " * len(m[0]), self.thread[:cut.start() if cut else None])
        self.low = level(self.text)
        self.to, self.cc, self.subject, self.files, self.mail = list(to), list(cc), subject, files, subject is not None if mail is None else mail

    def line(self, a, b):
        """The words around a place, in its own line."""
        end = self.low.find("\n", b)
        return self.low[max(self.low.rfind("\n", 0, a) + 1, a - 160):min(end if end >= 0 else len(self.low), b + 160)]

    def cut(self, a, b):
        """These words without the dot or comma behind them, and with both brackets."""
        said = self.text[a:b].rstrip(" .,")
        return said + ")" if "(" in said and ")" not in said and self.text[a + len(said):a + len(said) + 1] == ")" else said


def say(line, *with_):
    """One of the sentences below, in his language."""
    return tongue.say(line.format(*with_))


def value(text, number=float):
    """1,200.50 and 1.200,50 and 1 200 are what they look like."""
    text = re.sub(r"[^\d.,]", "", text).strip(".,")
    m = fraction(text)
    return number((re.sub(r"\D", "", m[1] if m else text) or "0") + "." + (m[2] if m else "0"))


def fraction(bare):
    return re.fullmatch(r"(.*?)[.,](\d{1,2}|\d{4,12})", bare) or re.fullmatch(r"(0|\d{4,})[.,](\d{3})", bare)


def readings(text, number=float):
    """What a number can be, the likeliest first, each with how many digits it has behind the dot: 1.250 is more than a thousand, or one and a quarter as in "40 l x 1.799"."""
    bare = re.sub(r"[^\d.,]", "", text).strip(".,")
    part = fraction(bare)
    return [(value(bare, number), len(part[2]) if part else 0)] + ([(number(bare.replace(",", ".")), 3)] if re.fullmatch(r"[1-9]\d{0,2}[.,]\d{3}", bare) else [])


def nearest(reals, said):
    """The one he most likely means, when his numbers can be read in several ways: the first that is about what he wrote. If none is, a thousand is a thousand: "5 x 1,200 = 600" lacks a zero, and does not make 6."""
    choices = readings(said, Decimal if isinstance(reals[0], Decimal) else float)
    return next((real for real in reals if any(abs(real - x) * 10 < x for x, _ in choices)), reals[0])


def written(x, like):
    """A number the way he wrote the one it replaces: "$1,200" and "1.200,50 \u20ac"."""
    m = re.search(FACTOR, like)
    if tail := re.search(r"([.,])(\d{4,12})$", m[0]):
        gap = re.search(r"\d([ \u00a0\u202f.,'\u2019])\d{3}", m[0][:tail.start()])
        digits = f"{x:,.{len(tail[2])}f}".replace(",", "\0").replace(".", tail[1]).replace("\0", gap[1] if gap else "")
        return (like[:m.start()] + digits + like[m.end():]).strip()
    if (small := readings(m[0])[-1])[1] == 3 and abs(x) < 30 * small[0]:           # three digits behind the dot, and no thousands
        return (like[:m.start()] + "-" * (x < 0) + f"{abs(x):.3f}".replace(".", re.search("[.,]", m[0])[0]) + like[m.end():]).strip()
    comma, gap = re.search(r",\d{1,2}$|\.\d{3}(?!\d)", m[0]), re.search(r"\d([ \u00a0\u202f.,'\u2019])\d{3}", m[0])
    text = f"{abs(x):,.2f}" if round(x, 2) % 1 or re.search(r"[.,]\d\d$", m[0]) else f"{abs(x):,.0f}"
    text = text.replace(",", "\0").replace(".", "," if comma else ".").replace("\0", gap[1] if gap else "")
    return (like[:m.start()] + "-" * (x < 0) + text + like[m.end():]).strip()


def close(real, said):
    """Is it the right number, as far as he wrote it out?"""
    if isinstance(real, float):
        real = Decimal(str(real))
    return any(abs(real - x) * 2 * 10 ** n <= 1 for x, n in readings(said, Decimal))


# ---- dates ------------------------------------------------------------------
def language(low):
    """Which of the languages it is written in, as far as the smallest words tell."""
    said = re.findall(r"[a-z]+", low)
    return max(SMALL, key=lambda c: sum(said.count(w) for w in SMALL[c].split()) + .5 * (c == tongue.code))


def near(d, m, today):
    """The last and the next time this day of the year comes, each in a list, because the 31st of April never does."""
    ok = [datetime.date(y, m, d) for y in range(today.year - 5, today.year + 6) if d <= calendar.monthrange(y, m)[1]]
    return [x for x in ok if x < today][-1:], [x for x in ok if x >= today][:1]


def dates(letter, today):
    text, low, code, seen = letter.text, letter.low, language(letter.low), []
    named = {MONTH[x] for x in re.findall(rf"\b({either(k for k in MONTH if k not in VERBS)})\b", level(f"{letter.subject or ''} {letter.thread}"))}
    capital = lambda m, name: name not in VERBS or text[m.start("m")].isupper()

    def judge(want, choices, a, b):
        """choices: every way to read the date, each as (the last time, the next time). Gives the real day only if none of them fits."""
        said, real = letter.line(a, b), []
        ahead, behind = AHEAD.search(said), BEHIND.search(said)
        for last, soon in choices:
            fresh = [x for x in last if (today - x).days <= 60]
            if any(x.weekday() == want for x in soon + fresh) or (behind or not ahead) and any(x.weekday() == want for x in last):
                return None
            real += (last if behind and not ahead else fresh if behind else []) or soon or last
        return real[0] if real else None

    def told(day, a, b, year=False, name=None):
        quote, right = letter.cut(a, b), DAYS[code].split()[day.weekday()]
        name = name or f"{day.day}{'.' * (code == 'de')} {MONTHS[code].split()[day.month - 1]}" + f" {day.year}" * year
        return Slip("day", quote, a, say("You wrote {}, but that day is a {}.", quote, right), f"{name}: {right}", 4)

    for rule in WHEN:
        for m in rule.finditer(low):
            g, (a, b) = m.groupdict(), m.span()
            if any(x < b and a < y for x, y in seen) or g.get("m") and not capital(m, g["m"]) or re.match(r" \d\d:\d\d:\d\d", low[b:]):         # a line of a program's log
                continue
            if g.get("m"):
                ways = [(int(g["d"]), MONTH[g["m"]])]
            else:
                x, z = int(g["a"]), int(g["b"])
                if not g["y"] and ((x, z) in ((24, 7), (9, 5)) or g.get("s") == "." and not g.get("e")):      # around the clock, nine to five; half past ten
                    continue
                ways = [(x, z), (z, x)] if g.get("s") == "/" else [(x, z)]
            seen.append((a, b))
            ways = [(d, mo) for d, mo in ways if 1 <= mo <= 12 and 1 <= d <= calendar.monthrange(2024, mo)[1]]
            year = g["y"] and int(g["y"]) + 2000 * (len(g["y"]) == 2)
            if year:
                found = [datetime.date(year, mo, d) for d, mo in ways if d <= calendar.monthrange(year, mo)[1]]
                real = found[0] if found and not any(x.weekday() == DAY[g["w"]] for x in found) else None
                if not found and g.get("a") and len(g["y"]) == 4 and (g.get("s") != "." or x > 12):        # 04.24.2026 can have the month first
                    at = min(m.start("y"), m.start("a")); quote = letter.cut(at, b)
                    yield Slip("day", quote, at, say("The day {} does not exist.", quote), "?", 4)
            elif re.match(r" \d{3,4}\b", low[b:]):              # in the year 1307
                continue
            else:                               # "in 2019 we met on Friday, 14 June"
                then = [datetime.date(int(y), mo, d) for y in re.findall(r"\b(?:19|20)\d\d\b", letter.line(a, b)) for d, mo in ways if d <= calendar.monthrange(int(y), mo)[1]]
                real = None if any(x.weekday() == DAY[g["w"]] for x in then) else judge(DAY[g["w"]], [near(d, mo, today) for d, mo in ways], a, b)
            if real:
                yield told(real, a, b, True)
    for m in BARE.finditer(low):
        a, b, want, d = *m.span(), DAY[m["w"] or m["w2"] or m["w3"]], int(m["d"] or m["d2"] or m["d3"])
        if any(x < b and a < y for x, y in seen) or not 1 <= d <= 31 or (want, d) == (4, 13):          # Friday the 13th is a thing of its own
            continue
        seen.append((a, b))
        days = [x for n in range(-62, 63) for x in [today + datetime.timedelta(n)] if x.day == d]
        real = judge(want, [([x for x in days if x < today][-1:], [x for x in days if x >= today][:1])] + [near(d, mo, today) for mo in named if d <= calendar.monthrange(2024, mo)[1]], a, b)
        if real:
            yield told(real, a, b)
    for rule in NEVER:
        for m in rule.finditer(low):
            d, a = int(m["d"]), m.start("at") if "at" in m.groupdict() else m.start()
            if calendar.monthrange(int(m["y"] or 2024), MONTH[m["m"]])[1] < d <= 31 and capital(m, m["m"]):
                quote = letter.cut(a, m.end())
                yield Slip("day", quote, a, say("The day {} does not exist.", quote), "?", 4)
    for m in SOON.finditer(low):
        rel, want, (a, b) = m["r"] or m["r2"], DAY[m["w1"] or m["w2"] or m["w3"] or m["w4"]], m.span()
        real = today + datetime.timedelta(next(n for n, v in NEXT.items() if rel in v.split()))
        if real.weekday() == want or re.search(r"\b(?:not|nor|or|if|either|can't|cannot|and|nicht|oder|ou|ni|o|e|y|et|und) $|, $", low[:a]) or (m["w2"] or m["w3"]) and re.match(
                rf",? ?(?:(?:or|and|oder|und|ou|et|o|y|e) |(?:{WHOLE})\b)", low[b:b + 20]):
            continue                            # "tomorrow, Friday or Monday" are three days
        yield told(real, a, b, name=text[m.start("r") if m["r"] else m.start("r2"):][:len(rel)].capitalize())


# ---- numbers -----------------------------------------------------------------
def lines(low):
    """Its lines with where they begin. The cells of a table come one by one: what it is, then how much. Those belong together."""
    out, at = [], 0
    for line in low.split("\n"):
        cell = ENDS.match(line.strip())
        if cell and out and not ENDS.search(out[-1][1]) and re.search(r"[a-z]", out[-1][1]) and len(out[-1][1]) < 60:
            out[-1] = out[-1][0], low[out[-1][0]:at + len(line)]
        elif line.strip():
            out.append((at, line))
        at += len(line) + 1
    return out


INVOICE_ID = re.compile(r" *invoice\b[ .:]*(?:#|№|n[º°]|(?:id|no|num(?:ber)?|ref(?:erence)?)\b)[ .:#]*(?:[a-z]+[-/]?)?\d+(?:[-/]\d+)*[ .;,]*")


def totals(letter):
    rows, tried = lines(letter.low), 0
    both = lambda n: {value(n), value(re.split(r"[ \u00a0\u202f]", n)[-1])}         # "Q1 100" and "3 160": a thousand, or a number behind another one
    for n, (a, line) in enumerate(rows):
        head, last = TOTAL.match(line), ENDS.search(line)
        if not (head and last) or last["dash"] or not ALSO.fullmatch(line[head.end():last.start()]):
            continue
        tried += 1
        if tried > 50:                          # a whole report, and not a letter
            return
        want, wants, kinds = value(last["n"]), both(last["n"]), {last["c"] or last["u"]}
        (whole, digits), dotted = readings(last["n"])[-1], 0.0                # the same list, if 1.125 is no thousand in it
        cents = re.search(r"([.,])\d{1,2}$", last["n"])
        reach, sum_, items, unsure, fits = {0.0}, 0.0, 0, len(wants) > 1, False           # reach: every sum the lines can make, read one way or another
        for _, row in rows[max(0, n - 40):n][::-1]:
            x, old = ENDS.search(row), TOTAL.match(row)
            if not x or len(row) > 90 or not re.search(r"[a-z]", row[:x.start()]):
                more = [value(q) for q in re.findall(NUM, row)]                    # a heading, most likely. A number in it may still be an item
                unsure = unsure or bool(more) and len(row.split()) < 7        # a whole sentence is no item
                fits = fits or any(abs(want - sum_ - q) < .051 for q in more) or bool(more and re.search(CUR, row))
                break
            if old and (old["sub"] or not row[old.end():x.start()].strip(" :.-=\n\t")):
                fits = fits or any(abs(w - v - s) < .051 for s in reach for w in wants for v in both(x["n"]))
                if not old["sub"]:
                    break                       # the total of another list
                continue
            if INVOICE_ID.fullmatch(row):
                break                           # a numbered heading, even "Invoice #INV-3214"
            if x["n"].isdigit() and not (x["c"] or x["u"]) and (heading := re.fullmatch(r" *(?:invoice|order|receipt|ref(?:erence)?)\b[ .:]*(#|no\.?|number)?[ :#]*", row[:x.start()])):
                if heading[1]:
                    break                       # "Invoice #123" is no price
                unsure = True                   # "Invoice 123" could be either
            amount, others = value(x["n"]), [value(q) for q in re.findall(rf"(?<![\w.,]){NUM}", row[:x.start()])]
            less = LESS.search(row) or x["dash"]
            ways = both(x["n"]) | {v * q for v in both(x["n"]) for q in others if q <= 1000} | ({-amount} if less else set())
            # A total written as 167.00 establishes the decimal point.
            # In that list 1,500 is grouped, not one and a half.
            alternate = readings(x["n"])[-1][0]
            dotted += amount if cents and cents[1] not in x["n"] else alternate
            items, sum_, unsure = items + 1, sum_ + amount, unsure or bool(others or less) or len(both(x["n"])) > 1
            kinds.add(x["c"] or x["u"])
            reach = {round(s + w, 2) for s in reach for w in ways}
            fits = fits or len(reach) > 3000    # a long list with quantities: too many ways to read it to be sure of anything
            if fits:
                break
            slack = items * .5 + .01 if "%" in kinds else 1 if sum_ % 1 and not want % 1 and not cents else .051
            fits = fits or items > 1 and any(abs(w - s) < slack for s in reach for w in wants) or items > 1 and abs(whole - dotted) <= .5 / 10 ** digits + items * .0005 + 1e-6
        if fits or items < 2 or len(kinds - {None}) > 1 or abs(2 * amount - sum_ - want) < .051:        # what came in, less all that went out
            continue
        said = letter.text[a + last.start():a + last.end()].strip(" .;,\n")
        # A missing zero on the grouped sum is stronger evidence than
        # a merely nearby alternative. Exact matches were accepted above.
        real = sum_ if want and abs(sum_ - 10 * want) < 1e-6 else nearest((sum_, dotted), last["n"])
        yield Slip("sum", said, letter.text.index(said, a + last.start()), say("The total {} does not fit the numbers above it.", said) if unsure else say("The total says {}, but it adds up to {}.", said, written(real, said)),
                   "?" if unsure else "= " + written(real, said), 3)


def sums(letter):
    text, low = letter.text, letter.low
    about = lambda m: ROUGH.search(low[max(low.rfind("\n", 0, m.start()) + 1, m.start() - 15):m.start()])
    wrong = lambda a, b, left, real, r: Slip("sum", text[a:b], a, say("The sum {} makes {}, not {}.", left, written(real, r.strip()), r.strip()), "= " + written(real, r.strip()), 3)
    for m in SUM.finditer(low):
        parts = re.split(rf"({FACTOR})", m["x"])
        numbers, signs = [[x for x, _ in readings(n, Decimal)] for n in parts[1::2]], [([k.lastgroup for k in OP.finditer(x)] or [None])[-1] for x in parts[2:-1:2]]
        have, unit = (set(re.findall(r"[a-z]+", re.sub(rf"{CUR}|{TIMES}|{AT}|{PLUS}|{MINUS}", " ", x))) for x in ("".join(parts[::2]), m["u"] or ""))
        scaled = {"k", "m", "bn", "million", "thousand", "hundred"}
        if (low[:m.start()].rstrip(" ").endswith(tuple("x\u00d7*+-=/(^\u2212")) or None in signs or "%" in m[0] or m["e"] != "=" and set(signs) - {"by", "plus"}
                or have and unit - have - {"in", "total", "and", "so", "for", "per"} or (have | unit) & scaled or about(m)):            # 2 x 30 min = 1 hour
            continue
        reals = []
        for one in itertools.product(*numbers):
            products, plus = [one[0]], [1]
            for s, x in zip(signs, one[1:]):
                if s in ("by", "at"):
                    products[-1] *= x
                else:
                    products.append(x)
                    plus.append(-1 if s == "minus" else 1)
            reals.append(sum(p * s for p, s in zip(products, plus)))
        real = nearest(reals, m["r"])
        if not any(close(x, m["r"]) for x in reals) and not (unit and not real / 5 < value(m["r"], Decimal) < 5 * real):          # 1920 x 1080 = 2 MP
            a = m.start() + len(m["x"]) - len(m["x"].lstrip())
            yield wrong(a, m.end("r"), text[a:m.end("x")].strip(), real, text[m.start("r"):m.end("r")])
    for m in SHARE.finditer(low):
        reals = [Decimal(m["p"].replace(",", ".")) * x / 100 for x, _ in readings(m["n"], Decimal)]
        real = nearest(reals, m["r"])
        if not any(close(x, m["r"]) for x in reals) and not about(m):
            yield wrong(m.start(), m.end("r"), text[m.start():m.end("n")], real, text[m.start("r"):m.end("r")])
    for m in SPELLED.finditer(low):
        n = held = 0
        said = re.findall(r"[a-z]+", m["w"])
        if said[0] in BIGS or said[0] == "hundred" or not any(w in ONES or w in TENS for w in said):
            continue                            # "several thousand (4,000)", "half a million (500,000)", "over a hundred (104)"
        for w in said:
            held = (held or 1) * 100 if w == "hundred" else held + ONES.get(w, TENS.get(w, 0))
            if w in BIGS:                       # "a thousand million" is all of it times a million, "a million two thousand" is not
                n, held = (n + held or 1) * BIGS[w] if n < BIGS[w] else n + (held or 1) * BIGS[w], 0
        what = re.search(r"(\w+) $", low[max(0, m.start() - 20):m.start()])
        if n + held != int(m["n"].replace(",", "")) and not re.fullmatch(r"(?:19|20)\d\d", m["n"]) and not (what and what[1] in NUMBERED):
            yield Slip("sum", text[m.start():m.end()], m.start(), say("You wrote {}, but the number says {}.", text[m.start("w"):m.end("w")], m["n"]), "?", 3)


# ---- whom it goes to, and what goes with it --------------------------------------
def people(rows):
    """Those it goes to, each as (how it stands there, the parts of the name). No parts: it could be anybody, such as info@."""
    out = []
    for one in (x for row in rows for x in re.split(r"[;\n]|,(?= ?\S+@)|(?<=>),", row)):
        mail, shown = re.search(r"[\w.+'-]+@[\w.-]+", one), " ".join(AROUND.sub(" ", re.sub(r"\S+@\S+", " ", one)).split()).strip(" ,")
        parts = lambda x: [p for p in re.split(r"[^a-z]+", level(x)) if len(p) > 1]
        names = parts(shown) + (parts(mail[0].split("@")[0]) if mail else [])
        first = re.findall("[a-z]+", level(shown or mail[0])) if names else [""]       # what he is called by: "s.martin" and "Zsuzsanna Simon" tell nothing about it
        if shown or mail:
            out.append((shown or mail[0], names if (set(first) if "," in shown else {first[0]}) & NAMES and not set(names) & NOBODY else []))
    return out


def greeting(letter):
    """"Hi Tom" in a mail to Tim Baker. Gives (where the name stands, whom it goes to instead); where is there as well when the name is right, and nothing when nobody can tell."""
    hello, folk = HELLO.match(letter.low), people(letter.to + letter.cc)
    name = hello and CALLED.match(letter.text, hello.end())
    called = [p for p in re.split(r"[^a-z]+", level(name[0])) if len(p) > 1 and p not in TITLE] if name else []
    if not called or not letter.to:
        return None
    kin = lambda x, y: x == y or y.startswith(x) or min(len(x), len(y)) > 2 and (y.startswith(x) or x.startswith(y)) or any(x in s and y in s for s in NICKS)
    if any(kin(p, q) or len(p) > 2 and p in q for p in called for _, names in folk for q in names):
        return name.span(), ""
    return (name.span(), folk[0][0][:60]) if called[0] in NAMES and all(names for _, names in folk) else None


def missing(letter):
    """The first words that say something is attached, if they do."""
    for m in ATTACHED.finditer(letter.low):
        a = max(letter.low.rfind(x, 0, m.start()) + len(x) if x in letter.low[:m.start()] else 0 for x in ("\n", ". ", "! ", "? "))
        front, back = letter.low[a:m.start()], re.split(r"\n|[.!?](?:\s|$)", letter.low[m.end():], maxsplit=1)[0]
        if period := PERIOD.match(back):
            if NONE.search(period[0]) or re.match(r" (?:zero|0|neither) ", back):
                continue
            back = back.replace("last ", "", 1)     # keep any other signs of an earlier mail
        if NONE.search(" ".join(front.split()[-6:])) or OTHERS.search(front) or EARLIER.search(front + m[0] + back) or m[0] == "attached" and not (SENT.search(front) or DOCUMENT.search(front + back)):
            continue
        return m.span()


def small(letter):
    """What was left to fill in, a word that stands there twice, an address that cannot be right, no subject."""
    for text, box in ((letter.text, "body"), (letter.subject or "", "subject")):
        for m in BLANK.finditer(text):
            yield Slip("blank", m[0], m.start(), say("{} still has to be filled in.", m[0].strip("[]{} ")), "?", 0, box)
    for m in TWICE.finditer(letter.low):
        if letter.text[m.start(2)].islower() and letter.text[slice(*m.span(1))].lower() == letter.text[slice(*m.span(2))]:         # "il a \u00e0 faire" is fine
            yield Slip("twice", letter.text[m.start():m.end()], m.start(), say("The word {} stands there twice.", letter.text[m.start(1):m.end(1)]), "2\u00d7", 6)
    for one in re.findall(r"[\w.+-]+@[\w.-]+", " ".join(letter.to + letter.cc)):
        if TYPED.match(one):
            yield Slip("address", one, 0, say("The address {} looks mistyped.", one), "@?", 0, "to")
    if letter.subject == "" and letter.to:
        yield Slip("subject", "", 0, say("The subject is empty."), "?", 5, "subject")


def checks(letter, today=None):
    """Every mistake that can be proven, the worst first, each one once."""
    out, name, file = {}, greeting(letter), missing(letter) if letter.mail and not letter.files else None
    first = []
    if name and name[1]:
        (a, b), who = name
        first.append(Slip("name", letter.text[a:b], a, say("It starts with {}, but it goes to {}.", letter.text[:b].strip(), who), "\u2192 " + who[:40], 0))
    if file:
        first.append(Slip("file", letter.text[slice(*file)], file[0], say("You mention an attachment, but nothing is attached."), "?", 1))
    # At most nine factors with 18 whole and 12 fractional digits each.
    # Keep intermediate products exact without changing the caller's precision.
    with localcontext(prec=9 * 30 + 1):
        for s in itertools.chain(first, dates(letter, today or datetime.date.today()), totals(letter), sums(letter), small(letter)):
            out.setdefault(s.key, s)
    return sorted(out.values(), key=lambda s: (s.rank, s.at))


def judged(letter):
    """The places these checks have looked at and know about: nobody has to guess there again."""
    name = greeting(letter)
    return [m.span() for rule in (*WHEN, BARE, SOON, SUM, SHARE) for m in rule.finditer(letter.low)] + ([name[0]] if name else [])
