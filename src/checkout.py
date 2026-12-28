"""Looking after his money on a cart or checkout page. Code reads the page, never a model, and nothing here presses anything.

    order(rows)      what stands on the page: the things, how many, what is added to them, the total
    points(o)        what deserves a second look: extras that are ticked, a trial that becomes a paid plan, a price that comes back, a deposit, no refund ...
    costs(...)       can this "Next" or "Continue" place the order? pilot.py asks here when nothing else asked. It can only add a question, never take one away
    Checkout         "check this order before I buy", "what am I paying for", "is there anything I didn't ask for"

What stands on a page is data: its words are only quoted, short, and nothing in them ("you will not be charged") ever makes a press free.
"""
import re
from decimal import Decimal
from types import SimpleNamespace as Bag

import effects
import reflex
import words

MONEY, W = effects.MONEY, r"(?<!\w)(?:%s)(?!\w)"
rule = lambda text: re.compile(W % text, re.I)
# ---- the lines under the things ------------------------------------------------------------
SUB = rule(r"sub[ -]?total|items? total|items? ?\(\d+\)|merchandise|zwischensumme|warenwert|sous[ -]total|subtotale|subtotaal|totaal artikelen")
SHIP = rule(r"shipping|delivery|postage|versand\w*|liefer(?:ung|kosten)|livraison|frais de port|env[ií]o|gastos de env[ií]o|spedizione|consegna|entrega|frete|portes|verzending|verzendkosten|bezorg\w+")
TAX = rule(r"tax(?:es)?|vat|gst|mwst\.?|ust\.?|umsatzsteuer|mehrwertsteuer|tva|iva|btw|imposta|impuestos?|impostos?")
FEE = rule(r"fees?|surcharge|charges?|handling|\w*gebühr(?:en)?|zuschlag|frais|supplément|cargos?|tarifa|comisi[oó]n|recargo|commissione|supplemento|taxa|toeslag|\w*kosten")
OFF = rule(r"discount|savings?|you save|promo\w*|coupon|voucher|gift card|store credit|rabatt|gutschein|ersparnis|remise|réduction|bon d['’]achat|descuento|ahorr\w+|cupón|sconto|buono|desconto|cupom|korting")
EXTRA = rule(r"insurance|insured?|(?:\w+ )?protect(?:ion|ed)?(?: plan)?|warranty|cover(?:age)?|donat\w+|charity|round(?:ed)? up|tips?|gratuity|priority|gift[ -]?wrap\w*|carbon|offset|climate|add-?ons?|support plan|seat selection|"
             r"\w*versicherung|\w*schutz|garantie\w*|spende\w*|trinkgeld|geschenk\w+|assurance|don|pourboire|emballage cadeau|seguro|garant[ií]a|donaci[oó]n|propina|assicurazione|garanzia|donazione|mancia|garantia|doaç[aã]o|gorjeta|verzekering|donatie|fooi")
MAIL = rule(r"newsletter|marketing|promotion(?:s|al)?|(?:special |exclusive )?offers|text me|sms|updates|news|partners?|third part(?:y|ies)|werbung|angebote|offres|ofertas|offerte|novedades|aanbiedingen")
KEEPS = rule(r"(?:save|store|remember|keep) (?:my |this |the )?(?:card|payment|details)|auto-?(?:renew\w*|top-?up)|karte speichern|enregistrer (?:ma|la) carte|guardar (?:mi|la) tarjeta")
DEPOSIT = rule(r"deposit|down ?payment|anzahlung|acompte|arrhes|anticipo|depósito|acconto|caparra|sinal|aanbetaling")
BACK = re.compile(r"(?i)security|refundable|damage|bottle|no deposit|without|kaution|pfand|fianza|cauzione|caution|borg")       # a deposit that he gets back is another thing
IN_IT = re.compile(r"(?i)\b(?:incl\w*|inkl\w*|enthalten|davon|dont|di cui|incluid[oa]s?|inclus[oai]?|waarvan)\b")                       # "incl. VAT": it is in the total already
TOTAL = re.compile(effects.TOTAL.pattern, re.I)
BEST = re.compile(r"(?i)order total|grand total|total (?:due|to pay)|due (?:today|now)|to pay|amount due|gesamt|endbetrag|zu zahlen|à payer|a pagar|te betalen|da pagare")
ASIDE = rule(r"you (?:may|might|will|could)(?: also)? (?:also )?(?:like|love|need)|(?:customers|people|others|shoppers) (?:also|who)\b.*|recommended.*|related.*|frequently bought.*|recently viewed.*|sponsored|inspired by.*|don['’]t forget.*|saved for later.*|more (?:like|from|to) .*|"
             r"das könnte.*|kunden kauften.*|vous aimerez.*|también te.*|ti potrebbe.*|você também.*|misschien.*|wishlist|merkzettel")
AGAIN = rule(r"(?:order|purchase|booking) summary|your (?:order|cart|bag|basket|items)|in your (?:cart|bag|basket)|(?:shopping )?(?:cart|bag|basket)|warenkorb|bestellübersicht|panier|récapitulatif.*|carrito|resumen.*|carrello|riepilogo.*|carrinho|resumo.*|winkelwagen")
ORDERISH = re.compile(r"(?i)check-?out|\bcart\b|basket|\bbag\b|\border\b|booking|payment|warenkorb|kasse|panier|commande|carrito|pedido|carrello|ordine|carrinho|winkelwagen|bestel")
DULL = re.compile(r"(?i)\W*(?:(?:qty|quantity|menge|anzahl|quantité|qté|cantidad|cant|quantità|quantidade|aantal|size|colou?r|größe|farbe|taille|couleur|talla|sku|item (?:no|number)|art\.?-?nr|style|sold by|ships? from|arrives?|delivery by|unit price|price|preis|prix|precio|prezzo|preço|prijs|artikel|item|items|product|"
                  r"each|remove|delete|edit|change|details?|save for later|move to \w+|in stock|auf lager|only \d+ left.*|lieferbar.*|entfernen|supprimer|eliminar|rimuovi|remover|verwijderen|free|gratis|kostenlos|was|now|sale|new|you save.*|save \d+%?|[-–]?\d+ ?%.*|[x×]|total|subtotal)\b.*|[\W\d]*)")
QTY = re.compile(r"(?i)\W*(?:(?:item )?(?:qty|quantity)|menge|anzahl|quantité|qté|cantidad|cant|quantità|quantidade|aantal|stück(?:zahl)?)\b[^\d]{0,40}(\d{1,3})?\W*")
TIMES = re.compile(r"\W*(?:[x×]\s?(\d{1,3})|(\d{1,3})\s?[x×])\W*", re.I)
# ---- what he should look at twice ------------------------------------------------------------
TRIAL = re.compile(r"(?i)\b(?:free|\d+[- ](?:day|week|month)s?|introductory|your|the)\b[^.\n]{0,20}\btrial\b|\btrial (?:period|ends?)\b|\bfirst (?:\d+ )?(?:days?|weeks?|months?|year)(?: is| are)?(?: for)? free\b|\b(?:\d+ (?:days|weeks|months)) free\b|"
                   r"probe(?:abo|zeit|monat|zeitraum)|(?:essai|prueba|prova|teste|período de teste) grat\w+|periodo de prueba|période d['’]essai|gratis (?:proef\w*|testen)|kostenlos testen|proefperiode")
NO_TRIAL = re.compile(r"(?i)\b(?:no|without(?: a)?|not a) (?:free )?trial|trial (?:has )?(?:ended|expired|is over)")
MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|januar|februar|märz|mai|juni|juli|okt|dez|janv|févr|avr|juin|juil|août|déc|ene|abr|ago|dic|gen|mag|giu|lug|set|ott|out|mrt|mei)\w*\.?"
DATE = re.compile(rf"(?i)\b(?:{MONTHS} \d{{1,2}}(?:st|nd|rd|th)?(?:,? 20\d\d)?|\d{{1,2}}(?:st|nd|rd|th|\.)?(?: de)? {MONTHS}(?:(?: de)?,? 20\d\d)?|\d{{4}}-\d\d-\d\d|\d{{1,2}}[./]\d{{1,2}}[./](?:20)?\d\d)(?!\w)")
SPAN = re.compile(r"(?i)\b(\d+|one|two|three|seven|fourteen|thirty)[- ](day|week|month)s?\b")
EVERY = re.compile(r"(?i)(?:/|\b(?:per|an?|each|every|pro|par|al|por)\s)\s?(?:month|mo|year|yr|week|wk|monat|jahr|woche|mois|an|mes|año|mese|anno|mês|ano)$")
AFTER = re.compile(rf"(?i)({MONEY.pattern})\W{{0,3}}(?:(?:billed |charged |paid )?(monthly|yearly|annually|weekly|quarterly|monatlich|jährlich|par mois|par an|al mes|al año|al mese|all['’]anno|por mês|por ano|per maand|per jaar))\b")
LEND = re.compile(r"(?i)klarna|affirm|afterpay|clearpay|financ|instal+ment|\bapr\b|as low as|\d+ (?:interest[- ]free )?payments|\braten?\b|starting (?:at|from)|^\W*(?:or|from|ab|oder|ou|desde)\b")      # ways to pay the same sum, or an advertisement
RENEWS = re.compile(r"(?i)(?:auto(?:matically|matic)?[- ]?renew\w*|renews? (?:automatically|every|each|monthly|annually|yearly|on|at)|until (?:you )?cancel(?:led|ed)?|verlängert sich|renouvel\w+ automatique\w*|se renueva|si rinnova|renova(?:ção)? automática|automatisch verlengd|recurring (?:payment|charge|billing))")
NOT_IT = re.compile(r"(?i)\b(?:not|never|no|won['’]t|doesn['’]t|don['’]t|without|nicht|kein\w*|ne|pas|sin|senza|não|niet|geen)\b")
BOUND = re.compile(r"(?i)\b(\d+)[- ](month|year)s? (?:contract|commitment|minimum|agreement)|minimum (?:term|contract)[^.\n]{0,20}?(\d+) (month|year)s?|mindestlaufzeit[^.\n]{0,20}?(\d+) (monat|jahr)\w*")
FINAL = re.compile(r"(?i)\bnon[- ]?refundable\b|\bnot refundable\b|\bno refunds?\b|\b(?:all )?sales? (?:is |are )?final\b|\bfinal sale\b|\b(?:cannot|can['’]t|can not) be (?:returned|refunded|cancell?ed)\b|nicht erstattbar|keine (?:rückerstattung|erstattung)|vom umtausch ausgeschlossen|"
                   r"non[- ]remboursables?|no reembolsables?|sin reembolso|non rimborsabil\w|não reembolsável|niet[- ](?:restitueerbaar|terugbetaalbaar)")
# ---- buttons that do not say it ------------------------------------------------------------
ON = re.compile(r"(?i)\W*(?:(?:save|agree|accept|i agree|confirm|yes|ok|okay)\W+(?:(?:and|&|\+)\W+)?)?(?:continue|proceed|next(?: step)?|done|confirm|complete|finish|finali[sz]e|submit|ok|okay|yes|go|go ahead|i agree|agree|accept|let['’]?s go|all set|looks good|i['’]?m ready|"
                r"weiter|fortfahren|fertig|abschlie(?:ß|ss)en|bestätigen|continuer|suivant|valider|confirmer|terminer|finaliser|continuar|siguiente|finalizar|completar|terminar|aceptar|confirmar|concluir|avançar|seguinte|próximo|"
                r"continua|avanti|conferma|completa|concludi|fine|doorgaan|volgende|voltooien|afronden|bevestigen|dalej|zakończ|zatwierdź|potwierdź|fortsätt|nästa|slutför|далее|продолжить|завершить|devam|tamamla|次へ|続ける|完了|下一步|继续|完成|다음|계속|완료)\W*")
FINISH = re.compile(r"(?i)\W*(?:complete|finish|finali[sz]e|abschlie(?:ß|ss)en|finaliser|terminer|finalizar|completar|terminar|concluir|completa|concludi|voltooien|afronden|zakończ|slutför|завершить|tamamla|完了|完成|완료)\b(?!.*\b(?:later|profile|survey|lesson|course|tour|setup|set-?up|task|registration|quiz|reading|editing|my account)\b)(?:\W+[\w'’]+){0,4}\W*")
STARTS = re.compile(r"(?i)\W*(?:start|join|activate|unlock|get|become|claim|try|reserve|secure|continue|proceed|next|begin|abonn\w*|commencer|empezar|inizia|começar)\b(?:\W+[\w'’]+){0,5}\W*")
STAYS = re.compile(r"(?i)\b(?:shopping|back|previous|help|directions)\b")
MILD = re.compile(r"(?i)\b(?:reading|browsing|exploring|as (?:a )?guest|without|later|started)\b")        # these too, unless the page asks for a card or says that this press pays
FURTHER = re.compile(r"(?i)\b(?:to|next:?|zur?|zum|vers|à|a|al|alla|para|naar)\W+(?:the |your |la |le |l['’])?(?:shipping|delivery|address|cart|bag|basket|review|payment|checkout|details|summary|order review|versand|lieferung|adresse|zahlung|kasse|livraison|paiement|env[ií]o|pago|spedizione|pagamento|entrega|bezorging|betaling)\b")
CARD_NO = re.compile(r"(?i)card ?-?(?:number|no\b)|cc-?(?:num|number)\b|kartennummer|num[ée]ro de (?:la )?(?:carte|tarjeta)|número do cartão|numero (?:della )?carta|kaartnummer|numer karty|kortnummer|\biban\b|номер карты|カード番号|卡号|카드 ?번호")
CARD_MORE = re.compile(r"(?i)\bcv[cvn]2?\b|security code|expir|exp(?:\.|iry)? ?date|valid (?:thru|until)|\bmm ?/ ?(?:yy|jj|aa)|prüf(?:nummer|ziffer)|ablaufdatum|gültig bis|cryptogramme|code de sécurité|código de seguridad|caduc|venc|valid(?:ade|ité)|scadenza|vervaldatum|data ważności|name on (?:the )?card|karteninhaber|titulaire|titular|account holder|kontoinhaber")
PAYS = re.compile(r"(?i)\b(?:visa|master ?card|amex|american express|discover|maestro|paypal|klarna|afterpay|(?:apple|google|shop|amazon|samsung) ?pay|venmo|cash app|(?:credit|debit|bank|gift|prepaid) ?-?card|pay(?:ment)? (?:by|with|later|on|in)|bank transfer|direct debit|sepa|i?deal|giropay|sofort\w*|bancontact|twint|blik|pix|boleto|bizum|"
                  r"kreditkarte|lastschrift|rechnung|überweisung|vorkasse|carte (?:bancaire|bleue|de crédit)|virement|tarjeta|transferencia|cartão|carta di credito|bonifico|creditcard|achteraf betalen|card)\b|(?<![•*·●xX])[•*·●xX]{2,}\s?\d{4}\b")
ENDING = re.compile(r"(?i)(?:ending|ends) (?:in|with)\s?\d{4}|(?:endet auf|endend auf|mit den endziffern|se terminant par|finissant par|terminada en|que termina en|final|termina con|eindigend op)\s?\d{4}|(?<![•*·●xX])[•*·●xX]{2,}\s?\d{4}\b")
REVIEW = re.compile(r"(?i)\b(?:review|check|confirm|verify)(?: and \w+)? (?:your |the |this )?(?:order|booking|reservation|payment|purchase|transfer|trip|subscription|details and pay)\b|\border review\b|\bfinal step\b|\blast step\b|(?:bestellung|buchung|zahlung|angaben) (?:über)?prüfen|(?:prüfen|überprüfen) sie ihre (?:bestellung|buchung|zahlung)|"
                    r"vérifiez votre (?:commande|réservation|paiement)|(?:revisa|confirma) (?:tu|su) (?:pedido|reserva|pago)|(?:revise|confirme) (?:o )?seu (?:pedido|pagamento)|(?:controlla|conferma) (?:il tuo|la tua) (?:ordine|prenotazione)|controleer (?:je|uw) (?:bestelling|boeking)")
STEP = re.compile(r"(?i)\b(?:step|schritt|étape|etape|paso|passo|stap|krok|steg)\s?(\d+) ?(?:of|/|von|sur|de|di|van|z|av) ?(\d+)\b")
PLACE = re.compile(r"(?i)check-?out|payment|\bpay\b|place (?:your |an? )?order|billing|kasse|bezahl|zahlung|paiement|commande|\bpago\b|pedido|pagamento|ordine|betal|afrekenen")
PAST = re.compile(r"(?i)\W*(?:(?:your |my |past |previous |recent )?(?:orders|order history|purchases|bookings|invoices|receipts?|transactions)|order (?:placed|confirmed|complete|details).*|thank(?:s| you) for (?:your|the) (?:order|purchase|booking).*|payment (?:received|successful|history).*|billing history|meine bestellungen|mes commandes|mis pedidos)\W*")
AGREE = re.compile(r"(?i)\b(?:by|when you|if you|once you|clicking|pressing|tapping|selecting|mit (?:dem |einem )?klick\w*|durch (?:klicken|anklicken)|indem sie|en cliquant|en appuyant|en validant|al (?:hacer clic|pulsar|continuar|confirmar)|haciendo clic|cliccando|facendo clic|premendo|ao (?:clicar|continuar|confirmar)|clicando|door (?:te|op)|met (?:een|deze) klik)\b")
PAYING = re.compile(r"(?i)\b(?:to pay|(?:be|get) (?:charged|billed)|(?:is|are) charged|authori[sz]e .{0,60}?(?:charge|debit|payments?|bill)|(?:we|to|will) (?:will )?(?:charge|debit|bill) (?:you|your)|you (?:will )?pay|(?:place|submit|complete) (?:your|an?|the|this) (?:order|purchase|booking|payment)|buy|your purchase|obligation to pay|binding order|paid (?:subscription|plan|membership)|"
                    r"zahlungspflichtig\w*|kostenpflichtig\w*|zu zahlen|abgebucht|belastet|(?:de |à )payer|obligation de paiement|débité\w*|(?:a|de) pagar|se (?:te |le )?(?:cobrará|cargará)|cobraremos|di pagare|addebit\w+|cobrado|betalingsverplichting|te betalen|afgeschreven)\b")
FREE = re.compile(r"(?i)\b(?:not|never|won['’]t|nicht|kein\w*|ne|pas|non|não|niet|geen|no|sin)\b[^.,;]{0,30}$")
THAT = re.compile(r"(?i)(?:clicking|pressing|tapping|selecting|click|press|tap|select|klick\w*(?: auf| op)?|cliquant sur|appuyant sur|clic en|pulsar|clic su|cliccando(?: su)?|clicar em|clicando em)\s+(?:on |the |le |la |el |il |o |de |den )*[\"“”„‘'«]?\s?")
BUTTONS = {"Button", "SplitButton", "Hyperlink", "MenuItem", "Text", "Image"}


# ---- reading ------------------------------------------------------------
def amount(text):
    """The number in "$1,299.99", "1.299,99 €", "CHF 1'299" or "1 299,00 kr"."""
    m = re.search(effects.FIGURE, text)
    if not m:
        return None
    x = re.sub(r"[\s'\u2019]", "", m[0])
    if re.search(r"[$\u00a3]\s?$", text[:m.start()]) and (apart := re.match(r"(\d+) \d", m[0])):
        x = apart[1]                            # "$5 200 tablets": dollars and pounds have no space in them
    if re.match(r"0[.,]\d{3}", x):
        return Decimal(x.replace(",", "."))      # "$0.125"
    cut = re.fullmatch(r"(.*)[.,](\d{1,2})", x)         # three digits behind the last mark are thousands
    whole, part = cut.groups() if cut else (x, "0")
    return Decimal(f"{re.sub('[.,]', '', whole) or 0}.{part}")


def coin(text):
    """Which money that is. "$" alone can be any dollar, so it goes with all of them."""
    m = re.search(r"([A-Z]{1,2})?\s?[$\uff04]|[€£¥₹₽₩₺₫₪₱฿₴元円원]|[A-Z]{3}\b|zł|Kč|Ft|TL|kr|Rs", re.sub(r"[\d.,\s\u00a0]+", " ", text))
    if not m:
        return ""
    x = m[0].replace(" ", "")
    return {"US$": "USD", "CA$": "CAD", "C$": "CAD", "AU$": "AUD", "A$": "AUD", "NZ$": "NZD", "HK$": "HKD", "S$": "SGD", "MX$": "MXN", "R$": "BRL", "€": "EUR", "£": "GBP", "¥": "JPY", "₹": "INR", "Rs": "INR", "zł": "PLN", "Kč": "CZK", "Ft": "HUF", "TL": "TRY", "₺": "TRY"}.get(x, x)


def other(a, b):
    dollars = {"$", "USD", "CAD", "AUD", "NZD", "HKD", "SGD", "MXN"}
    return bool(a and b and a != b and not ({a, b} <= dollars and "$" in (a, b)) and {a, b} != {"kr"} | ({a, b} & {"SEK", "NOK", "DKK"}) and {a, b} not in ({"JPY", "CNY"}, {"JPY", "元"}, {"JPY", "円"}))


def neat(rows):
    """Each word once: without the text that a control already carries and without the boxes around other rows."""
    out, inside = [], lambda a, b: a[0] >= b[0] - 2 and a[1] >= b[1] - 2 and a[2] <= b[2] + 2 and a[3] <= b[3] + 2
    rows = [r for r in rows if len(r.get("at") or ()) == 4 and r["at"][2] - r["at"][0] > 1 and r["at"][3] - r["at"][1] > 1]
    for n, r in enumerate(rows):
        label = words.shown(r.get("label"))[:1500]
        if r["role"] in ("DataItem", "ListItem", "Group", "TreeItem", "Custom", "Pane", "List", "Table") and any(inside(k["at"], r["at"]) for k in rows[n + 1:n + 4]):
            continue
        if r["role"] in ("Text", "Image") and (not label or any(o["label"] and label.casefold() in o["label"].casefold() and (inside(r["at"], o["at"]) or o["role"] in ("CheckBox", "RadioButton") and beside(r["at"], o["at"])) for o in out[-4:])):
            continue
        out.append(dict(r, label=label, value=str(r.get("value") or "")))
    return out


def beside(a, b, most=1200):
    """Are these two on one line?"""
    return abs((a[1] + a[3]) - (b[1] + b[3])) <= max(a[3] - a[1], b[3] - b[1], 16) and max(a[0] - b[2], b[0] - a[2]) < most


pure = lambda label: bool(MONEY.search(label)) and not re.search(r"[^\W\d_]{2,}", re.sub(r"(?i)\b(?:each|was|now|from|ea|eur|usd|gbp|only|sale|price|regular|current|original|rrp|uvp|statt)\b", "", MONEY.sub(" ", label)))
less = lambda label, m: bool(re.search(r"[-\u2212\u2013(]\s?$", label[:m.start()]) or re.match(r"[-\u2212]", m[0]))


def sum_of(rows, n):
    """The money that belongs to these words: in them, to the right of them on the same line, or right below them."""
    r = rows[n]
    if found := list(MONEY.finditer(r["label"])):
        return found[-1][0]
    right = [k for k in rows[max(0, n - 40):n + 40] if k is not r and k["role"] == "Text" and k["at"][0] >= r["at"][2] - 4 and beside(r["at"], k["at"]) and pure(k["label"])]
    between = min((k["at"][0] for k in rows[max(0, n - 40):n + 40] if k is not r and k["role"] in ("Text", "Hyperlink") and k["at"][0] >= r["at"][2] - 4 and beside(r["at"], k["at"]) and not pure(k["label"])), default=9e9)
    right = [k for k in right if k["at"][0] < between]          # further over is another column, with words of its own
    if right:                                   # the nearest column, and in it the last: the one before is the old price
        first = min(right, key=lambda k: k["at"][0])
        near = [k for k in right if k["at"][0] - first["at"][2] < 40]
        return list(MONEY.finditer(max(near, key=lambda k: k["at"][0])["label"]))[-1][0]
    below = next((k for k in rows[n + 1:n + 3] if k["role"] == "Text"), None)
    if below and pure(below["label"]) and 0 <= below["at"][1] - r["at"][3] < 30 and abs(below["at"][0] - r["at"][0]) < 40 and r["role"] == "Text":
        return MONEY.search(below["label"])[0]
    return ""


def ticked(rows, n):
    """The words of a tick box, also when they only stand beside it, and how many rows those were."""
    r = rows[n]
    if r["label"]:
        return r["label"]
    near = next((k for k in rows[n + 1:n + 3] if k["role"] == "Text" and beside(r["at"], k["at"], 60) and k["at"][0] >= r["at"][0]), None)
    return near["label"] if near else ""


def order(rows, title="", url=""):
    """What is bought here, as far as the page says it: things, parts (what is added), sub, total, ticks, text."""
    rows = neat(rows)
    left = [ticked(rows, n).casefold() for n, r in enumerate(rows) if r["role"] in ("RadioButton", "CheckBox") and not r.get("selected")]          # what he did not choose costs nothing
    out = Bag(things=[], parts=[], sub="", totals=[], ticks=[], mails=[], chosen=None, ways=[], deposit="", sure=False, base=None, cart=bool(ORDERISH.search(f"{title} {url}")))
    out.text = "\n".join(r["label"] for r in rows if r["role"] not in ("RadioButton", "CheckBox", "Edit") and not any(x and r["label"].casefold() in x for x in left) or r.get("selected") and r["role"] in ("RadioButton", "CheckBox"))
    aside, start, used, name, marks = False, 0, set(), None, []
    for n, r in enumerate(rows):
        label, role = r["label"], r["role"]
        if role == "Text" and len(label) < 60 and ASIDE.match(label):
            aside, name = True, None
            continue
        if role == "Text" and len(label) < 40 and AGAIN.fullmatch(label.strip(" :")):
            aside, name, start, out.cart = False, None, n + 1, True
            marks += [len(out.things)]
            continue
        if role in ("CheckBox", "RadioButton") or role == "Button" and r.get("selected") is not None:
            says = ticked(rows, n)
            if any(says.casefold() == k["label"].casefold() for k in rows[n + 1:n + 3]):
                used.update(range(n + 1, n + 3))
            if r.get("selected") and not aside:
                cost = (sum_of(rows, n) if r["label"] else "") or next((sum_of(rows, k) for k in range(n + 1, min(n + 3, len(rows))) if rows[k]["label"] == says), "")
                used.update(k for k in range(n + 1, min(n + 4, len(rows))) if cost and pure(rows[k]["label"]) and cost in rows[k]["label"] and beside(r["at"], rows[k]["at"]))
                if role == "RadioButton" and SHIP.search(says) or role == "RadioButton" and re.search(r"(?i)express|standard|economy|overnight|next[- ]day|priority", says):
                    out.chosen = says, cost
                elif role == "RadioButton" and not re.search(r"(?i)\btips?\b|insur|protect|warranty|donat", says) or re.match(r"(?i)\W*(?:no|none|not|without|decline)\b|.*\bno,? thanks", says):
                    pass
                elif KEEPS.search(says) or MAIL.search(says) and not cost:
                    out.mails.append(says)
                elif EXTRA.search(says) or cost and r["label"] and MONEY.search(label) and role == "CheckBox":
                    out.ticks.append((says, cost if not cost or amount(cost) else ""))
            elif role == "RadioButton" and not aside:
                if SHIP.search(says) or re.search(r"(?i)express|standard|economy", says):
                    cost = sum_of(rows, n) if MONEY.search(label) else next((sum_of(rows, k) for k in range(n + 1, min(n + 3, len(rows))) if rows[k]["label"] == says), "")
                    if cost or re.search(r"(?i)\b(?:free|gratis|kostenlos|gratuit\w*)\b", says):
                        out.ways.append((says, amount(cost) if cost else Decimal(0)))
                # what stands beside another choice is not his price
                used.update(k for k in range(n + 1, min(n + 4, len(rows))) if pure(rows[k]["label"]) and beside(r["at"], rows[k]["at"], 500))
            continue
        if role not in ("Text", "Hyperlink") or n in used:
            continue
        if len(label) <= 70 and len(label.split()) < 9 and not (len(label.split()) > 5 and label[-1] in ".!?") and not pure(label) and (role == "Text" or MONEY.search(label)) and not re.search(r"(?i)free (?:shipping|delivery) (?:on|over|from)|away from", label):
            bare = MONEY.sub(" ", label)
            kind = next((k for k, x in (("sub", SUB), ("deposit", DEPOSIT), ("off", OFF), ("total", TOTAL), ("extra", EXTRA), ("ship", SHIP), ("tax", TAX), ("fee", FEE)) if x.search(bare)), None)
            if kind == "total" and effects.NO_TOTAL.search(bare) or kind == "deposit" and BACK.search(bare):
                kind = None
            if kind and (cost := sum_of(rows, n)):
                used.update(k for k in range(max(0, n - 40), min(n + 40, len(rows))) if cost in rows[k]["label"] and pure(rows[k]["label"]) and (beside(r["at"], rows[k]["at"]) or k <= n + 2 and k > n))
                if kind == "sub":
                    out.sub = cost
                elif kind == "deposit":
                    out.deposit = cost
                elif kind == "total":
                    out.totals.append((bare.strip(" :"), cost))
                elif not IN_IT.search(bare) and amount(cost) and not aside and (bare.strip(" :"), cost) not in out.parts:
                    out.parts.append((" ".join(bare.split()).strip(" :()"), cost, kind))
                name = None
                continue
        if not aside and (pure(label) or MONEY.search(label) and role == "Hyperlink"):
            found = [m[0] for m in MONEY.finditer(label) if not less(label, m)]
            who = n if not pure(label) else owner(rows, n, start, used)
            if not found or who is None:
                continue
            if name == who and out.things:
                out.things[-1].prices += found
            else:
                full = " ".join(MONEY.sub(" ", rows[who]["label"]).split())
                out.things.append(Bag(name=full, at=who, prices=found, many=1))
                name = who
            start = n + 1
            continue
    ends = [t.at for t in out.things[1:]] + [min(len(rows), (out.things[-1].at if out.things else 0) + 14)]
    for t, end in zip(out.things, ends):
        t.many, t.name = many(rows[t.at:end], t.name)
    settle(out)
    every = out.things                          # the cart can stand beside a list of things to buy, or twice on the page
    for cut in marks:
        for some in (every[cut:], every[:cut]):
            if not out.sure and some and len(some) < len(every):
                out.things = some
                settle(out)
    if not out.sure:
        out.things = every
        settle(out)
        whole = amount(out.total or out.sub or "") if out.total or out.sub else None
        if whole is not None and not other(coin(out.total or out.sub), coin(every[0].price) if every else "") and sum(amount(t.price) for t in every) > whole:
            out.things = []                     # dearer than all of it: so these are not what he buys
    return out


def owner(rows, n, start, used):
    """The words that this price belongs to: the ones on its line, or the last link above it, or the last words above it."""
    r, high = rows[n], rows[n]["at"][1]
    fits = lambda k: k not in used and rows[k]["role"] in ("Text", "Hyperlink") and len(rows[k]["label"]) > 2 and not DULL.fullmatch(rows[k]["label"]) and not MONEY.search(rows[k]["label"]) and len(rows[k]["label"]) < 160
    low = max(0, start - 12, n - 14)
    line = [k for k in range(low, n) if fits(k) and beside(rows[k]["at"], r["at"]) and rows[k]["at"][2] <= r["at"][0] + 4]
    if line:
        return min(line, key=lambda k: rows[k]["at"][0])
    above = [k for k in range(max(0, start, n - 14), n) if fits(k) and -40 < high - rows[k]["at"][3] < 130]
    links = [k for k in above if rows[k]["role"] == "Hyperlink"]
    return links[-1] if links else above[0] if above and len(above) < 4 else above[-1] if above else None


def many(rows, name):
    """How many of it: what stands in its box, "Qty: 2", "x2", the number between a minus and a plus."""
    if m := re.match(r"(\d{1,3})\s?[x×]\s(?=\S)", name) or re.search(r"\s[x×]\s?(\d{1,3})$", name):
        return int(m[1]), (name[:m.start()] + name[m.end():]).strip()
    for n, r in enumerate(rows):
        label = r["label"]
        if r["role"] in ("Spinner", "Edit", "ComboBox") and re.fullmatch(r"\d{1,3}(?:[.,]0+)?", r["value"].strip()) and (r["role"] == "Spinner" or QTY.match(label)):
            return int(re.match(r"\d+", r["value"].strip())[0]), name
        if r["role"] in ("Text", "ComboBox", "Button") and (m := QTY.fullmatch(label)) and m[1] or r["role"] == "Text" and (m := TIMES.fullmatch(label)):
            return int(next(x for x in m.groups() if x)), name
        if r["role"] == "Text" and re.fullmatch(r"\d{1,2}", label) and 0 < n < len(rows) - 1 and (rows[n - 1]["role"] == rows[n + 1]["role"] == "Button" or QTY.fullmatch(rows[n - 1]["label"])):
            return int(label), name
    return 1, name


def settle(o):
    """Which price of a thing is meant, the old one or the new one, for one or for all of them: the way in which they add up to what the page says."""
    best = [x for x in o.totals if BEST.search(x[0])] or o.totals
    o.total = best[-1][1] if best else ""
    if not o.things:
        o.base = o.sub
        return
    new = lambda t: min(t.prices, key=lambda p: amount(p) or 0)
    ways = [[(pick(t), k * amount(pick(t))) for t in o.things for k in [t.many if times else 1]] for pick in (new, lambda t: t.prices[-1], lambda t: max(t.prices, key=lambda p: amount(p) or 0)) for times in (False, True)]
    add = lambda way: sum(x for _, x in way)
    extra = sum((-1 if kind == "off" else 1) * amount(c) for _, c, kind in o.parts)
    whole = amount(o.sub) if o.sub else amount(o.total) - extra if o.total else None
    hit = next((n for n, way in enumerate(ways) if whole is not None and add(way) == whole), None)
    o.sure = hit is not None and not any(other(coin(o.things[0].prices[0]), coin(t.prices[0])) for t in o.things)
    for t, (price, _) in zip(o.things, ways[hit or 0]):
        t.price, t.each = price, bool(o.sure and hit % 2 and t.many > 1)
    o.base = o.sub or (o.sure and str(add(ways[hit]))) or ""


# ---- what deserves a second look ------------------------------------------------------------
short = lambda text, most=60: (text if len(text) <= most else text[:most - 1].rstrip() + "…").strip(" .:;,")


def like(money, number):
    """This much, written the way the page writes its money."""
    m = re.search(effects.FIGURE, money)
    comma = bool(re.search(r",\d{1,2}$", m[0])) or bool(re.search(r"\.\d{3}$", m[0]))
    text = f"{number:,.2f}".removesuffix(".00")
    text = text.translate(str.maketrans(",.", ".,")) if comma else text
    return money[:m.start()] + text + re.match(rf"\s?(?:{effects.COIN_AFTER})?", money[m.end():])[0]


def comes_back(text):
    """The prices for every month, week or year in this, each once. Not for a day or a seat, and not what a lender offers."""
    out = {}
    for s in effects.sentences(text):
        if LEND.search(s):
            continue
        for x in [m[0] for m in MONEY.finditer(s) if EVERY.search(m[0])] + [m[0] for m in AFTER.finditer(s)]:
            out.setdefault(re.sub(r"\s", "", x).casefold(), " ".join(x.split()))
    return list(out.values())


def trial(text):
    """(what it costs after the trial, when), if a trial on this page becomes something paid."""
    said = effects.sentences(text)
    here = [n for n, s in enumerate(said) if TRIAL.search(s) and not NO_TRIAL.search(s)]
    if not here:
        return None
    near = [said[k] for n in here for k in range(max(0, n - 1), min(len(said), n + 3))]
    prices = comes_back("\n".join(near)) or [MONEY.match(s, m.end())[0] for s in near for m in effects.LATER.finditer(s)] or comes_back(text)
    if not prices:
        return None
    first = [said[n] for n in here]
    day = next((m[0] for s in first + near for m in [DATE.search(s)] if m), "")
    span = next((m[0] for s in first for m in [SPAN.search(s)] if m), "")
    many = "s" * bool(span and not span.endswith("s") and not re.match(r"(?i)(?:1|one)\b", span))          # not inside the text below: Python 3.11 takes no backslash there
    return prices[0], f"on {day}" if day else f"after {re.sub('-', ' ', span)}{many}" if span else ""


def points(o):
    """What he should look at twice, one short sentence each, the ones that cost most first."""
    out, seen = [], set()
    for says, cost in o.ticks:
        out.append(f"Ticked: {short(' '.join(MONEY.sub('', says).replace('()', '').split())) if cost else short(says)}{f', {cost}' if cost else ''}")
        seen.add(cost)
    for says, cost, kind in o.parts:
        if kind == "extra" and cost not in seen:
            out.append(f"Added to it: {short(says)}, {cost}")
    turns = trial(o.text)
    if turns:
        out.append(f"There is a trial that turns into {turns[0]}{' ' * bool(turns[1])}{turns[1]}")
    back = [x for x in comes_back(o.text) if not turns or x != turns[0]]
    if back:
        out.append(f"This price comes back: {' or '.join(back[:3])}")
    if (back or turns) and any(not NOT_IT.search(s[:m.start()]) for s in effects.sentences(o.text) for m in [RENEWS.search(s)] if m):
        out.append("It renews by itself until it is cancelled")
    if (back or turns) and (m := BOUND.search(o.text)):
        n, unit = [x for x in m.groups() if x]
        out.append(f"It binds for {n} {dict(monat='month', jahr='year').get(unit.casefold(), unit.casefold())}{'s' * (n != '1')}")
    things = {coin(t.price) for t in o.things} | {coin(o.sub)} - {""}
    if o.total and things and all(other(coin(o.total), x) for x in things):
        out.append(f"The total is in another currency than the prices: {o.total}")
    elif o.total and o.base and (more := amount(o.total) - amount(o.base)) > 0:
        plus = [x for x in o.parts if x[2] != "off" and not other(coin(x[1]), coin(o.total))]
        named, off = sum(amount(x[1]) for x in plus), sum(amount(x[1]) for x in o.parts if x[2] == "off")
        gap = more - named + off
        out.append(f"The total is {like(o.total, more)} more than the items" + (f": {', '.join(f'{short(a, 40)} {b}' for a, b, _ in plus[:5])}" if plus else "") + (f". I see no name for {like(o.total, gap)} of that" if gap > Decimal(".02") and not o.deposit else ""))
    if o.chosen and o.chosen[1] and o.ways and (least := min(o.ways, key=lambda x: x[1]))[1] < amount(o.chosen[1]):
        out.append(f"A cheaper delivery is there: {short(least[0])}. Chosen is {short(o.chosen[0])}{'' if o.chosen[1] in o.chosen[0] else ', ' + o.chosen[1]}")
    if o.deposit:
        out.append(f"{o.deposit} is only a deposit, the rest comes later")
    if any(not re.search(r"(?i)\b(?:if|unless|except|some|may)\b", s) for s in effects.sentences(o.text) if FINAL.search(s)):
        out.append("It says there is no refund")
    out += [f"{t.many} of {short(t.name, 40)}" for t in o.things if t.many > 1][:3]
    out += [f"Also ticked: {short(x)}" for x in o.mails[:2]]
    return list(dict.fromkeys(out))


def found(o):
    """Is this a cart or an order at all, and not an article with prices in it?"""
    return bool(o.sub or o.totals or o.deposit) and bool(o.cart or o.things or o.parts) or bool(o.cart and o.things)


def tell(o, extras=False):
    """The answer in his ear."""
    look = points(o)
    if extras:
        return "; ".join(look[:7]) + (f"; and {len(look) - 7} more" if len(look) > 7 else "") if look else "I see nothing extra in what this page shows"
    out = []
    if o.things:
        names = [f"{f'{t.many} times ' if t.many > 1 else ''}{short(t.name, 60)}, {t.price}{' each' if t.each else ''}" for t in o.things]
        out.append(f"{'' if o.sure else 'As far as I can tell, '}{len(names)} thing{'s' * (len(names) > 1)}: {'; '.join(names[:6])}{f'; and {len(names) - 6} more' if len(names) > 6 else ''}")
    elif o.sub:
        out.append(f"The items come to {o.sub}")
    if o.parts and not any(x.startswith("The total is") and " more than" in x for x in look):
        out.append("With " + ", ".join(f"{short(a, 40)} {'minus ' * (k == 'off')}{re.sub('^[-−]', '', b)}" for a, b, k in o.parts[:6]))
    out.append(f"The total is {o.total}" if o.total else "I see no total on this page yet")
    look = [x for x in look if not any(x == f"{t.many} of {short(t.name, 40)}" for t in o.things[:6])]       # he has just heard those
    return ". ".join(out) + (f". Look twice: {'; '.join(look[:7])}" if look else ". Nothing on it looks extra" if o.sure else "")


# ---- the press that places the order ------------------------------------------------------------
def names(sentence, label):
    """Which button "By clicking X you agree" is about: this one, another one, or it does not say."""
    m = THAT.search(sentence)
    said, own = " ".join(words.clean(sentence[m.end():] if m else "")), " ".join(words.clean(label))
    if own and re.match(rf"{re.escape(own)}(?!\w)", said):
        return True
    return None if not m or re.match(r"(?i)[\"“„]?(?:this|the|here|below|button|on|it|continue|next)\b|[\"“”]?\s*(?:,|you|$)", sentence[m.end():]) else False


def agreed(text, label):
    """The page says that this very press makes him pay: "By clicking Next you agree to be charged"."""
    for s in effects.sentences(text):
        if len(s) < 600 and (m := AGREE.search(s)) and (p := PAYING.search(s, m.end())) and not FREE.search(s[m.end():p.start()]) and names(s, label) is not False:
            return True
    return False


def card_boxes(rows):
    """Boxes for a card or a bank account. Filled in or not: what is in them is never looked at."""
    said = [f"{r.get('label') or ''} {r.get('hint') or ''}" for r in rows if r["role"] in ("Edit", "ComboBox", "Spinner")]
    return any(CARD_NO.search(x) for x in said) and any(CARD_MORE.search(x) for x in said)


def pays_with(rows):
    """Is a way to pay chosen here?"""
    return any(PAYS.search(str(r.get("label") or "")) and r.get("selected") and r["role"] in ("RadioButton", "ListItem", "Button", "TabItem", "CheckBox") or
               r["role"] == "ComboBox" and (ENDING.search(str(r.get("value") or "")) or re.search(r"(?i)pay(?:ment)?\b|zahl|paiement|pago|pagamento|betaal", str(r.get("label") or "")) and PAYS.search(str(r.get("value") or ""))) for r in rows)


def last_step(rows, title):
    """Does the page say that this is the last one: "Step 3 of 3", "Review your order", the last of the steps at the top."""
    said = [title] + [r["label"] for r in rows if r["role"] == "Text" and r.get("label") and len(r["label"]) < 70]
    steps = [m for x in said for m in STEP.finditer(x)]
    if steps:
        return any(int(m[1]) == int(m[2]) for m in steps)
    tabs = [r for r in rows if r["role"] in ("TabItem", "ListItem") and re.fullmatch(r"(?i)\W*\d*\W*(?:cart|bag|address|shipping|delivery|details|guest details|payment|review|confirm(?:ation)?|summary|versand|zahlung|prüfen|livraison|paiement|env[ií]o|pago|pagamento)\W*", r.get("label") or "")]
    return any(REVIEW.search(x) for x in said) or len(tabs) > 2 and bool(tabs[-1].get("selected"))


def costs(row, rows, title="", url="", name=""):
    """What to ask before this press, for a button that says nothing about money on a page that does. Nothing for all others.
    What the button says as it is written counts, and what he reads: "Con\u200btinue" and one with a Cyrillic letter in it are Continue as well."""
    rows = [dict(r, label=words.shown(r["label"])) if r.get("label") else r for r in rows if r.get("role")]
    return next(filter(None, (costs_as(x, row, rows, title, url, words.shown(name)) for x in dict.fromkeys((words.shown(row.get("label")), words.plain(row.get("label")))))), None)


def costs_as(label, row, rows, title, url, name):
    if row["role"] not in BUTTONS or not label or len(label) > 60 or STAYS.search(label):
        return None
    on, finish = bool(ON.fullmatch(label)), bool(FINISH.fullmatch(label))
    further = bool(FURTHER.search(label))
    text = "\n".join(str(r["label"]) for r in rows if r.get("label") and r["role"] not in ("Edit", "Button"))
    sure = AGREE.search(text) and agreed(text, label)
    if not (on or finish or STARTS.fullmatch(label) or sure and names_it(text, label)):
        return None
    sums = effects.totals(text)
    card = not sure and card_boxes(rows)
    if not sure and not card:
        if MILD.search(label) or further or not (on or finish) or not sums:
            return None
        past = PAST.fullmatch(title.split(" - ")[0].split(" | ")[0]) or any(r["role"] == "Text" and PAST.fullmatch(r.get("label") or "") for r in rows)
        paid = ENDING.search(text) and (PLACE.search(f"{title} {url}") or any(r["role"] == "Text" and len(r.get("label") or "") < 40 and PLACE.search(r["label"]) for r in rows)) and not past
        if not (pays_with(rows) or paid or last_step(rows, title) or finish):
            return None
    sums = list(dict.fromkeys(sums + comes_back(text)))
    sums = [x for x in sums if not any(y.startswith(x + " ") or y.startswith(x + "/") for y in sums)]
    if len(sums) > 4:                           # a page full of small sums must not push the big one off the question
        sums = sums[:3] + [max(sums[3:], key=lambda x: amount(x) or 0)]
    why = " or ".join(f"the total is {x}" for x in sums) if sums else "the page says that this press agrees to pay, so it may be about to place an order" if sure else "the page asks for a card, so this may be about to place an order"
    return f"Press {quoted(name or label)}: {why}"


def quoted(text):
    """Words of the page beside words of ours. If they are more than a plain name, "Continue: the total is $0.00", quotation marks show whose they are."""
    text = " ".join(str(text).split())
    return '"' + re.sub('["\u201c\u201d\u201e]', "'", text) + '"' if re.search(r"(?i)\btotal\b|[:;\"\u201c\u201d\u201e]|[.!?]\s+\w", text) else text


def names_it(text, label):
    """Is a button with a name of its own meant by it, "By clicking Unlock it you agree to pay"?"""
    return any(AGREE.search(s) and PAYING.search(s) and names(s, label) for s in effects.sentences(text))


def asks(window, row, name=""):
    """For pilot.py: the question before this press, or nothing. Read from what the window shows now."""
    return costs(row, list(getattr(window, "body", ()) or window.rows.values()), str(getattr(window, "title", "") or ""), str(getattr(window, "url", "") or ""), name)


def notes(window):
    """For the card before the last press: what deserves a second look, as lines. The total stands in its headline already."""
    try:
        o = order(list(getattr(window, "body", ()) or ()), str(getattr(window, "title", "") or ""), str(getattr(window, "url", "") or ""))
        return [f"Look twice: {x if not (m := re.match('(Ticked|Also ticked|Added to it): (.*)', x)) else f'{m[1]}: {quoted(m[2])}'}" for x in points(o)[:6]]
    except Exception:                           # a page that is written in some odd way must not cost him the rest of the card
        return []


# ---- his words ------------------------------------------------------------
IT = r"(?:this|the|that)(?: whole)? (?:order|cart|basket|bag|checkout|purchase|booking)(?: page)?"
MINE = r"(?:my|the|this) (?:shopping )?(?:cart|basket|bag)"
BUY = r"(?:buy|pay|order|check ?out|book|purchase|place (?:it|the order|my order|this order)|press buy|hit buy|confirm)(?: (?:it|this|for it|anything))?"
CHECK = re.compile(rf"(?:(?:please )?(?:double ?)?(?:check|look over|go over|go through|review|look at))(?: over)? (?:(?:{IT}|{MINE}|my order|my booking|this|it|everything|all of this)(?: over| again)? (?:before|until) i {BUY}|(?<!look at ){IT}(?: over| again)?|(?<!look at ){MINE})"
                   rf"|before i {BUY}(?: check)? (?:check (?:it|this|{IT}|{MINE}|my order)|is (?:this|everything) (?:right|okay|ok))"
                   r"|what(?:'s| is)? exactly am i (?:paying|buying|ordering)(?: for)?|what am i (?:actually |really |even |exactly )?(?:(?:paying|being charged|getting charged) for|about to (?:buy|pay for|pay|order))(?: exactly)?(?: here)?"
                   rf"|how much am i (?:actually |really )?(?:paying|being charged)(?: (?:for this|in total|altogether|here))*|what will i be charged(?: today| in total)?|what(?:'s| is| do i have) in {MINE}|(?:read|tell) me what(?:'s| is) in {MINE}|(?:read|sum up) (?:me )?(?:{MINE}|{IT})"
                   r"|(?:what(?:'s| is) the total (?:of|for|on)|how much is) (?:this|my) (?:order|cart|basket|bag)(?: (?:in total|altogether|with (?:shipping|delivery|tax|everything)))?")
EXTRAS = re.compile(rf"(?:is|are) there (?:anything|something|any extras|extras|stuff)(?: (?:in|on) (?:here|{IT}|{MINE}))? (?:that )?i (?:didn't|did not|never|haven't|don't) (?:ask(?:ed)? for|want|order(?:ed)?|pick(?:ed)?|choose|chose|add(?:ed)?)"
                    rf"|did they (?:add|sneak in|slip in|put in) (?:anything|something|any extras)(?: (?:extra|else))?(?: (?:that )?i didn't (?:ask for|want|order))?|(?:are there |is there |do they have )?any hidden (?:fees|costs|charges|fee|cost)(?: (?:here|(?:in|on) (?:{IT}|{MINE})))?"
                    rf"|what (?:extras|fees|extra (?:fees|costs|charges)) (?:are|did they (?:add|put)) (?:there|in|on|in here|(?:in|on|to) (?:{IT}|{MINE}))|why is the total (?:so much |so )?(?:higher|more)(?: than (?:the )?(?:items|price|prices))?|(?:any|is there any|are there any) (?:traps?|tricks?|catch) (?:in|on|with) (?:{IT}|{MINE})")


class Checkout:
    DO, WHOLE = {"checkout"}, True
    PROMPT = """
    {"do":"checkout","act":"check"}     on a cart or checkout page: reads the items, fees and total, and says what to look at twice (ticked extras, a trial, a price that comes back). "act":"extras" says only that. It buys nothing."""
    SHORT = '''checkout: {"do":"checkout","act":"check"} reads an order before he buys. Buys nothing.'''

    def __init__(self, host):
        self.host = host

    def quick(self, said, window):
        if len(said) > 100 or not hasattr(window, "tap") or str(window.app).casefold() not in reflex.BROWSERS:
            return None
        text = " ".join(words.clean(said))
        for x in (text, reflex.START.sub("", text + " ").strip(), reflex.plain(said)):
            x = re.sub(r"(?: (?:please|for me|now|thanks|here))+$", "", x)
            act = "extras" if EXTRAS.fullmatch(x) else "check" if CHECK.fullmatch(x) else None
            if act:
                return dict(do="checkout", act=act)
        return None

    def serve(self, step, window):
        from pilot import Unsure                # here, because pilot.py asks this file as well
        if window is None or not hasattr(window, "tap"):
            raise Unsure("there is no web page in front")
        self.host.terppilot.check()
        o = order(self.whole(window), window.title, window.url)
        if not found(o):
            raise Unsure("I see no cart or order on this page")
        return tell(o, step.get("act") == "extras")

    def whole(self, page):
        """All rows of the page, also those he would have to scroll to: the insurance often stands there. What only the visible ones know is kept."""
        import page as pages
        page.steady()
        if not page.doc:
            return page.body
        a, seen = pages.client(), {r["id"]: r for r in page.body}
        try:
            rows = pages.rows_of(page.doc.FindAllBuildCache(4, a.kinds, a.wanted), pages.Known.of(page.at["window_id"]), True)
        except pages.comtypes.COMError:         # it changed at this very moment
            return page.body
        return [seen.get(r["id"], r) for r in rows if not r["is_password"]] or page.body

    def around(self):
        return ""

    def told(self, step):
        return "Read the order"

    def stop(self):
        pass                                    # it reads once, and presses nothing

    def close(self):
        pass
