"""A web form that does not go through: what is still empty, what the page marks as wrong and why, which tick it waits for, in the order of the page.
Told from the names, marks and places on the page alone, without a model. It fills in and ticks nothing, and knows of a password only whether there is one."""
from collections import namedtuple
import re
import time

import handover
import knobs
import overlay
import page as pages
import reflex
import surf
import words
from page import comtypes                   # through there, because it first says how this program uses threads
from pc import Trouble
from pilot import Unsure

BOXES, FIELDS = {"Edit", "ComboBox", "Spinner"}, {"Edit", "ComboBox", "Spinner", "CheckBox", "RadioButton"}
REQUIRED, HELP, READS = 30025, 30013, 30102         # Windows' numbers for: this has to be filled in, the grey example in a box, and what the page's own marks say
any_of = lambda *parts: re.compile("|".join(parts), re.I)
fold = lambda t: " ".join(re.findall(r"[^\W_]+", str(t or "").casefold()))
flat = lambda t: " ".join(str(t or "").replace("\u2019", "'").split())

MUST = r"(?:required|mandatory|pflichtfeld|erforderlich|obligatoire|requis|obligatori[oa]|requerid[oa]|richiest[oa]|obrigat[óo]ri[oa]|verplicht)"
NEEDED = any_of(rf"^\s*\*(?!\w)|\*\s*:?\s*$|\*\s*\(|[(\[]\s*{MUST}\s*[)\]]|^\W*{MUST}\W*$")            # "Seats required" is no mark, "Seats (required)" is
OPTIONAL = any_of(r"\boptional(?:e[rs]?)?\b", r"\bfreiwillig\b", r"\bfacultati(?:f|ve)\b", r"\bopcional\b", r"\bfacoltativ[oa]\b", r"\boptione(?:e)?l\b", r"\bniet verplicht\b", r"\bnot required\b", r"\bif (?:any|applicable)\b")
A_MARK = re.compile(rf"\W*(?:{MUST}|{OPTIONAL.pattern})?\W*", re.I)         # a text that is nothing but such a mark: "*", "(optional)"
ALL_OF_THEM = any_of(r"\ball (?:the )?(?:fields|questions|boxes) (?:below |here )?(?:are|must)\b(?! optional)", r"\balle (?:felder|angaben) (?:sind|müssen)\b(?! (?:optional|freiwillig))", r"\btous les champs sont (?:obligatoires|requis)", r"\btodos los campos son (?:obligatorios|requeridos)",
                     r"\btutti i campi sono obbligatori", r"\btodos os campos são obrigatórios", r"\balle velden zijn verplicht")
# What a page says about one box, in red and without a mark for it. Rules that always stand there ("must be 8 characters") are not in it.
EMPTY_SAID = any_of(r"\b(?:is|are) (?:a )?(?:required|mandatory|missing)\b", r"\bcan(?:'t|not) be (?:blank|empty)\b", r"\bmust not be (?:blank|empty)\b", r"^please (?:enter|fill|select|choose|provide|specify|complete|tick|check|pick|add)\b(?!.*\bvalid\b)", r"^required[.!]?$",
                    r"\bpflichtfeld\b", r"\bist erforderlich\b", r"\bdarf nicht leer\b", r"^bitte\b(?!.*\b(?:gültig|korrekt|richtig)).*\b(?:eingeben|ein|aus|auswählen|wählen|ausfüllen|an)[.!]?$", r"\best (?:obligatoire|requise?)\b", r"^veuillez (?!.*\bvalid)", r"\bes (?:obligatorio|obligatoria|requerido|requerida)\b",
                    r"\bno puede (?:estar vacío|quedar vacío)", r"\bè (?:obbligatori[oa]|richiest[oa])\b", r"\bé obrigatóri[oa]\b", r"\bis (?:een )?verplicht")
WRONG_SAID = any_of(r"\b(?:please )?(?:enter|provide|use|type) an? (?:valid|correct|real)\b", r"\b(?:is|are|looks|seems) (?:not (?:a )?(?:valid|correct|right)|invalid|incorrect|too (?:short|long|weak|big|small))\b", r"^(?:invalid|incorrect|wrong)\b", r"\bisn't (?:valid|right|a valid)", r"\b(?:do|does|did)(?:n't| not) match\b",
                    r"\b(?:is|are|has) already (?:been )?(?:taken|used|registered|in use)\b", r"\balready (?:exists|in use|taken)\b", r"\bdoes(?:n't| not) (?:look|seem|exist)\b", r"\bmust (?:include|be in the (?:past|future))\b", r"\bungültig", r"\bbitte\b.*\b(?:gültige[nrs]?|korrekte[nrs]?|richtige[nrs]?)\b", r"\bstimm(?:t|en) nicht\b", r"\b(?:ist|sind) (?:bereits|schon) vergeben",
                    r"\bnicht (?:gültig|korrekt)\b", r"\b(?:est|sont) (?:invalides?|incorrecte?s?)\b", r"\bn'est pas valide\b", r"\bne correspondent pas\b", r"\bveuillez .*\bvalid", r"\bdéjà (?:utilisée?|prise?)\b", r"\bno (?:es|son) (?:válid|correct)", r"\bno coinciden\b", r"\b(?:introduce|introduzca|ingresa|ingrese) una? .*válid", r"\bya está en uso\b",
                    r"\bnon (?:è|sono) (?:valid|corrett)", r"\bnon (?:valid[oa]|corrispondono|coincidono)\b", r"\binserisci un.*valid", r"\bgià (?:in uso|registrat)", r"\binválid[oa]\b", r"\bnão (?:é válid|coincidem|correspondem)", r"\bjá está em uso", r"\bongeldig", r"\bkomen niet overeen\b", r"\bis al in gebruik")
FAILED_SAID = any_of(r"\bsomething went wrong\b", r"\b(?:was|were|been) (?:declined|rejected)\b", r"\b(?:could|can|was|were)(?: ?not|n't) (?:be )?(?:sent|submitted|saved|processed|submit|send|save|process)\b", r"\bsession (?:has )?(?:expired|timed out)\b", r"\bfehler (?:ist )?aufgetreten\b", r"\bune erreur\b.*\bproduite\b", r"\bha ocurrido un error\b",
                     r"\bsi è verificato un errore\b", r"\bocorreu um erro\b", r"\ber is iets misgegaan\b")
A_NO = re.compile(r"^\W*(?:errors?|fehler|erreur|error|errore|erro|fout)\s*:\s*", re.I)
SUMMARY = any_of(r"\bthere (?:is|are|was|were) (?:a |an |\d+ |some )?(?:problems?|errors?|mistakes?)\b", r"\b(?:fix|correct|check) the (?:following|errors?|fields?|problems?)\b", r"\bbitte (?:korrigieren|prüfen|überprüfen)\b", r"\bfehler (?:im|in|bei)\b", r"\b(?:corriger|corrige|corrija|correggi|corrigir|corrigeer)\b", r"\b\d+ (?:errors?|problems?|fehler|erreurs?|errores|errori|erros|fouten)\b")
SEARCH = any_of(r"^(?:search|find|suche[n]?|rechercher?|buscar?|cerca|pesquisar?|zoeken?|filter)\b", r"\bsearch (?:for|the|this|by)\b")
EXTRA = any_of(r"\b(?:coupon|voucher|promo\w*|discount|gift|gutschein\w*|rabatt\w*|aktions)\s*-?(?:code|card|number)?\b|\bcode promo\b|\bcupón\b|\bcodice sconto\b|\bcupom\b|\bkortings?code\b")        # nobody has to have one
SEND = re.compile(r"(?:(?:yes|now|jetzt|zahlungspflichtig|kostenpflichtig|je|jetzt kostenlos)[, ]+)?(?:submit|send|continue|next|save|create|sign ?up|register|join|place|pay|buy|book|order|check ?out|confirm|complete|finish|apply|request|proceed|log ?in|sign ?in|subscribe|get (?:a|my|your|started)|done|review|publish|post|update|start|reserve|donate|enrol|"
                  r"absenden|abschicken|senden|weiter|speichern|registrieren|konto|bestellen|kaufen|anmelden|buchen|bestätigen|anfrag|fertig|bezahlen|erstellen|abonnieren|envoyer|continuer|suivant|valider|s'inscrire|m'inscris|inscription|créer|enregistrer|payer|commander|réserver|confirmer|se connecter|"
                  r"enviar|continuar|siguiente|guardar|registr\w+|crear|pagar|comprar|reservar|confirmar|iniciar|entrar|invia|continua|avanti|salva\w*|crea|paga|acquista|prenota|conferma|iscriviti|accedi|seguinte|próximo|criar|cadastr\w+|avançar|finalizar|"
                  r"verzenden|versturen|verstuur|verder|volgende|opslaan|registreren|account aanmaken|betalen|boeken|bevestigen|inloggen|afrekenen)\b"
                  r"(?!.*\b(?:with (?:google|apple|facebook|microsoft|github|email|e-mail|x)|without|mit google|mit apple|avec google|con google|month|week|year|slide|page|image|photo|coupon|code|voucher|card|address|filters?|search|link|draft|for later|month's|monat|mois)\b)", re.I)
CONSENT = any_of(r"\bi(?:'ve| have)? (?:have )?(?:agree|accept|consent|acknowledge|confirm|read|certify|declare|understand)\b", r"\bby (?:ticking|checking)\b", r"\b(?:accept|agree to) (?:the|our|all)\b.*\b(?:terms|conditions|policy)", r"\b(?:terms|conditions)\b.*\b(?:accept|agree|read)", r"^(?:the )?terms (?:and|&|of)\b",
                 r"\b(?:agb|datenschutz\w*|nutzungsbedingungen|widerruf\w*)\b", r"\b(?:stimme|akzeptiere|bestätige|erkläre)\b", r"\bj'(?:accepte|ai lu|atteste)\b", r"\b(?:acepto|he leído|declaro|confirmo)\b", r"\b(?:accetto|ho letto|dichiaro|acconsento)\b", r"\b(?:aceito|li e|concordo)\b", r"\bik (?:ga akkoord|accepteer|heb .* gelezen|bevestig)\b")
WISH = any_of(r"\bnewsletter\b|\boffers?\b|\bmarketing\b|\bnews\b|\bpromotion|\bupdates\b|\btips\b|\bkeep me\b|\bremember\b|\bangebote\b|\bwerbung\b|\binfolettre\b|\boffres\b|\bnovedades\b|\bofertas\b|\bofferte\b|\bnovità\b|\bnovidades\b|\baanbiedingen\b|\bnieuwsbrief\b|\bboletín\b")           # these are free to leave
CHOOSE = re.compile(r"\W*(?:(?:please |bitte |veuillez |por favor |per favore |maak )?(?:select|choose|pick|wählen|auswählen|auswahl|wähle|choisir|choisissez|choisis|sélectionne[rz]|seleccion[ae]r?|selecciona|selecione|selecionar|elige|elija|elegir|escolh[ae]r?|scegli|scegliere|seleziona(?:re)?|kies|selecteer|(?:een )?keuze|nothing selected|none selected|no selection|not selected)\b"
                    r"(?:(?: sie| un| una| une| uma| an?| one| your| the| from| eine[nr]?| de| een| uw| je| votre| su| il| la| le)\b.*| \w+| option)?)?\W*", re.I)
NO_FILE = any_of(r"\bno file (?:chosen|selected)\b", r"\bkeine (?:datei )?ausgewählt\b", r"\baucun fichier (?:choisi|sélectionné|n'a été sélectionné)\b", r"\b(?:ningún archivo seleccionado|sin archivos seleccionados)\b", r"\bnessun file (?:selezionato|scelto)\b", r"\bnenhum (?:arquivo|ficheiro)", r"\bgeen bestand (?:gekozen|geselecteerd)\b")
STEP = re.compile(r"\b(?:step|schritt|étape|etape|paso|passo|passaggio|stap)\s+(\d{1,2})\s*(?:of|out of|von|sur|de|di|van|/)\s*(\d{1,2})\b", re.I)
RULE = any_of(r"\b(?:at least|minimum(?: of)?|min\.?|mindestens|au moins|al menos|mínimo|almeno|pelo menos|minstens|minimaal|between|zwischen|entre)\b.{0,12}(?:\d+|one|eight|ten|twelve|an?|ein\w*|un[ae]?|uma?|één)\b", r"^(?:one|an?|1|contains?|includes?|ein\w*|un[ae]?|uma?|een)\b.{0,30}\b(?:number|digit|letter|character|symbol|zahl|ziffer|\w*buchstabe\w*|sonderzeichen|zeichen|chiffre|majuscule|minuscule|número|letra|mayúscula|minúscula|carácter|cifra|lettera|numero|maiuscol\w|minuscol\w|maiúscula|cijfer|hoofdletter|teken)\b",
               r"\b(?:upper|lower)[- ]?case\b", r"\b\d+\+? (?:characters|zeichen|caractères|caracteres|caratteri|tekens)\b")
MET = re.compile(r"^\W*[\u2713\u2714\u2705\u2611]|^\W*(?:met|passed|fulfilled|satisfied|valid|done|ok|check(?:ed|mark)?|erfüllt|rempli|respecté|cumplido|cumple|soddisfatto|cumprido|voldaan)\b\W*(?=:|$)|\((?:met|passed|erfüllt)\)$", re.I)
UNMET = re.compile(r"^\W*[\u2717\u2718\u2715\u2716\u274c\u2610\u25cb\u00d7]|^\W*(?:not (?:yet )?(?:met|passed|fulfilled|satisfied|valid)|unmet|missing|failed|invalid|cross|nicht erfüllt|non (?:rempli|respecté|soddisfatto)|no (?:cumplido|cumple)|não cumprido|niet voldaan)\b\W*(?=:|$)|\((?:not met|nicht erfüllt)\)$", re.I)
SIGNS = " \u2713\u2714\u2705\u2611\u2717\u2718\u2715\u2716\u274c\u2610\u25cb\u00d7\u2022-.("
EMAIL = re.compile(r"(?!.*\b(?:or|oder|ou|o|of|user ?name|benutzername|subject|text|message|emails|e-mails)\b)(?:.*\W)?(?:e-?mail(?:[ -]?(?:address|adresse?|adres))?|courriel|correo(?: electrónico)?)\b", re.I)
PATTERN = re.compile(r"(?<![\w])(d{1,2}|m{1,2}|y{2,4}|t{1,2}|j{2,4}|a{2,4}|g{1,2})([./ -])(d{1,2}|m{1,2}|t{1,2}|j{1,2}|g{1,2})\2(d{1,2}|y{2,4}|j{2,4}|t{1,2}|a{2,4})(?!\w)", re.I)           # DD/MM/YYYY, TT.MM.JJJJ, JJ/MM/AAAA, GG/MM/AAAA
UNIT = dict(d="d", t="d", g="d", m="m", y="y", a="y")
PARTS = re.compile(r"\W*(?:day|month|year|tag|monat|jahr|jour|mois|ann[ée]e|d[ií]a|mes|año|giorno|mese|anno|ano|dag|maand|jaar|dd|mm|yy(?:yy)?|tt|jj(?:jj)?)\W*", re.I)          # what a list for a part of a date says while nothing is chosen
SECRETS = any_of(r"pass(?:word|code|wort|phrase)", r"kennwort", r"mot de passe", r"contrase[ñn]a", r"\bsenha\b", r"wachtwoord", r"\b(?:pin|tan|otp|cvv2?|cvc2?|cid|iban|ssn)\b", r"\bcode\b", r"\bcód(?:igo)?\b", r"\bcodice\b", r"sicherheitscode|prüf(?:nummer|ziffer)|einmalcode|bestätigungscode|verificatiecode|beveiligingscode",
                  r"\b(?:card|account|security) (?:number|no)\b", r"karten?-?nummer", r"(?:numéro de (?:la )?|n° de )carte", r"(?:número de (?:la )?)tarjeta", r"número do cartão", r"numero (?:della )?carta", r"kaartnummer", r"cryptogramme")
LONG = re.compile(r"(?<!\w)\d(?:[ .-]?\d){11,18}(?!\w)")          # as long as the number of a card
TOKEN = re.compile(r"[\"“„'‘«»](?P<said>[^\"“”„'‘’«»]{3,})[\"“”'’«»]|(?<![\w@.])(?:(?=\w*\d)(?=\w*[^\W\d])\w{4,}|\d{3,}(?!\s*(?:char|zeichen|caract|caratt|tek)))(?![\w.]*@)(?!\w)", re.I)
BARE = re.compile(r"(?:^\W*|\b(?:password|passphrase|passwor[dt]|kennwort|mot de passe|contraseña|senha|wachtwoord) )(?P<word>[^\W\d_]\S{3,})(?= (?:is|was|isn't|does|has|ist|est|n'est|es|è|é) )", re.I)            # "correcthorse is too weak"
USUAL = set("this that field value entry input password passwords passphrase passwort kennwort passwörter contraseña senha wachtwoord email e-mail username code name number date address phone form page account card there what your which please diese dieses dieser feld eingabe champ valeur campo valor valore veld waarde".split())
HIDDEN = "(hidden)"
Find = namedtuple("Find", "kind name why row")             # kind: empty, tick, human, wrong
Sheet = namedtuple("Sheet", "finds button grey step free marked likely fields old", defaults=("",))        # free: empty, and not marked in any way; marked: does the page say anywhere what it needs; likely: only the others are marked as optional; old: a message that fits no empty box, and may be left from before


# ---- places ---------------------------------------------------------------------------
def on_line(a, b):
    """Do these two stand on one line?"""
    return min(a[3], b[3]) - max(a[1], b[1]) > .5 * min(a[3] - a[1], b[3] - b[1])


over = lambda a, b: min(a[2], b[2]) - max(a[0], b[0]) > 0
touches = lambda a, b: over(a, b) and min(a[3], b[3]) - max(a[1], b[1]) > 2


def ready(rows, left=None, right=None):
    """The rows of the whole page without what nobody sees: boxes beside the page, which are traps for robots, and words that are there twice.
    A tick box that the page draws by itself is often only a dot in the code, and stays."""
    out = []
    for n, r in enumerate(rows):
        x0, y0, x1, y1 = r["at"]
        if r["role"] == "Text" and (x1 - x0 < 3 or y1 - y0 < 3) and n + 1 < len(rows) and rows[n + 1]["role"] == "Text" and (UNMET.search(flat(r["label"])) or MET.search(flat(r["label"]))):
            x0, y0 = rows[n + 1]["at"][:2]; x1, y1 = x0 + 3, y0 + 3          # "Not met:" in front of a rule is often only there for a screen reader, and has no size
            r = dict(r, at=(x0, y0, x1, y1))
        if r.get("win") or left is not None and x1 <= left or right is not None and x0 >= right:
            continue
        if r["role"] in ("CheckBox", "RadioButton") and (x1 - x0 < 3 or y1 - y0 < 3) and r["label"]:
            r = dict(r, at=(x0, y0, x0 + 3, y0 + 3))
        out.append(r)
    sets = [r["at"] for r in out if r["role"] == "Group" and sum(x["role"] == "RadioButton" and pages.inside(x["at"], r["at"]) for x in out) > 1]
    if sets:                                    # tidy leaves the groups out, and they say which choices belong together
        size = lambda b: (b[2] - b[0]) * (b[3] - b[1])
        out = [dict(r, set=min((s for s in sets if pages.inside(r["at"], s)), key=size, default=None)) if r["role"] == "RadioButton" else r for r in out]
    kept = []
    for r in pages.tidy(out):
        if not (r["role"] == "Text" and kept and kept[-1]["role"] == "Text" and kept[-1]["label"] == r["label"] and touches(kept[-1]["at"], r["at"])):
            kept.append(r)
    return kept


def discreet(rows):
    """The rows without his passwords, codes and card numbers in the words of the page: some repeat them, "4711 is not a valid code".
    What stands in a password box cannot be read, so with one that is filled in all that looks like one goes out of the messages."""
    edits = [r for r in rows if r["role"] in BOXES]
    value = lambda r: flat(r.get("value"))
    of_secret = lambda n: SECRETS.search(rows[n]["label"] + " " + flat(rows[n].get("note"))) or handover.CARD.search(rows[n]["label"]) or handover.CODE.search(rows[n]["label"]) or SECRETS.search(captions(rows, n)[0])
    secret = {value(r) for n, r in enumerate(rows) if r["role"] in BOXES and value(r) and of_secret(n)}
    secret.add("".join(value(r) for r in edits if len(value(r)) == 1))           # one box for each digit
    secret |= {re.sub(r"\D", "", x)[-4:] for x in secret if LONG.fullmatch(x)}
    secret = {x for x in secret if len(x) > 2 and not nothing_in(x)}
    known = re.compile("|".join(r"(?<!\w)" + r"[\s.-]*".join(re.escape(c) for c in re.sub(r"[\s-]", "", x) or x) + r"(?!\w)" for x in sorted(secret, key=len, reverse=True)), re.I) if secret else None
    typed = any(r.get("is_password") and r.get("filled") for r in rows)
    plain = {fold(x) for r in edits for x in (r["label"], bare_name(r["label"]), "" if value(r) in secret else value(r)) if x} if typed else ()
    words_ = USUAL | {x for name in plain for x in name.split()}

    def clear(text):
        out = LONG.sub(HIDDEN, known.sub(HIDDEN, text) if known else text)
        if typed and (said(out) or A_NO.match(out + " ") or UNMET.search(out)):
            out = TOKEN.sub(lambda m: m[0] if fold(m["said"] or m[0]) in plain else HIDDEN, out)
            out = BARE.sub(lambda m: m[0] if m["word"].startswith("hidden)") or fold(m["word"]) in plain or {m["word"].casefold(), fold(m["word"])} & words_ else m[0][:m.start("word") - m.start()] + HIDDEN, out)
        return out
    return [dict(r, label=clear(r["label"]), **(dict(note=clear(r["note"])) if r.get("note") else {})) for r in rows]


# ---- one box ----------------------------------------------------------------------------
def bare_name(text):
    """The name without the star, the word "required" and the colon."""
    text = re.sub(rf"[(\[]\s*(?:{MUST}|[^()\[\]]*(?:{OPTIONAL.pattern})[^()\[\]]*)\s*[)\]]", "", flat(text), flags=re.I)
    return text.strip(" *:?\u2022-")


QUOTES = str.maketrans(dict.fromkeys("\"\u201c\u201d\u201e", "'"))


def short(text, most=60):
    text = words.shown(flat(text)).translate(QUOTES).rstrip(" .")         # the quotation marks around it are ours, and nothing in it can close them
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0].rstrip(" ,;:") + "..."


def captions(rows, n, box=None):
    """The words that stand before a box as its name, beside it or above it, and the marks behind them."""
    at, texts, room = box or rows[n]["at"], [], 34
    for i in range(n - 1, max(-1, n - 9), -1):
        r = rows[i]
        if r["role"] in FIELDS and not touches(r["at"], at):
            if on_line(r["at"], at) or r["at"][3] <= at[1] + 2:         # the words before that are the name of that one
                break
            continue
        b = r["at"]
        if r["role"] == "Text" and complains(rows, i):
            room += (b[3] - b[1] + 12) * (b[3] <= at[1] + 6)        # a message between the name and the box moves them apart
            continue
        if r["role"] != "Text" or len(r["label"]) > 120:
            continue
        if on_line(b, at) and b[2] <= at[0] + 6 and at[0] - b[2] < 260 or b[3] <= at[1] + 6 and at[1] - b[3] < room and over(b, at):
            texts.append((i, r))
    if not texts:
        return "", ""
    names = [(i, r) for i, r in texts if not A_MARK.fullmatch(r["label"]) and re.search(r"[^\W\d_]", r["label"])]
    marks = " ".join(r["label"] for _, r in texts if A_MARK.fullmatch(r["label"]))
    return (names[0][1]["label"] if names else ""), marks


def said(text):
    """Is this a message about a mistake? Gives its kind: empty, wrong, failed."""
    text = flat(text)
    if not text or len(text) > 200:
        return ""
    return "wrong" if WRONG_SAID.search(text) else "empty" if EMPTY_SAID.search(text) and not re.fullmatch(rf"\W*{MUST}\W*", text, re.I) and not re.match(r"\W*\*", text) and not ALL_OF_THEM.search(text) and not re.search(r"\b(?:fields|felder|champs|campos|campi|velden)\b", text, re.I) else \
        "failed" if FAILED_SAID.search(text) else ""


def complains(rows, n):
    """Is this text a message about a mistake: by its words, or because "Error:" stands before it?"""
    text = flat(rows[n]["label"]) + " "
    return bool(said(text) or A_NO.match(text) or n > 0 and rows[n - 1]["role"] == "Text" and A_NO.fullmatch(flat(rows[n - 1]["label"]) + " ") and on_line(rows[n - 1]["at"], rows[n]["at"]))


def nothing_in(text):
    """Only what a mask leaves there: "__/__/____", "dd/mm/yyyy", "+49"."""
    text = flat(text)
    return not re.search(r"[^\W_]", text) or bool(PATTERN.fullmatch(text)) or bool(re.fullmatch(r"\(?\+\d{1,3}\)?", text))


class Box:
    """One thing to fill in: a box, a list, a tick, or a group of which one is to be chosen."""

    def __init__(self, rows, n, group=()):
        r = self.row = rows[n]
        self.n, self.last, self.group, self.kind, self.says, self.marked_wrong = n, n, group, r["role"], [], any(x.get("wrong") for x in group or (r,))
        if group:
            self.at = tuple(f(x["at"][i] for x in group) for i, f in enumerate((min, min, max, max)))
        else:
            self.at = r["at"]
        caption, marks = captions(rows, n, self.at if group else None)
        label, note = flat("" if group else r["label"]), flat(r.get("note"))
        same = fold(bare_name(caption)) and (fold(bare_name(caption)) == fold(bare_name(label)) or not label)
        example = bool(label) and (not re.search(r"[^\W\d_]{2}", label) or re.search(r"@|\.\.\.|\u2026|^(?:e\.?g|z\. ?B|p\. ?ex|z\.B)\b|\d{3}", label) or bool(PATTERN.search(label)))        # the grey words in the box stand in for a name
        if self.kind not in ("CheckBox",) and caption and (not label or example):
            label, same = caption, True
        elif self.kind == "CheckBox" and not label:
            label = next((x["label"] for x in rows[n + 1:n + 3] if x["role"] == "Text" and on_line(x["at"], r["at"])), "")
        self.name = bare_name(label) or re.sub(r"(?<=[a-z])(?=[A-Z])|[_-]+", " ", r.get("hint") or "").strip()[:40] or ("a choice" if group else "a box without a name")
        whole = " ".join([label] + ([caption, marks] if same else []))
        self.optional = bool(OPTIONAL.search(whole) or OPTIONAL.fullmatch(note.strip(" ()")) or EXTRA.search(label))
        self.must = not self.optional and bool(r.get("required") or any(x.get("required") for x in group) or NEEDED.search(label) or same and (NEEDED.search(caption) or marks and NEEDED.search(marks)))
        self.note = "" if note == label else note
        self.filled = self.full(rows, note)

    def full(self, rows, note):
        r = self.row
        if self.group:
            return any(x.get("selected") for x in self.group)
        if self.kind == "CheckBox":
            return bool(r.get("selected"))
        if self.kind == "Button":
            return False                        # a file to choose, and it says that there is none
        if r.get("is_password"):
            return bool(r.get("filled"))
        value = flat(r.get("value"))
        if self.kind == "ComboBox":
            shown = value or next((x["label"] for x in rows[max(0, self.n - 4):self.n + 5] if x["role"] == "Text" and touches(x["at"], self.at) and fold(bare_name(x["label"])) != fold(self.name)), "")        # some draw what was chosen over an empty box
            return bool(shown) and not CHOOSE.fullmatch(shown) and not PARTS.fullmatch(shown) and fold(shown) not in ("", fold(self.name), fold(note))
        return bool(value) and not nothing_in(value) and not (r.get("plain") and fold(value) in (fold(note), fold(self.name)))

    def odd(self, hints=""):
        """What can be seen to be wrong with what stands in it. Only what no page would take."""
        r, value = self.row, flat(self.row.get("value"))
        if self.kind != "Edit" or r.get("is_password") or handover.CARD.search(self.name) or handover.CODE.search(self.name):
            return ""
        if EMAIL.match(self.name) and not re.search(r"[,;]|\s\S+@", value):
            if "@" not in value:
                return "there is no @ in it"
            if not re.search(r"\S@[^\s@.]+(?:\.[^\s@.]+)+$", value):
                return "the part behind the @ is not complete"
            return ""
        m = next((m for x in (r.get("note"), self.row["label"], hints) if x for m in [PATTERN.search(flat(x))] if m), None)
        got = re.fullmatch(r"(\d{1,4})([./ -])(\d{1,2})\2(\d{1,4})", value)
        if m and got:
            order = "".join(UNIT.get(x[0], "") if x[0] != "j" else "d" if n == 0 and re.search("a{2}", m[0], re.I) else "y" for n, x in enumerate(p.casefold() for p in (m[1], m[3], m[4])))
            parts = dict(zip(order, (got[1], got[3], got[4])))
            if len(parts) == 3 and (len(parts["y"]) == 3 or len(parts["d"]) > 2 or len(parts["m"]) > 2 or int(parts["m"]) > 12 or int(parts["d"]) > 31 or "yyyy" in re.sub("[aj]", "y", m[0].casefold()) and len(parts["y"]) < 4):
                return f"it should look like {m[0]}"
        return ""


def groups(rows):
    """Everything there is to fill in, in the order of the page. Buttons to choose one from are one thing. Where two such groups follow each other a text that asks for something parts them."""
    out, run = [], []

    def close():
        if run:
            out.append(Box(rows, run[0], [rows[i] for i in run]))
            run.clear()
    for n, r in enumerate(rows):
        if r["role"] == "RadioButton":
            if run and r.get("set") != rows[run[-1]].get("set") or run and any(rows[i]["role"] == "Text" and rows[i]["at"][3] <= r["at"][1] + 6 and rows[i]["at"][1] >= rows[run[-1]]["at"][3] - 4 and
                           (NEEDED.search(rows[i]["label"]) or OPTIONAL.search(rows[i]["label"]) or rows[i]["label"].rstrip()[-1:] in "?:") for i in range(run[-1] + 1, n)):
                close()
            run.append(n)
            continue
        if r["role"] in FIELDS or r["role"] == "Button" and SEND.match(flat(r["label"])):
            close()
        if r["role"] in FIELDS and r.get("enabled") is not False and not pages.Page.his(dict(r, is_password=False)):
            if r["role"] == "Spinner" and any(x["role"] == "Edit" and pages.inside(r["at"], x["at"]) for x in rows[max(0, n - 6):n]):
                continue                        # the day, month and year of one box
            if r["role"] in ("Edit", "ComboBox") and (SEARCH.search(bare_name(r["label"])) or SEARCH.search(flat(r.get("note")))):
                continue
            out.append(Box(rows, n))
        elif r["role"] == "Button" and NO_FILE.search(r["label"]):
            out.append(Box(rows[:n] + [dict(r, label=NO_FILE.sub("", r["label"]).strip(" :"))] + rows[n + 1:], n))
    close()
    return [b for b in out if not (b.group and all(x.get("enabled") is False for x in b.group))]


# ---- which form, and what is wrong in it ----------------------------------------------------
def forms(rows, boxes):
    """The page cut into its forms: each goes up to the button that sends it. [(boxes, the button or None)]"""
    out, here = [], []
    ends = [(n, r) for n, r in enumerate(rows) if r["role"] == "Button" and SEND.match(flat(r["label"]))]
    marks = sorted([(b.n, 0, b) for b in boxes] + [(n, 1, r) for n, r in ends], key=lambda x: x[:2])
    for n, end, x in marks:
        if not end:
            here.append(x)
        elif here:
            out.append((here, x, n))
            here = []
        elif out and x.get("enabled") is False and out[-1][1].get("enabled") is not False and n - out[-1][2] < 8:
            out[-1] = (out[-1][0], x, n)        # "Save for later" and then the grey one: that is what he waits for
    if here:
        last = max(b.n for b in here)
        near = next(((n, r) for n, r in enumerate(rows[last + 1:last + 12], last + 1) if r["role"] == "Button" and r.get("enabled") is False), (len(rows), None))
        out.append((here, near[1], near[0]))
    return out


def message_of(rows, boxes, start, end):
    """Give each message on the page to the box it is about: the one it names, the one it hangs under or stands beside, or the one it comes right before. What belongs to none is given back."""
    loose = []
    for n in range(start, end):
        r = rows[n]
        text = flat(r["label"])
        if r["role"] != "Text" or A_NO.fullmatch(text + " "):
            continue
        kind, text = said(text), A_NO.sub("", text)
        if not complains(rows, n) or not text:
            continue
        kind, at, best = kind or "wrong", r["at"], None
        for b in boxes if kind != "failed" else ():         # "your card was declined" is about all of it
            if b.kind == "CheckBox" and not (CONSENT.search(b.name) or b.must):
                continue
            under, beside, before = at[1] - b.at[3], at[0] - b.at[2], b.at[1] - at[3]
            far = under if over(at, b.at) and -6 <= under < 42 else 12 + beside / 10 if -4 <= beside < 320 and on_line(at, b.at) else None
            if over(at, b.at) and -6 <= before < 60 and b.n > n:            # between the name and the box
                names = [i for i in range(max(0, n - 6), n) if rows[i]["role"] == "Text" and fold(bare_name(rows[i]["label"])) and fold(bare_name(rows[i]["label"])) == fold(b.name)]
                if names and not any(names[-1] < o.n < n for o in boxes):
                    far = -1
            if far is not None and (best is None or far < best[0]):
                best = far, b
        named = [b for b in boxes if len(fold(b.name)) > 2 and re.search(rf"\b{re.escape(fold(b.name))}\b", fold(text))]
        if best is None and len(named) == 1:
            best = 0, named[0]
        if best and best[1].filled and not best[1].marked_wrong:           # day, month and year have one message, and only one of them is marked
            best = 0, next((b for b in boxes if b.marked_wrong and on_line(b.at, best[1].at) and over(at, (best[1].at[0], 0, b.at[2], 0)) and not b.says), best[1])
        if best:
            best[1].says.append((kind, text))
        else:
            loose.append((n, kind, text))
    return loose


MARK = re.compile(r"^(?:(?:not |un)?met|(?:nicht )?erfüllt|(?:not )?(?:passed|fulfilled|satisfied)|missing|failed)\s*:\s*", re.I)


def rules_left(rows, box):
    """The rules listed under a password: (those that are not met yet, is it shown at all which are). The password itself is not looked at."""
    found = []
    for n in range(box.n + 1, min(len(rows), box.n + 40)):
        r = rows[n]
        if r["role"] in BOXES or r["role"] == "Button" and SEND.match(flat(r["label"])):
            if found:
                break
            continue
        if r["role"] not in ("Text", "ListItem", "CheckBox", "Image") or len(r["label"]) > 90:
            continue
        text = flat(r["label"])
        rule = MARK.sub("", text).strip(SIGNS)       # Chrome tells Windows of a hidden mark and its rule as one: "Not met:One capital letter"
        if not RULE.search(rule) and not re.match(r"[\u2717\u2718\u2716\u274c]\s*\w", text) or said(text) == "empty":
            continue
        by = [flat(rows[i]["label"]) for i in (n - 1, n + 1) if 0 <= i < len(rows) and rows[i]["role"] in ("Text", "Image") and on_line(rows[i]["at"], r["at"]) and not RULE.search(rows[i]["label"])]
        state = r["selected"] if r["role"] == "CheckBox" else None
        for x in [text] + by[:1]:
            state = state if state is not None else False if UNMET.search(x) else True if MET.search(x) else None
        found.append((rule, state))
    shown = any(s is not None for _, s in found)
    return [t for t, s in found if s is False or shown and s is None and not any(x is False for _, x in found)], shown


def look_over(rows, shown=None):
    """What keeps this form from going through. rows: those of the whole page, see ready(). shown: the part of the screen the page has. Nothing if there is no form."""
    if sum(r["role"] in FIELDS for r in rows) > 1000:           # each message is held against each box, and a page can have any number of both
        raise Trouble("this page has too many boxes for me to look through")
    rows = discreet(words.readable(rows))
    boxes = groups(rows)
    some = forms(rows, boxes)
    if not some:
        return None
    starts = [0] + [end + 1 for _, _, end in some[:-1]]
    loose = {}
    for (own, button, end), start in zip(some, starts):
        loose[end] = message_of(rows, own, start, min(len(rows), end + 6))
    visible = lambda b: shown is None or pages.inside(b.at, shown)
    has = lambda own, button: any(b.row.get("focused") or any(x.get("focused") for x in b.group) for b in own) or bool(button and button.get("focused"))
    marks = lambda own: any(b.says or b.marked_wrong and b.filled for b in own)
    own, button, end = max(some, key=lambda f: (has(f[0], f[1]), marks(f[0]), any(map(visible, f[0])), bool(f[1]) and f[1].get("enabled") is False, len(f[0])))
    start = starts[[f[2] for f in some].index(end)]
    around = rows[start:min(len(rows), end + 8)]
    words_there = [flat(r["label"]) for r in around if r["role"] == "Text"]
    # a list of mistakes on top, whose lines lead to the boxes
    top = next((n for n in range(start, end) if rows[n]["role"] == "Text" and SUMMARY.search(rows[n]["label"])), None)
    for r in rows[top + 1:top + 25] if top is not None else ():
        to = str(r.get("value") or "").partition("#")[2]
        b = r["role"] == "Hyperlink" and to and next((b for b in own if to in (b.row.get("hint"), *(x.get("hint") for x in b.group))), None)
        if b and not b.says and not any(fold(t) == fold(r["label"]) for o in own for _, t in o.says):
            b.says.append((said(r["label"]) or "wrong", flat(r["label"])))
    everything = any(ALL_OF_THEM.search(x) for x in words_there)
    asks = [b for b in own if b.kind != "CheckBox"]
    likely = not everything and any(b.optional for b in asks if not EXTRA.search(b.name)) and not any(b.must for b in asks)
    grey, finds, free = bool(button) and button.get("enabled") is False, [], []
    for b in own:
        if b.kind == "CheckBox":
            if not b.filled and not b.optional and (b.must or b.marked_wrong or CONSENT.search(b.name) and not WISH.search(b.name)):
                finds.append((b.n, Find("tick", b.name, "", b.row)))
            continue
        # a message can be left from before he filled it in. Then only the mark of the page keeps it alive
        says = [(k, t) for k, t in b.says if k != "empty" or not b.filled or b.marked_wrong]
        if not b.filled:
            if b.must or b.says or b.marked_wrong or (everything or likely) and not b.optional:
                finds.append((b.n, Find("empty", b.name, next((t for k, t in says if k == "wrong" and not over_empty(t)), ""), b.row)))
            elif not b.optional:
                free.append(b.name)
            continue
        i = own.index(b)
        hints = " ".join(r["label"] for r in rows[own[i - 1].n + 1 if i else start:b.n + 3] if r["role"] == "Text" and touches((b.at[0], b.at[1] - 60, b.at[2], b.at[3] + 24), r["at"]))
        left = rules_left(rows, b)[0] if b.row.get("is_password") and not re.search(r"\b(?:current|old|aktuelles|altes|actuel|actual|attuale|atual|huidig|confirm|repeat|again|bestätigen|wiederholen)\b", b.name, re.I) else []
        note = b.note if b.marked_wrong and (said(A_NO.sub("", b.note)) or re.search(r"\bmust\b", b.note)) else ""
        why = "still needs " + names_of([f'"{short(x, 50)}"' for x in left], 4) if left else f'"{short(says[0][1], 90)}"' if says else f'"{short(A_NO.sub("", note), 90)}"' if note else b.odd(hints)
        if why or b.marked_wrong:
            if says and says[0][0] == "empty" and not left:         # the page looks again only when it is sent
                why += " is still shown, although something stands in it now"
            finds.append((b.n, Find("wrong", b.name, why or "the page marks it as wrong and does not say why", b.row)))
    for n in range(start, min(len(rows), end + 8)):
        r = rows[n]
        if r["role"] in ("CheckBox", "Button") and not r.get("selected") and overlay.HUMAN.search(r["label"]) or r["role"] == "Edit" and overlay.LETTERS.search(r["label"]) and not r.get("value"):
            finds.append((n, Find("human", short(r["label"]), "", r)))
            break
    general = [t for n, k, t in loose[end] if not (top is not None and n < top + 25 and k != "failed") and k != "empty"]
    step = next((tuple(map(int, m.groups())) for r in rows[:end + 8] if r["role"] == "Text" for m in [STEP.search(r["label"])] if m and int(m[1]) <= int(m[2])), None)
    if not finds and not grey and not general and (len(own) < 2 or not button) and not any(b.must for b in own):
        return None                             # one box somewhere on the page is no form
    finds = [f for _, f in sorted(finds, key=lambda x: x[0])]
    finds += [Find("said", "", f'"{short(t, 110)}"', None) for t in general[:1]]
    old = [t for b in own if b.filled for _, t in b.says] + [t for n, k, t in loose[end] if n > own[0].n] + ([flat(rows[top]["label"])] if top is not None else []) if not finds else []
    return Sheet(finds, short(button["label"], 40) if button else "", grey, step, free, everything or any(b.must for b in own), likely, len(own), short(old[0], 110) if old else "")


over_empty = lambda text: bool(re.match(r"(?:please )?(?:enter|provide|use|type|select|choose)\b|bitte\b|veuillez\b", text, re.I))         # "enter a valid address" about an empty box says no more than that it is empty


# ---- saying it ------------------------------------------------------------------------------
def names_of(some, most=6):
    some = [f"{x} (twice)" if some.count(x) == 2 else x for x in dict.fromkeys(some)]
    rest = some[most:]
    some = some[:most] + ([f"{len(rest)} more"] if rest else [])
    return some[0] if len(some) == 1 else ", ".join(some[:-1]) + " and " + some[-1]


def about(f):
    """What is wrong with this one."""
    return short(f.name) + ("" if f.why.startswith("still") else ":" if f.why[:1] == '"' else ",") + " " + f.why


def one(f):
    """One of them by itself."""
    return {"empty": f"{short(f.name)} is still empty" + (f": {f.why}" if f.why else ""), "tick": f'"{short(f.name)}" is not ticked. That tick is yours to give', "human": f'"{f.name}" is waiting. That one is yours to do',
            "wrong": about(f), "said": f"The page says: {f.why}"}[f.kind] + "."


def spoken(s, first=False):
    """The answer in one or two sentences."""
    if first and s.finds:
        return one(s.finds[0])
    empty, wrong = [f for f in s.finds if f.kind in ("empty", "tick", "human")], [f for f in s.finds if f.kind == "wrong"]
    out = []
    if empty:
        called = lambda f: short(f.name) if f.kind == "empty" else f'your tick at "{short(f.name, 45)}"' if f.kind == "tick" else f'the check "{short(f.name, 40)}", which is yours to do'
        out.append(("Empty and not marked as optional: " if s.likely and all(f.kind == "empty" for f in empty) else "Still missing: ") + names_of([called(f) for f in empty]) + ".")
    if wrong:
        out.append("Not right yet: " + "; ".join(map(about, wrong[:3])) + (f"; and {names_of([short(f.name) for f in wrong[3:]])}" if wrong[3:] else "") + ".")
    out += [one(f) for f in s.finds if f.kind == "said"]
    if out:
        return re.sub(r"\.{4}", "...", " ".join(out))
    text = "Everything that is marked as required is filled in, and nothing is marked as wrong" if s.marked else "I see no mistake marked here, and the page does not say which boxes it needs"
    if s.old:                                   # it may be left from before, but then nobody can say that all is well
        text = ("Everything that is marked as required is filled in" if s.marked else "I see no box marked as empty") + f', but the page still says: "{s.old}"'
    free = f" Still empty, without any mark: {names_of([short(x) for x in s.free])}." if s.free and (s.grey or not s.marked) else ""
    if s.grey:
        return f'{text}, {"and" if s.old else "but"} "{s.button}" is still grey.' + (free or " The page does not say why.")
    return text + "." + (free or (f" This is step {s.step[0]} of {s.step[1]}." if s.step and s.step[0] < s.step[1] else ""))


def for_planner(s):
    """The same for the planner after a press that did not send the form, also what stands further down than it can see."""
    q = lambda t: '"' + short(t).replace('"', "'") + '"'
    says = dict(empty=lambda f: f"{q(f.name)} is empty", tick=lambda f: f"{q(f.name)} is not ticked, and only he can agree to it", human=lambda f: f"{q(f.name)} is his to do", wrong=lambda f: f"{q(f.name)}: {f.why}")
    lines = [says[f.kind](f) for f in s.finds if f.kind in says]
    return "; ".join(lines[:10]) + (f"; and {len(lines) - 10} more" if len(lines) > 10 else "")


# ---- his words -------------------------------------------------------------------------------
FORM = r"(?:this|the|that|my) (?:\w+ )?(?:form|application form|registration|sign ?up|checkout)"
FILL = r"(?:filled (?:in|out)|filled|complete|completed)"
BUTTON = r"(?:the|this|that) (?:(?:submit|send|continue|next|save|sign up|register|create account|order|pay|checkout|book|blue|big) )?button"
GREY = r"(?:gr[ea]y(?:ed)?(?: out)?|disabled|inactive|not (?:clickable|active|enabled))"
SPOT = r"(?:mistake|error|problem|(?:missing|empty|wrong|red|invalid|required) (?:field|box|one|thing)|field (?:that is|that's) (?:missing|empty|wrong|red))"
SURE = [re.compile(x) for x in (                # these can only be about a form
    rf"(?:what|what's|what is|what else is|which (?:fields?|boxes|box|ones?) (?:is|are)|what fields are|is (?:there )?anything|is something)(?: is)?(?: still| else)*(?: left)? (?:missing|empty|required|wrong|to fill (?:in|out)|not {FILL})(?: (?:in|on|from|with) {FORM})",
    rf"(?:which|what) (?:(?:required|mandatory) )?(?:fields?|boxes) (?:are|is|did i|do i|have i)(?: still)? (?:missing|empty|wrong|required|red|not {FILL}|left(?: empty)?|miss|forget|left out|(?:still )?(?:need|have) to fill (?:in|out))",
    rf"why (?:can't|cannot|can i not|couldn't) i (?:submit|send) {FORM}", rf"why (?:won't|doesn't|does|will|is|isn't) {FORM} (?:not )?(?:submit|submitting|send|sending|go through|going through|work|working|let me (?:submit|send|continue)(?: it)?)",
    rf"(?:is|are|have i|did i|has) (?:everything|all(?: the)?(?: required)?(?: fields| boxes)?|all of it)(?: (?:been|is))? {FILL}(?: in| out)?(?: (?:in|on) {FORM})?", rf"(?:have i|did i) (?:filled|fill) (?:in |out )?(?:everything|all(?: of)?(?: the)?(?: required)?(?: fields| boxes)?)(?: in| out)?(?: (?:in|on) {FORM})?",
    rf"did i (?:miss|forget|skip|leave out)(?: (?:anything|something|any|a|any fields?|a field|any boxes|a box))+ (?:in|on) {FORM}", r"did i (?:miss|forget|skip|leave out) (?:any|a)(?: required)? (?:fields?|box(?:es)?)",
    rf"what (?:do|did) i(?: still| also)? (?:(?:have|need) to fill (?:in|out)|do wrong|miss|forget)(?: (?:in|on|with) {FORM})(?: still)?", r"what do i still (?:have|need) to fill (?:in|out)", rf"what's wrong (?:with|in) {FORM}", rf"check {FORM}(?: for (?:mistakes|errors|me|missing fields))?")]
ABOUT = re.compile(r"\b(?:fill\w*|fields?|box(?:es)?|form|registration|sign ?up|checkout)\b")            # "is everything complete?" can be about an order as well
MAYBE = [re.compile(x) for x in (               # these too, as long as there is a form that has something wrong
    rf"why is {BUTTON}(?: still)? {GREY}", rf"why (?:can't|cannot) i (?:click|press|push) {BUTTON}", r"why (?:can't|cannot) i submit (?:this|it)", r"why (?:won't|doesn't) (?:this|it) (?:submit|go through)", r"why is this (?:field|box) (?:red|marked(?: red| wrong)?)")]
HERE = [re.compile(x) for x in (r"what did i do wrong (?:here|on this page|on the page)", r"(?:what|what's|what is|what else is) (?:is )?(?:still )?missing (?:here|on this page|on the page)")]            # as he said it, because "here" is what makes it a question about the page
GO = re.compile(rf"(?:take me|bring me|go|jump|scroll|get me|show me)(?: back)?(?: down| up)?(?: to)? (?:the )?(?P<which>first|next) {SPOT}(?: (?:in|on) {FORM})?|(?P<b>next) {SPOT}")
Last = namedtuple("Last", "window url id when")


class Formcheck:
    DO, WHOLE = {"formcheck"}, True         # quick() gets his words as they came, because "on this page" matters here
    PROMPT = """
    {"do":"formcheck"}     what is still empty, not ticked or wrong in the web form in front, also further down than you see. Use it when a form does not go through, or he asks what it still needs. It fills in nothing."""
    SHORT = '''formcheck: {"do":"formcheck"} what this form still needs. Fills in nothing.'''

    def __init__(self, host):
        self.host, self.last = host, None

    def quick(self, said, window):
        if not (window is not None and hasattr(window, "tap") and str(window.app).casefold() in reflex.BROWSERS) or len(said) > 110 or reflex.JOINED.search(said.casefold()):
            return None
        whole, text = reflex.START.sub("", " ".join(words.clean(said)) + " ").strip(), reflex.plain(said)
        m = GO.fullmatch(text)
        if m:
            following = "next" in (m["which"], m["b"])
            if m["b"] and not (self.last and self.last.window == window.at["window_id"] and time.time() - self.last.when < 180):
                return None
            return dict(do="formcheck", act="next" if following else "first", loose=True)
        if any(rule.fullmatch(text) or rule.fullmatch(whole) for rule in SURE):
            return dict(do="formcheck") if ABOUT.search(text) else dict(do="formcheck", loose=True)
        if any(rule.fullmatch(text) for rule in MAYBE) or any(rule.fullmatch(re.sub(r" please$", "", whole)) for rule in HERE):
            return dict(do="formcheck", loose=True)
        return None

    def rows(self, page):
        """Everything on the page, also what one has to scroll to, with what the page's code says about each box."""
        if not page.doc:
            page.steady()
        if not page.doc:
            return [], None
        a, out = pages.client(), []
        more = a.wanted.Clone()
        for p in (REQUIRED, HELP, pages.ABOUT, READS):
            more.AddProperty(p)
        d = page.doc.CurrentBoundingRectangle
        rows = pages.rows_of(page.doc.FindAllBuildCache(4, a.kinds, more), pages.Known.of(page.at["window_id"]), True)
        spins = [r for r in rows if r["role"] == "Spinner"]
        for r in rows:
            if r["role"] in FIELDS:
                get = r["el"].GetCachedPropertyValue
                r["required"] = get(REQUIRED) is True or "required=true" in str(get(READS) or "")
                r["note"] = " ".join(dict.fromkeys(flat(x) for x in (get(pages.ABOUT), get(HELP)) if isinstance(x, str) and x))
                if spins and (now := knobs.says(page, r, spins)) is not None:
                    r["value"] = now
            out.append(r)
        return ready(out, d.left, d.right), (d.left, d.top, d.right, d.bottom)

    def sheet(self, page):
        try:
            rows, shown = self.rows(page)
        except (comtypes.COMError, ValueError):
            raise Trouble("the page changed while I read it")
        return look_over(rows, shown) if rows else None, shown

    def lacking(self, window, pressed):
        """For the planner, after a press that did not send a form. Never in the way: nothing if it cannot be told."""
        if not SEND.match(flat(pressed)):
            return ""
        try:
            s = self.sheet(window)[0] if hasattr(window, "tap") else None
            return for_planner(s) if s else ""
        except Exception as e:
            self.host.log("note", text=f"formcheck: {e!r}"[:200])
            return ""

    def serve(self, step, window):
        loose, act = step.get("loose"), str(step.get("act") or "")
        if window is None or not hasattr(window, "tap"):
            raise (Unsure if loose else Trouble)("there is no web page in front")
        self.host.terppilot.check()
        s, shown = self.sheet(window)
        if not s or loose and not s.finds and not s.grey:
            raise (Unsure if loose else Trouble)("I see no form with something missing here" if s else "I see no form on this page")
        there = [f for f in s.finds if f.row]
        f = there[0] if there else None
        if act == "next" and self.last and self.last.window == window.at["window_id"] and self.last.url == window.url:
            at = next((n for n, x in enumerate(there) if x.row["id"] == self.last.id), None)
            if at is not None:
                f = there[(at + 1) % len(there)]
        self.host.terppilot.check()
        lost = f and not self.bring(window, f.row, shown)
        if f:
            self.last = Last(window.at["window_id"], window.url, f.row["id"], time.time())
        text = one(f) if f and act in ("first", "next") else spoken(s)
        return text + " I could not scroll to it." * bool(lost)

    def bring(self, page, row, shown):
        """The first one into view, and marked. Nothing is pressed in it. True if it is there."""
        try:
            box = pages.box_of(row["el"])
            if not pages.inside(box, (shown[0], shown[1] + 90, shown[2], shown[3])):           # a bar that stays on top may hide the edge
                box = surf.seen(page, row)
            self.host.terppilot.touch(dict(at=box))
            return True
        except (Trouble, comtypes.COMError):
            return False

    def told(self, step):
        return "Looked through the form"

    def around(self):
        return ""

    def stop(self):
        pass                                    # it is done at once

    def close(self):
        pass
