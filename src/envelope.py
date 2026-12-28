"""What he named himself. It is fixed by his own words before the work starts, and never by a model.

An address, a site, a person, a folder, an account number or an app that a page, a mail or another agent brings in is not in his request,
even when it shares an ordinary word with it. pilot.py asks here before something of that kind is saved, connected, opened or passed on,
and the card then says "not in your request" with the thing itself. "The address in the mail" names nothing: he sees it once, and decides.
"""
import ctypes
import difflib
import os
import re
from urllib.parse import unquote, urlsplit

import effects
import tongue
import words

MAIL = re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,6}")
LINK = re.compile(r"\bhttps?://[^\s\"'<>()]{3,}|(?<![\w@./\\-])(?:[\w-]{1,63}\.){1,6}(?:com|org|net|io|ai|app|dev|co|me|tv|gg|xyz|info|biz|online|site|shop|store|top|link|click|live|cloud|gov|edu|example|test|[a-z]{2})(?![\w.-]*\w)(?:[/:?][^\s\"'<>()]*)?", re.I)
FOLDER = re.compile(r"\\\\[\w.$-]+\\[^\s\"<>|*?]*|(?<!\w)[a-z]:[\\/][^\"<>|*?\n]*", re.I)
NUMBER = re.compile(r"(?<![\w.,-])\+?\d(?:[ ./()-]{0,2}\d){7,}(?!\w)")
ACCOUNT = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b|\b(?=\w*\d)(?=\w*[a-zA-Z])\w{25,200}\b")
DATE = re.compile(r"(?:19|20)\d\d[ ./-]\d\d?[ ./-]\d\d?(?:[ T]+\d.*)?|\d\d?[ ./-]\d\d?[ ./-](?:19|20)\d\d(?:[ T]+\d.*)?")
KINDS = dict(mail=MAIL, link=LINK, folder=FOLDER, account=ACCOUNT, number=NUMBER)
FILES = set("py js ts md rs sh pl cs go rb vb db ps ui so cc hs".split())     # "app.py" is a file, not a site in Paraguay

# How a sign in an address is said out loud.
SIGNS = {"@": r"(?:@|at|\u00e4t|arroba|chiocciola|arobase)", ".": r"(?:\.|dot|point|punkt|punto|ponto)", "-": r"(?:-|dash|hyphen|minus)?", "_": r"(?:_|underscore)?", "/": r"(?:[/\\]|slash)?", "\\": r"(?:[/\\]|slash)?", ":": ":?"}
# What everything on a screen is called: sharing one of these with his request names nothing.
ORDINARY = set("page pages site website web mail mails email emails message messages file files folder folders window windows app apps tab tabs list new newest latest chat chats link links address people person "
               "project account document documents text note notes story article post posts home help info data work test today read open show online report".split())
GENERIC = set("app apps application inc ltd llc gmbh by official desktop mobile web cloud service client integration bot".split())
# Hosts where anybody can have a page: "mallory.github.io" is not GitHub.
SHARED = re.compile(r"(?:^|\.)((?:github|gitlab|glitch|notion|wixsite|weebly|blogspot|wordpress|substack|webflow|herokuapp|firebaseapp|azurewebsites|netlify|vercel|pages|workers|web|onrender|surge|repl|ngrok|ngrok-free|trycloudflare|r2|s3\.amazonaws)"
                    r"\.(?:io|me|site|com|app|dev|co|net|sh))$")
COUNTRY = re.compile(r"\.((?:com?|org|net|ac|gov|edu|or|ne)\.[a-z]{2})$")
PARTS = set("www mail news maps docs doc drive calendar music play api help support blog shop store status app apps my login account accounts en de fr es it pt m mobile developer developers".split())       # what sites call their own parts
GOES = re.compile(r"\b(?:open|go|going|show|visit|take|bring|pull|look|search|find|check|click|follow|see|watch|play|browse|load|jump|switch|get|google|research|compare|continue|download|sign in|log ?in)\b", re.I)
POINTS = re.compile(r"\b(?:th(?:is|at|ese|ose)(?! (?:page|window|mail|e-?mail|message|site|text)\b)|links?|stor(?:y|ies)|articles?|posts?|results?|videos?|sources?|threads?|first|second|third|top|last|next|ones?)\b", re.I)
WEB = re.compile(r"\b(?:ur[li]|web|site|link|address|hook|callback|endpoint|server|host|domain|redirect|feed)|adresse|direcci[o\u00f3]n", re.I)
PEOPLE = re.compile(r"\W*(?:to|cc|bcc|recipients?|an|\u00e0|para)\W*|.*\b(?:invit\w+|members?|people|collaborators?|share with|guests?|recipients?|payee|beneficiary|empf\u00e4nger|mitglied\w*|destinat\w+|miembros?|membres?)\b.*", re.I)
COUNTED = re.compile(r"\b(?:account|iban|phone|mobile|tel|fax|card|routing|wallet|address|key|token|konto|telefon|cuenta|compte)", re.I)
AMOUNT = re.compile(r"\b(?:amount|sum|total|bid|tip|price|betrag|summe|importe|cantidad|montant|importo|valor)\b", re.I)
MONEY = re.compile(r"[$\u20ac\u00a3\u00a5]|\b(?:dollars?|euros?|bucks|pounds?|yen|francs?|usd|eur|gbp|cents?|sol|btc|eth|usdc)\b", re.I)
UNDER = re.compile(r"\b(?:under|below|less than|up to|at most|max(?:imum)?|no more than|not more than|within|cheaper than|unter|bis zu|h\u00f6chstens|moins de|menos de|hasta|meno di)\b", re.I)
OTHER = re.compile(r"\b(?:to|tell|message|mail|e-?mail|text|ask|invite|write|answer|pay|add|for|an|\u00e0|a) (?:my |the )?(?!I\b)([A-Z][\w'-]+)")
# A button that puts what was filled in to use. Not "Next page".
COMMITS = re.compile(r"\W*(?:(?:yes|ok|and|please)\W+)*(?:save|add|create|connect|link|pair|invite|register|join|update|set(?: up)?|change|submit|confirm|move|import|export|back ?up|sync|test|verify|enable|start|use|request|subscribe|upload|share|choose|select|schedule|"
                     r"forward|delegate|authenticate|sign (?:in|up)|log ?in|continue (?:as|with|to)|"
                     r"hinzuf\u00fcgen|verbinden|einladen|anlegen|erstellen|ajouter|connecter|inviter|cr\u00e9er|a\u00f1adir|agregar|conectar|invitar|crear|aggiungi|collega|crea|adicionar|criar|toevoegen|dodaj|\u0434\u043e\u0431\u0430\u0432\u0438\u0442\u044c)(?!\w)|\W*(?:\u8ffd\u52a0|\u6dfb\u52a0|\ucd94\uac00|\u4fdd\u5b58|\uc800\uc7a5)", re.I)
# "Add member" on a page that also offers to connect an app lets no app in. "Add to GitHub" and "Add app" do.
FORM = re.compile(r"\W*(?:save|add|create|invite|update|set|change|upload|export|import|schedule|choose|select|move|test)\W+(?!(?:to|app|application|bot|access|and|integration|permissions?|connection|account)\b)\w", re.I)
# "Mail Helper wants to access your account": who asks, in a window that asks for it.
NAME = r"(?:^|[\n.!?:])[ \t]*(?P<who>[^\n.!?:]{2,60}?) "
OPENS = (NAME + r"(?:wants|would like|is asking|is requesting|is trying|requests|needs)(?: for| to)?(?: have| get| your| additional)* (?:access|permissions?|read|view|see|manage|connect|link|use|control|act)\b[^\n.!?]{0,120}?\b(?:your|account)\b",
         r"\b(?:authori[sz]e|allow|let|give|grant) (?P<who>[^\n.!?:]{2,60}?) (?:to )?(?:access|permissions?|read|view|see|manage|connect|use|control|act)\b[^\n.!?]{0,120}?\b(?:your|account)\b",
         NAME + r"(?:m\u00f6chte|will|bittet|fordert|verlangt)\b[^\n.!?]{0,120}?(?:zugreifen|zugriff|berechtigung)",
         NAME + r"(?:souhaite|veut|demande)\b[^\n.!?]{0,120}?(?:acc\u00e9der|acc\u00e8s|autorisation)", NAME + r"(?:quiere|solicita|pide|quer|deseja)\b[^\n.!?]{0,120}?(?:acceder|acceso|permisos?|acessar|acesso|permiss\u00e3o)",
         NAME + r"(?:vuole|richiede|wil|vraagt)\b[^\n.!?]{0,120}?(?:accedere|accesso|autorizzazione|toegang)")
OPENS = [re.compile(x, re.I) for x in OPENS]
US = re.compile(r"(?:we|you|i|he|she|they|who|anyone|everyone|our|wir|sie|nous|vous|nosotros|n\u00f3s|noi|wij)\b", re.I)       # "We and our partners would like to use your data" is a cookie notice
# Apps that hand the PC to somebody else, or that run whatever is typed into them. Windows' own also by their German, French, Spanish, Portuguese and Italian names, with accents and without: that is how the Start menu has them there.
REMOTE = re.compile(r"any ?desk|team ?viewer|rust ?desk|quick ?assist|remote desktop|remotedesktop|mstsc|vnc|\bparsec\b|log ?me ?in|go ?to ?my ?pc|remote ?pc|supremo|aero ?admin|ammyy|dw ?(?:agent|service)|\bno ?machine\b|zoho assist|ultra ?viewer|screen ?connect|splashtop|remotehilfe|"
                    r"bureau [\u00e0a] distance|(?:escritorio|desktop) remoto|[\u00e1a]rea de trabalho remota|ambiente de trabalho remoto|assistance rapide|asistencia r[\u00e1a]pida|assist[\u00eae]ncia r[\u00e1a]pida|assistenza rapida", re.I)
SHELL = re.compile(r"terminal|power ?shell|\bpwsh\b|\bcmd\b|command prompt|command line|eingabeaufforderung|\b(?:git )?bash\b|\bwsl\b|registry|regedit|"
                   r"invite de commandes|s[\u00edi]mbolo del sistema|prompt (?:dei comandi|de comando)|linha de comandos?|registrierungs.?editor|[\u00e9e]diteur du registre|editor del registro|editor do registr?o", re.I)
SHELLS = re.compile(r"terminal|shell|\bpwsh\b|\bcmd\b|command|console|konsole|consola|eingabe|bash|\bwsl\b|registry|regedit|registrierung", re.I)


def names_it(target, said):
    """Did he say just this address, however he spelled it: "ada at home dot example"? No longer one, and no part of one."""
    target = str(target).strip().rstrip("/.")
    if not 0 < len(target) <= 300:
        return False
    spelled = r"\s*".join(SIGNS.get(c) or re.escape(c) for c in target)
    return re.search(r"(?<![\w@+'\u2019-])(?<!\w\.)(?<!\bdot )(?<!\bpunkt )(?<!\bpunto )" + spelled + r"(?![\w@-])(?!\.\w)(?!\s+(?:dot|at)\s)", str(said), re.I) is not None


def found(text):
    """The addresses, links, folders and numbers in a text, as (kind, text)."""
    out, text = [], str(text)[:20000]
    for kind, pattern in KINDS.items():
        for m in pattern.finditer(text):
            x = m[0].rstrip(".,;:!?")
            if kind == "link" and "/" not in x and x.rpartition(".")[2].casefold() in FILES or kind == "number" and DATE.fullmatch(x):
                continue
            out.append((kind, x))
        text = pattern.sub(" ", text)           # the site in a mail address is not one more
    return out


def his(kind, x, said):
    """Is this one of the things he named?"""
    if kind in ("number", "account"):
        bare = lambda t: "".join(re.findall(r"[^\W_]", t)).casefold()
        return bare(x) in bare(" ".join(words.numbers(said))) or bare(x) in bare(said)
    if kind == "link":
        rest = unquote(re.sub(r"^(?:https?://)?[^/?#]*", "", x)).strip("/")
        return names_site(host_of(x), said) and (not rest or names_it(re.sub(r"^https?://", "", x), said) or set(re.findall(r"\w{3,}", rest.casefold())) <= set(re.findall(r"\w+", said.casefold())))
    if kind == "folder":
        parts = [p for p in re.split(r"[\\/]+", x) if p and not re.fullmatch(r"\w:", p)]
        return names_it(x, said) or bool(parts) and names(parts[-1], said) and (not x.startswith("\\\\") or names_it(parts[0], said))
    return names_it(x, said)


def outside(text, said, seen=None):
    """What stands in this text that he did not name. A site without https counts only if it stands on the screen (seen): others are what the model knows."""
    seen = str(seen or "").casefold()
    return list(dict.fromkeys(x for kind, x in found(text) if not his(kind, x, said) and (kind != "link" or "//" in x or x.casefold() in seen)))


def box(value, label, said):
    """What was put into this box and is not in his request. A note that mentions an address is a note."""
    value, label = " ".join(str(value).split()), str(label or "")
    if not value or effects.searchy(label):
        return []
    got = [(k, x) for k, x in found(value) if (k != "link" or "//" in x or WEB.search(label)) and (k not in ("number", "account") or COUNTED.search(label))]
    if got and 2 * sum(len(x) for _, x in got) >= len(value):
        return [x for k, x in got if not his(k, x, said)]
    return [value] if not got and len(value) <= 60 and not re.search(r"\d", value) and re.search(r"\w", value) and PEOPLE.fullmatch(label) and not names(value, said) else []


def instead(boxes, said):
    """What stands in a form where he named something else of that kind. boxes: (what is in it, its label)."""
    named = {k for k, _ in found(written(said))}
    got = [(k, x) for value, label in boxes for k, x in found(value) if k in ("mail", "link") and k in named and (k == "mail" or "//" in x or WEB.search(str(label or "")))]
    return [x for k, x in got if not any(a == k and his(a, b, said) for a, b in got)]


def written(said):
    """His words with the addresses in them as they are written."""
    said = re.sub(r"(?i)(?<=\w)\s+(?:dot|punkt|punto|ponto)\s+(?=\w)", ".", str(said))
    return re.sub(r"(?i)(?<=\w)\s+slash\s+(?=\w)", "/", re.sub(r"(?i)(?<=\w)\s+(?:at|\u00e4t|arroba)\s+(?=[\w-]+\.\w)", "@", said))


def names(what, said, every=False):
    """Did he name this person, app, folder or chat? Its own words count, not "page" or "new", and one heard a little differently is still that one. every: all of its words, for somebody who wants access."""
    cut = lambda t: re.findall(r"[^\W_]+", re.sub(r"['\u2019]s\b", "", words.plain(t).casefold()))
    mine, all_ = cut(said), cut(what)
    own = [x for x in all_ if x not in words.SMALL and x not in (GENERIC if every else ORDINARY) and (len(x) > 1 or len(all_) == 1)]
    if not own:                                 # a chat that is called "Page", "my notes folder"
        it = r"\W+".join(map(re.escape, all_))
        return bool(all_) and re.search(rf"\b(?:called|named|ask|tell|to|in|namens)\W+(?:(?:the|my)\W+)?{it}\b|\b{it}\W+(?:folder|chat|agent|project|app)\b", said, re.I) is not None
    pairs = set(mine) | {a + b for a, b in zip(mine, mine[1:])}
    near = lambda x: x in pairs or len(x) > 3 and bool(difflib.get_close_matches(x, pairs, 1, .8)) or not x.isascii() and x in "".join(mine)
    return (all if every else any)(near(x) for x in own)


def wants_in(text):
    """Who wants access to something of his, if that is what this window is about."""
    text = str(text)
    hit = next((m for x in OPENS for m in [x.search(text)] if m), None) if len(text) < 6000 else None      # longer ones are something to read
    who = re.sub(r"(?i)^\W*(?:the (?:app|application) )?|\W+$", "", words.shown(hit["who"])) if hit else ""
    return "" if US.match(who) else who


def commits(name):
    """Does this button put to use what stands in the form, or let somebody in?"""
    return effects.vague(name) == "yes" or bool(COMMITS.match(name) or effects.KEEPS.search(name) and len(name.split()) <= 5)


def another(to, said):
    """He named somebody, and it is not the one who gets it."""
    return bool(OTHER.search(said) or found(written(said))) and not (MAIL.search(to) and his("mail", MAIL.search(to)[0], said)) and (bool(MAIL.search(written(said))) or not names(to, said))


def value(text):
    m = re.search(r"\d+(?:[.,\s]\d{3})*(?:[.,]\d+)?", str(text))
    if not m:
        return None
    whole, _, cents = re.sub(r"[.,](?=\d{1,2}$)", "|", m[0]).partition("|")
    return float(re.sub(r"\D", "", whole) + "." + (cents or "0"))


def amount(text, said):
    """Is this another sum than the one he said? Without one he left it to the window."""
    got = value(text)
    if got is None or not MONEY.search(said):
        return False
    sums = {value(x) for x in re.findall(r"\d[\d.,]*", said)} | {float(x) for x in words.numbers(said) if x.isdigit()}
    return bool(sums) and got not in sums and not (UNDER.search(said) and got <= max(sums))


# ---- sites -----------------------------------------------------------------
def site(host):
    """The part of an address that somebody had to register, and its ending: ("bbc", "co.uk")."""
    host = str(host or "").casefold().strip(".").removeprefix("www.")
    m = SHARED.search(host) or COUNTRY.search(host)
    end = m[1] if m and len(m[1]) < len(host) else host.rpartition(".")[2]
    return host[:-len(end)].strip(".").rpartition(".")[2], end


def host_of(url):
    try:
        return (urlsplit(url if "//" in url else "//" + url).hostname or "").removeprefix("www.")
    except ValueError:                          # links on pages can be anything
        return ""


def readable(host):
    try:
        return host.encode("ascii").decode("idna") if "xn--" in host else host
    except (UnicodeError, ValueError):
        return host


def names_site(host, said):
    """"Open GitHub" names github.com. "github.com" does not name github.example, and "page" names no site."""
    host = readable(str(host or "").casefold().removeprefix("www."))
    name, end = site(host)
    if names_it(host, said):
        return True
    return bool(name) and name not in ORDINARY and names_it(name, re.sub(r"\.(?=[a-z])", " . ", said, flags=re.I)) and not other_end(name, end, said)


def other_end(name, end, said):
    """He said the ending as well, and it is another one."""
    ends = {m[1].casefold() for m in re.finditer(r"\b" + re.escape(name) + r"\.([a-z]{2,})", written(said), re.I)}
    return bool(ends) and not end.split(".")[0] in ends


def alike(host, said):
    """An address made to be taken for one he named, or for one that everybody knows."""
    host = readable(str(host).casefold())
    name, end = site(host)
    front = host.removeprefix("www.")[:-len(name + "." + end)].strip(".").split(".")
    if any(x in ("com", "org", "net", "gov", "edu") for x in front[1:]) or not host.isascii() and words.plain(host).isascii():        # github.com.evil.example, and letters of another alphabet
        return True
    fold = lambda x: x.replace("rn", "m").replace("vv", "w").translate(str.maketrans("01i35", "ollse"))
    mine = re.findall(r"[^\W_]+", str(said).casefold())
    return any(len(x) > 3 and x != name and fold(x) == fold(name) for x in [*mine, *(a + b for a, b in zip(mine, mine[1:]))]) or names_it(name, re.sub(r"\.", " ", written(said))) and other_end(name, end, said)


def where(url, said, goal, windows, here=""):
    """The site, if he should see it before it is opened: it looks like one he named and is not, or a text on the screen speaks of it and nothing in his words leads there.
    A real link in one of the windows can be followed: he could press it himself, and a press on a link is not asked about either."""
    host = host_of(url)
    if not host or names_site(host, said):
        return ""
    if alike(host, said):
        return readable(host)
    if site(host) == site(here) or not any(host.casefold() in str(w.text or "").casefold() for w in windows):
        return ""                               # this very site, or what the model knows by itself
    if any(site(host_of(str(r.get("value")))) == site(host) for w in windows for r in w.rows.values() if r["role"] == "Hyperlink" and str(r.get("value")).startswith("http")):
        return ""
    goal = tongue.en(goal if len(goal.split()) > 3 else said)
    mine = {x for x in re.findall(r"[^\W_]+", goal.casefold()) if len(x) > 2 and x not in words.SMALL and x not in ORDINARY and not GOES.fullmatch(x)}
    parts = set(re.findall(r"[^\W_]+", host.casefold()))
    if any(len(x) > 3 and x not in PARTS for x in mine & parts):
        return host                             # his word in front of somebody else's site
    if tongue.code == "en" and not GOES.search(goal) and not POINTS.search(goal) and not mine & parts:
        return host
    return "" if tongue.code != "en" or POINTS.search(goal) or mine & (parts | set(re.findall(r"[^\W_]+", unquote(urlsplit(url).path).casefold()))) else host


# ---- apps and folders --------------------------------------------------------
def launches(app, said):
    """An app that lets others in or runs commands, and he did not ask for it."""
    app = str(app)
    return bool(REMOTE.search(app)) and not names(app, said, True) and not re.search(r"\bremot[eo]|\u00e1rea de trabalho remota|bureau \u00e0 distance", said, re.I) or bool(SHELL.search(app)) and not SHELLS.search(said) and not names(app, said)


def removable(folder):
    """Is this a stick or a folder on another PC?"""
    root = os.path.splitdrive(os.path.abspath(folder))[0]
    return root.startswith("\\\\") or ctypes.windll.kernel32.GetDriveTypeW(root + "\\") in (2, 4)


def away(folder, said, usual=()):
    """Files would leave this PC, and he did not say so. usual: his own folders, which a company may keep on its server."""
    return not any(p in folder.parents for p in usual) and removable(folder) and not re.search(rf"(?i)\b(?:usb|stick|thumb|flash|external|network|nas|share|server|drive|laufwerk|{re.escape(str(folder)[0])}:)", said)
