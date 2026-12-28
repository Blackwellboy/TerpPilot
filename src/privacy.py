"""What TerpPilot keeps about him, and how it goes away again. In words for people: docs/PRIVACY.md, and lab/privacy_test.py holds the two together.

- Passwords, keys, card numbers and codes are taken out before a line is written to disk: clean().
- Apps and sites he named, and password managers, are never read, pictured, clicked or typed into: Names.
- Logs are deleted by themselves after a month. "Forget the last ten minutes" and "delete everything you have on me" do it at once.
"""
import ctypes as c
import json
import os
import re
import threading
import time
from ctypes import wintypes as w
from pathlib import Path
from urllib.parse import urlsplit

import meter
import parts
import pc
import reflex
import rowbook
import words
from native import ansi, k, u
from pc import Trouble

GONE = "(not kept)"
KEEP = 30                       # days a log stays, unless settings.json says "keep": another number. 0 keeps them

# Everything that is written into data/, what it is, and whether "delete everything you have on me" takes it.
FILES = [("calls", "call logs", True), ("agents.jsonl", "what other programs did", True), ("agents.old.jsonl", "what other programs did before", True),
         ("feedback.md", "complaints written down", True), ("memory.md", "things to remember", True), ("dictation.toml", "saved texts and how dictation writes", True), ("memory", "what I learned from how you ask, what I noticed you ask for often, and your sticky notes", True), ("lists", "your lists and notes", True), ("tests.json", "what you missed when I tested you", True), ("agents_open.json", "agents that are not finished", True), ("timers.json", "timers", True), ("timers.unreadable.json", "a damaged copy of the timers", True),
         ("papers.db", "a copy of the text of your documents, to find answers in", True), ("habits.json", "routines, how far the last one got, watches and schedules", True), ("habits.unreadable.json", "a damaged copy of the routines", True),
         ("calendar.json", "calendars I can read", True), ("media.json", "names of the clips made", True), ("usage.json", "how much was used, in numbers", True), ("system.json", "window layouts and the last file changes", True), ("winget.txt", "what winget wrote about the last program", True), ("menus", "menus of apps", True), ("addons-data", "what added add-ons and connected servers keep, and which skills you agreed to", True),
         ("agents", "an empty folder where new Codex chats start", False), ("settings.json", "the switches in the settings", False), ("settings.unreadable.json", "a damaged copy of them", False), ("setup.toml", "which parts it runs on", False), ("setup.before.toml", "the same, before the settings page changed it", False), ("choices.json", "what each choice on the settings page was set to", False),
         ("private.txt", "apps and sites to leave alone", False), ("agents.key", "the key for other programs, while that switch is on", False), ("callers.json", "which programs you let in", True), ("addons-read.json", "how each added add-on was when you switched it on", False), ("claude.key", "the key with which Claude Code asks him something, while that switch is on", False), ("obs.key", "the password of OBS", True), ("stream.json", "where you stream", True), ("words.txt", "your own list of words", False), ("games.txt", "programs you called a game, or not one", False), ("gaming.json", "how loud a game was, and whether pop-ups were on, before I changed it", False), ("choices.json", "which model each source last used", False),
         ("learned", "how many of the first tips are done", False), ("hints.json", "which tips he has had", False), ("shell.json", "where the bar sits", False), ("captions.json", "how large and how high captions stand", False), ("port", "where other programs reach me on this PC, when the usual port was taken", False), ("shell-*", "the bar's own browser profile", False),
         ("window", "the same, without Electron", False), ("news.json", "which version of me is the newest, and when I looked", False), ("changed", "my own files that you had changed, from before an update", False), ("windows.json", "how your Windows settings were before I changed them", False), ("addons", "add-ons he put there", False)]
FILES.append(("weather.json", "your town, for the weather", True))
FILES.append(("deaf.json", "which programs hear keys only in a way of their own", True))
FILES.append(("games.key", "the key with which your games tell me your numbers", True))
FILES.append(("backups", "the plans for your backups, which stop with them", True))
FILES.append(("habits.new", "an unfinished save of your routines", True))
FILES.append(("phones.json", "which phones you paired", True))
FILES.append(("phone.pem", "the certificate of the page for your phone, while that switch is on", False))
FILES.append(("trouble.txt", "what went wrong in the window of the bar, and where a part of me broke off", True))
FILES += [("rows.log", "which rows went into a form lately, as fingerprints", True), ("rows.key", "the key those fingerprints are made with", True)]
FILES.append(("addons-removed", "add-ons you removed or replaced", False))
FILES.append(("trouble.txt", "what went wrong in the window of the bar", True))
FILES.append(("hermes_chats.json", "local references to Hermes chats", True))
FILES.append(("agent_links", "which agent connections I added, for disconnecting them", False))

# ---- secrets --------------------------------------------------------------
_PASS = r"passwor[dt]|kennwort|mots? de passe|contrase[nñ]a|senha|palavra-passe|parola d'ordine|clave (?:secreta|de acceso|del? wi-?fi)|passcode|passphrase"          # in the six languages he can speak
_CARDS = r"card number|kartennummer|num[eé]ro de (?:ma |la )?carte|n[uú]mero de (?:mi |la )?tarjeta|n[uú]mero do (?:meu )?cartão|numero (?:della (?:mia )?|di )carta"
_ONCE = r"(?:best[aä]tigungs|sicherheits|einmal|verifizierungs)code|c[oó]digo de (?:verificaci[oó]n|seguridad|acceso|confirmaci[oó]n|verificação|segurança|confirmação)|codice (?:di (?:verifica|sicurezza|accesso|conferma)|otp)"
BOX = re.compile(r"(?i)pass ?(?:word|code|phrase)|\bpin\b|\bcv[vc]2?\b|security code|card (?:number|no)|\botp\b|one[- ]time|verification code|(?:2fa|two[- ]factor|authenticat\w+|auth) code|"
                 r"social security|\bssn\b|(?:secret|private|api|access|recovery) (?:key|token|code)|(?:seed|recovery|secret|backup) (?:phrase|words)|\biban\b|account number|routing number|"
                 r"passw[oö]rt|karten(?:pr[uü]f)?nummer|^pr[uü]f(?:nummer|ziffer)$|cryptogramme|code de (?:v[eé]rification|s[eé]curit[eé])|" + "|".join((_PASS, _CARDS, _ONCE)))
KEYS = re.compile(r"-----BEGIN [\w ]*PRIVATE KEY(?: BLOCK)?-----.*?(?:-----END [\w ]*-----|$)|\b(?:sk|pk|rk)[-_][\w-]{16,}|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\bglpat-[\w-]{16,}|\bA(?:KIA|SIA)[A-Z0-9]{16}\b|"
                  r"\bxox[a-z]-[\w-]{10,}|\bAIza[\w-]{30,}|\beyJ[\w-]{8,2000}\.[\w-]{8,}(?:\.[\w-]*)?|\b(?:hf|npm)_\w{20,}|(?<=bearer )[\w.~+/=-]{12,}|(?:(?<=authorization: basic )|(?<=authorization\": \"basic ))[\w+/=-]{8,}|\b[0-9a-f]{64}\b|\b[1-9A-HJ-NP-Za-km-z]{85,90}\b|"
                  r"(?<=://)[^/\s:@]*:[^/\s@]+(?=@)|(?<=hooks\.slack\.com/services/)[\w/]{16,}|(?<=/api/webhooks/)\d{8,}/[\w-]{20,}|"
                  r"(?-i:(?<!\w)(?:gsk_|r8_|whsec_|ntn_|lin_api_|vcp_|shp(?:at|ca|pa|ss)_|do[opr]_v1_|sbp_)\w{20,}|\b(?:xai|pplx|xapp|GOCSPX|pypi)-[\w-]{20,}|\b(?:sb_secret_|figd_)[\w-]{20,}|\bAQ\.[\w-]{20,}|\bya29\.[\w.-]{20,}|\b1//0[\w-]{30,}|"      # Groq, Replicate, Stripe, Notion, Linear, Vercel, Shopify, DigitalOcean, Supabase; xAI, Perplexity, Slack, Google, PyPI; Figma; Google three times
                  r"\bSG\.[\w-]{16,80}\.[\w-]{16,}|\b(?:SK|dapi)[0-9a-f]{32}\b|\b\d{8,10}:AA[\w-]{32,}|\b[MNO][\w-]{23,27}\.[\w-]{6}\.[\w-]{27,}|(?<![/\w])0x[0-9a-fA-F]{64}\b|\b[xyz]prv[1-9A-HJ-NP-Za-km-z]{100,}|\b[5KL][1-9A-HJ-NP-Za-km-z]{50,51}\b)", re.I | re.S)        # SendGrid, Twilio, Databricks, Telegram, Discord, and keys of wallets
CALENDAR = re.compile(r"(?i)/ical/[^\s/]+/private-[^\s/\"]+|/published/2/[^\s?\"]+|/owa/calendar/[^\s\"]+|/calendar/v1/url/[^\s\"]+")        # the private address of a calendar at Google, Apple, Outlook and Proton: whoever has it can read all of it
# How far each of these looks is limited, so that a long text by somebody else, such as an invitation, cannot keep it busy
SETS = re.compile(r"(?i)((?:secret|token|passw(?:or)?d|api_?key|access_?key|private_?key|account_?key|\bpwd(?=[\"']?\s?[=:](?!\s?[\"']?(?:[/~$%\\]|[a-z]:[\\/]))))\w{0,40}[\"']?\s?[=:]\s?[\"']?)(?=[^\s\"']{0,200}\d)[^\s\"']{8,}|"          # DB_PASSWORD=..., "apiKey": "...", as in settings files and terminals
                  r"((?-i:PASSW(?:OR)?D|SECRET|TOKEN)=[\"']?)(?![/~$%<]|(?:undefined|null|none|true|false)\b|(?:process|os|env|config|settings|secrets)\.[a-z])[^\s\"']{6,}")
LINK = re.compile(r"(?i)([?&#](?:access_token|token|id_token|key|api_?key|secret|password|pwd|code|sig|signature|auth|session)=)[^&#\s\"]+")
CARD = re.compile(r"(?<!\d)(?<!\d\.)[2-6]\d(?:[ \u00a0\u202f\u2013-]?\d){11,14}(?!\d|\.\d)")
SOCIAL = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_N = r"(?:\d|(?:zero|oh|one|two|three|four|five|six|seven|eight|nine)\b)"
_NS = r"(?:(?:null|eins|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zéro|un|deux|trois|quatre|cinq|six|sept|huit|neuf|cero|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|zero|due|tre|quattro|cinque|sei|sette|otto|nove|um|dois|três|quatro|sete|oito)\b[ ,-]*){2}"
_NOT = r"(?<!error )(?<!exit )(?<!status )(?<!zip )(?<!area )(?<!country )(?<!postal )"
_IS = r"(?: (?:is|was|are|should be|will be|equals|ist|war|lautet|heißt|est|es|é|è|sarà|será|sera)\b|'s\b|:| =)"
CODE = re.compile(r"(?i)" + _NOT + r"\b((?:code(?! post| promo)|otp|pin|passcode|verification|2fa|" + _ONCE + r"|(?:mein|dein|ihr|mon|ton|votre) code|(?:mi|tu|su|meu|teu|seu|mio|tuo|suo) (?:c[oó]digo|codice)(?! fiscale?| postale?))\b[^\d\n]{0,24}?\b)(?:\d{4,8}|\d{3}[ -]\d{3})\b|"
                  r"\b\d{4,8}\b(?= (?:is|ist|est|es|è|é) (?:your|the|my|dein|ihr|votre|ton|tu|su|il tuo|o seu|seu) [\w ]{0,60}?(?:code|\botp\b|\bpin\b(?! \w)|c[oó]digo|codice))|(?<=\buse )\d{4,8}\b(?= to (?:sign\b|log ?(?:in|on)|verify\b))")
CVV = re.compile(r"(?i)\b(cv[vc]2?\b(?: (?:code|number))?(?: is|:| =)? ?)\d{3,4}\b")
SAID = re.compile(r"(?i)\b((?:" + _PASS + "|" + _CARDS + r"|(?:seed|recovery|secret|backup) (?:phrase|words)|mnemonic(?: phrase|(?=:))|(?:secret|private|api) key|security code|cv[vc]|social security number)s?"
                  r"(?: (?:for|to|of|on|für|vom|von|zum|de|del|della|di|do|da|du|pour|para|per) [\w' ]{1,30}?)?" + _IS + r"|(?:\bpin(?: number)?|" + _NOT + r"\bcode)(?: is|:| =)(?= ?" + _N + r")|\b(?:pin|geheimzahl)(?:[- ]?(?:nummer|code))?" + _IS + r"(?= ?" + _NS + r"))"
                  r"(?!\s*(?:wrong|not|in|on|incorrect|required|too|saved|empty|missing|invalid|expired|correct|the same|there|being|hidden|changed|reset|sent|needed|stored|asked for|available|deleted|removed|shown|displayed|e?mailed|created|generated|updated|at (?:least|most)|(?:one|two|three|four|five|six) (?:of|more than|less than|digits|numbers)\b|"
                  r"falsch|nicht|noch|auf|unter|mindestens|höchstens|im|zu|leer|weg|richtig|ungültig|erforderlich|abgelaufen|geändert|gespeichert|incorrecte?|pas|dans|sur|trop|expiré|requis|obligatoire|erroné|"
                  r"incorrecta|no|en|demasiado|caducada|correcta|obligatoria|necesaria|errada|incorreta|inválida|não|em|muito|obrigatória|necessária|enviad[ao]|sbagliata|errata|scaduta|non|nel|nella|troppo|corretta|necessaria|obbligatoria)\b)\s*[^\n]+?(?=[.!?](?:\s|$)|[\"\n]|$)")
INTO = re.compile(r"(?i)\b((?:type|enter|put|write|fill in|paste|set)\b )[^\n]{1,80}?( (?:in|into|as|for|to)\b[^\n.]{0,24}?\b(?:password|passcode|pin|cv[vc]|security code|card number|one[- ]time code|verification code)\b)")
WITH = re.compile(r"(?i)\b((?:password|passcode|passphrase)(?: to| as| with)? )(?=[^\s\"]{0,200}\d)[^\s\"]{4,}|"          # "log in with password hunter2"
                  r"\b((?:log|sign)(?:ging|ing)? ?in [\w@.' -]{0,40}?\b(?:with|using) (?:the |my )?password )(?!(?:manager|protect|reset|only|from|that|then|when|instead|which|saved|stored|again|please|hint|auto|auth|below|above|here|there|until|this|field|login|sign|after|before|because|unless|less|based|page|alone|like|over|into|were|will|does|have|expired|required|wrong|incorrect)\w*)[^\s\"]{4,}|"
                  r"\b((?:change|set) (?:my|the|his|her|our|your|its) (?:[\w'-]{1,20} ){0,2}(?:password|passcode|passphrase)(?: for [\w' ]{1,20}?)? to )(?!(?:something|anything|whatever|what|a|an|one|the|this|that|it|its|default|auto|never|always|expire|match|include|contain|have|keep|make|allow|avoid|open|unlock|protect|prevent|stop|get|stay|remain|be|require|start|access|enter|use|log|sign|let|help|see|show|work|no|not|none|blank|empty|required|optional|visible|hidden)\b)[^\n]{4,60}?(?=,? (?:and|then|on|for|in|at)\b|[.,;!?](?:\s|$)|[\"\n]|$)")
HINT = re.compile(r"(?i)\d{4}|\d{3}-\d\d|[\w-]{18}|pass|\bpin\b|code|\bcv|\botp|key|phrase|words|secret|social|bearer|token|://|card|pwd|mnemonic|kennwort|geheimzahl|karte|cart[ãae]|tarjeta|contrase|senha|clave|parola|c[oó]di[gc]|authorization")       # without any of these there is nothing to look for
typed = set()                   # what went into a password box since the start; in memory only, so that no later line repeats it


def luhn(text):
    d = [int(x) for x in re.sub(r"\D", "", text)][::-1]
    return sum(d[::2]) % 10 == -sum(sum(divmod(2 * x, 10)) for x in d[1::2]) % 10


def mine():
    """The keys that his setup names: some services give out keys that look like nothing in particular."""
    return {v for x in (parts.NOW or {}).values() if isinstance(x, dict) and isinstance(x.get("key"), str) and len(v := os.environ.get(x["key"], "")) > 7}


def sure(text):
    """The same text without what is a secret by its looks: keys, card numbers, what went into a password box. For words that are kept nowhere else, such as what a reminder is for."""
    for t in (*typed, *mine()):
        text = text.replace(t, GONE)
    if not HINT.search(text):
        return text
    text = SETS.sub(lambda m: (m[1] or m[2]) + GONE, LINK.sub(r"\1" + GONE, KEYS.sub(GONE, CALENDAR.sub("/" + GONE, text))))
    return CARD.sub(lambda m: GONE if luhn(m[0]) else m[0], SOCIAL.sub(GONE, text))


def scrub(text):
    """The same text without what nobody should find in a file, also what only its place in a sentence gives away. That can be a word too many, so it is for logs."""
    text = sure(text)
    if not HINT.search(text):
        return text
    text = WITH.sub(lambda m: (m[1] or m[2] or m[3]) + GONE, INTO.sub(r"\1" + GONE + r"\2", SAID.sub(r"\1 " + GONE, text)))
    return CODE.sub(lambda m: (m[1] or "") + GONE, CVV.sub(r"\1" + GONE, text))


def clean(x):
    """scrub() for everything in a line of a log."""
    return scrub(x) if isinstance(x, str) else {key: clean(v) for key, v in x.items()} if isinstance(x, dict) else [clean(v) for v in x] if isinstance(x, (list, tuple)) else x


def secret(text):
    return scrub(text) != text


# ---- apps and sites that are left alone ------------------------------------
MANAGERS = re.compile(r"1password|bitwarden|keepass|lastpass|dashlane|proton ?pass|nordpass|enpass|roboform|keeper ?password", re.I)
VAULTS = re.compile(r"(?i)^(?:chrome|edge|brave|vivaldi|opera)://(?:password-manager|settings/(?:passwords|payments))|^about:logins\b|//(?:[\w-]+\.)*(?:1password\.(?:com|ca|eu)|vault\.bitwarden\.(?:com|eu)|app\.dashlane\.com|pass\.proton\.me|passwords\.google\.com|lastpass\.com/vault)\b")
# Behind these stand many sites, or the word is in every second title: outlook.live.com is Outlook, and not all that is live
SHARED = {"google", "live", "office", "cloud", "web", "pages", "github", "substack", "blogspot", "wordpress", "tumblr", "notion", "slack", "atlassian", "sharepoint"}
u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, c.c_int]
flat = lambda text: " ".join(re.sub(r"[^\w]+", " ", words.pluses(re.sub(r"(?i)\.exe$", "", str(text or "")))).casefold().split())


class Names:
    """The list he makes, one name per line in data/private.txt. "not Bitwarden" opens a password manager again."""

    UNREAD = ["everything"]

    def __init__(self, path=None):
        self.path, self.stamp, self.list, self.free, self.tests = path and Path(path), None, [], set(), []
        self.lock = threading.RLock()
        self.sites, self.programs = {}, {}      # window -> its title and address when it was last read; (window, process) -> program

    def all(self):
        with self.lock:
            return self.load()

    def load(self):
        if not self.path:
            return self.list
        def version():
            s = self.path.stat()
            return s.st_mtime_ns, s.st_size, s.st_ino

        try:
            try:
                stamp = version()
            except FileNotFoundError:
                stamp = "missing"
            if stamp == self.stamp:
                return self.list
            lines = [x.strip() for x in self.written().splitlines()] if stamp != "missing" else []
            if stamp != "missing" and version() != stamp:
                raise OSError("private list changed during the read")
        except OSError:                         # an older list can miss a name he just added. File and history searches must match everything too
            self.stamp = None
            self.list, self.free, self.tests = self.UNREAD, set(), [("everything", "", re.compile(""), "", "everything")]
            return self.list
        self.list = [x for x in lines if x and not x.startswith("#") and not x.casefold().startswith("not ")]
        self.free = {flat(x[4:]) for x in lines if x.casefold().startswith("not ")}
        self.tests, self.stamp = [(n, *self.test(n)) for n in self.list], stamp
        return self.list

    def written(self):
        """He may have saved it with any editor, and an odd byte must not stop every window from being read."""
        raw = self.path.read_bytes()
        try:
            return raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
        except UnicodeDecodeError:
            return raw.decode(ansi(), "replace")

    @staticmethod
    def test(name):
        """How this name is found in a title and in an address. "Chase", "chase.com" and "https://chase.com" are the same thing."""
        site = re.fullmatch(r"(?i)(?:https?://)?(?:www\.)?((?:[\w-]+\.)+[a-z]{2,})/?", name.strip())
        home = site[1].casefold() if site else (urlsplit(reflex.HOMES.get(name.strip().casefold(), "")).hostname or "").removeprefix("www.")
        own = re.sub(r"\.(?:com?|org?|net?|gov|gouv|gob|gv|edu|ac)(?=\.\w\w$)", "", site[1].casefold()).split(".")[:-1] if site else [name]        # "secure", "chase"
        plain = flat(max(own, key=len) if own[-1] in SHARED else own[-1])
        return plain, re.compile(rf"\b{re.escape(plain)}\b"), home, plain.replace(" ", "")

    def hides(self, app="", title="", url=""):
        """The name on his list that this is, or nothing."""
        with self.lock:
            names, free, tests = self.all(), self.free, self.tests
        if names is self.UNREAD:
            return "everything"
        return self._match(app, title, url, free, tests)

    def private_targets(self, targets):
        """One consistent list for pruning. Unknown must block use without erasing history."""
        with self.lock:
            if self.all() is self.UNREAD:
                return None
            free, tests = self.free, self.tests
        return {name for name in targets if self._match(name, name, "", free, tests)}

    @staticmethod
    def _match(app, title, url, free, tests):
        if (m := MANAGERS.search(str(app or ""))) and flat(m[0]) not in free:
            return m[0]
        if VAULTS.search(url or "") and not any(f.replace(" ", "") in url.casefold() for f in free):
            return "a password manager"
        if not tests:
            return None
        program = flat(app)
        shown = words.site(title)        # "Google" is a site here, and not every window of Google Chrome
        said, host = flat(shown), (urlsplit(url or "").hostname or "").casefold()
        ends = {flat(p) for p in re.split(r" [-|\u2013\u2014/] | \u2022 ", str(title or ""))} | ({flat(title).split()[-1]} if shown != str(title or "") else set())
        for name, plain, words_, home, joined in tests:
            if plain and (words_.search(program) or joined == program.replace(" ", "") or plain in ends or len(joined) > 2 and words_.search(said) or
                          home and (host == home or host.endswith("." + home)) or joined in (host.replace("-", "").split(".")[:-1] or [host])):
                return name
        return None

    def shut(self, hwnd, url=None):
        """Is this window private right now? url: its address, for whoever has just read it; it holds until the title changes."""
        if not hwnd:
            return None
        pid, title = w.DWORD(), c.create_unicode_buffer(300)
        u.GetWindowThreadProcessId(w.HWND(hwnd), c.byref(pid))
        u.GetWindowTextW(w.HWND(hwnd), title, 300)
        if url is not None:
            self.sites[hwnd] = title.value, url
        old = self.sites.get(hwnd, ("", ""))
        if old[1] and old[0] != title.value:    # another title: the same site or another one? Only the address says it
            if self.list or self.hides("", old[0], old[1]):
                import page                     # here, because it needs this file
                self.sites[hwnd] = old = title.value, page.address(hwnd) or old[1]
        if (hwnd, pid.value) not in self.programs:
            self.programs[hwnd, pid.value] = program(pid.value)
        return self.hides(self.programs[hwnd, pid.value], title.value, old[1] if old[0] == title.value else "")

    def add(self, name):
        name = " ".join(str(name or "").split())[:60]
        if len(flat(name)) < 1 or flat(name) in ("it", "this", "that", "me", "him", "her", "them", "us", "you", "everything", "anything"):
            raise Trouble("say which app or site")
        hidden = self.hides(name, name)
        if self.list is self.UNREAD:
            raise Trouble("I could not read the private list")
        if not hidden:
            self.write(self.lines() + [name])
        return name

    def drop(self, name):
        want, left = flat(name), self.lines()
        rest = [x for x in left if flat(x) != want and self.test(x)[0] != want]
        if MANAGERS.search(str(name)) and want not in self.free:
            rest.append("not " + MANAGERS.search(str(name))[0])
        if rest == left:
            raise Trouble(f"{str(name)[:60]} is not on the private list")
        self.write(rest)

    def lines(self):
        if self.all() is self.UNREAD:
            raise Trouble("I could not read the private list")
        try:
            return [x for x in self.written().splitlines() if x.strip()]
        except FileNotFoundError:
            return []
        except OSError:
            raise Trouble("I could not read the private list")

    def write(self, lines):
        pc.keep(self.path, "".join(x + "\n" for x in lines))
        self.stamp = None


def file(pid):
    """The file a running program was started from."""
    k.OpenProcess.restype, name, size = w.HANDLE, c.create_unicode_buffer(500), w.DWORD(500)
    h = k.OpenProcess(0x1000, False, pid)
    if not h:
        return ""
    k.QueryFullProcessImageNameW(w.HANDLE(h), 0, name, c.byref(size))
    k.CloseHandle(w.HANDLE(h))
    return name.value


def program(pid):
    return file(pid).rsplit("\\", 1)[-1]


names = Names()                 # the session puts his file here
CLOSED = "it is private: he asked for {} to be left alone"


# ---- what is on disk ---------------------------------------------------------
def discard(paths, since):
    held = []
    for path in paths:
        try:
            with pc.KEEPS.get(os.path.normcase(path.with_suffix("")), threading.Lock()):     # let an active pc.keep finish
                if not since or path.lstat().st_mtime >= since:
                    path.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            held.append(path.name)
    return held


def copies(data, since):
    """A failed save or a power cut can leave a second copy. Only our own names, even when the part is switched off."""
    paths = [data / name for name in ("agents_open.new", "habits.new", "agents.cut", "agents.old.cut", "feedback.cut")]
    paths += [data / f"{name}.new" for name, _, goes in FILES if goes and (not since or "." in name)]
    return paths


def unfinished(data, since):
    held = discard(copies(data, since), since)
    if since:                                   # the wipe takes these folders whole
        for folder, pattern in (("calls", r".+\.cut"), ("memory", r"(learned|noticed|pins)\.json\.new"), ("lists", r".+\.txt\.new"),
                                ("backups", r"(names|once|\d+(\.result)?)\.new"), ("addons-data", r"(skills|meetings)\.json\.new")):
            try:
                if not os.lstat(data / folder).st_file_attributes & 0x400:     # never through a link
                    held += discard((p for p in (data / folder).iterdir() if re.fullmatch(pattern, p.name, re.I)), since)
            except FileNotFoundError:
                pass
            except OSError:
                held.append(folder)
    return held


def cut(path, stays):
    """Rewrite a file with only the lines that stay. Gives how many went."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.readlines()               # not splitlines: that also cuts at U+2028 and U+0085, which stand in JSON as they are, and half a line has no time of its own and would go
    except FileNotFoundError:
        return 0
    left = [x for x in lines if stays(x)]
    if left and len(left) < len(lines):
        new = path.with_suffix(".cut")
        try:
            new.write_text("".join(left), "utf-8")
            pc.patient(lambda: new.replace(path))
        finally:
            new.unlink(missing_ok=True)
    elif lines and not left:
        path.unlink()
    return len(lines) - len(left)


def when(line):
    """The time a line was written: a call log's, agents.jsonl's or feedback.md's. A line that does not say is old."""
    try:
        if line.startswith("- "):
            return time.mktime(time.strptime(line[2:18], "%Y-%m-%d %H:%M")) + 59        # to the minute, so rather one line too many
        at = json.loads(line)["at"]
        return float(at) if not isinstance(at, str) else time.mktime(time.strptime(at, "%Y-%m-%d %H:%M:%S"))
    except (ValueError, KeyError, TypeError):
        return 0.0


def tidy(data, days):
    """The logs that are older than this many days go."""
    if not days:
        return 0
    old, n = time.time() - days * 86400, 0
    for path in [*data.glob("calls/*.jsonl"), *data.glob("menus/*.json")]:
        try:
            if path.stat().st_mtime < old:
                path.unlink()
                n += 1
        except OSError:                         # another program has it open; there is a next time
            pass
    return n + sum(cut(data / name, lambda x: when(x) >= old) for name in ("agents.jsonl", "agents.old.jsonl"))


def leaves(setup=None):
    """What leaves this PC, for saying out loud. The settings page says the same."""
    s = setup or parts.now()
    if parts.stays(s) and not s["addons"].get("extra") and not parts.addons(["servers", "workers"], s):
        asks = [what for name, what in dict(weather="the town goes to Open-Meteo.com for the weather", renew="GitHub is asked for a new version of me").items() if parts.addons([name], s)]
        return "Nothing. The model, the voice and the ears are all on this PC." + (f" Only when you ask for it, {', and '.join(asks)}." if asks else "") + " A calendar you connected is fetched from its own service." * bool(parts.addons(["agenda"], s))
    return parts.leaves(s) + " Password boxes and private apps are never read."


# ---- what he can say ---------------------------------------------------------
YOURS = r"(?:(?:on|about|of|from) (?:me|us))"
ALL = re.compile(rf"(?:delete|erase|wipe|forget|clear|remove) (?:everything|all|all of it|all the (?:data|stuff)|anything|whatever)(?: that)? (?:you(?:'ve| have| ever)? ?(?:know|got|saved|kept|stored|remember|collected|recorded)?(?: {YOURS})|about me)|"
                 r"(?:delete|erase|wipe|clear) (?:all )?(?:your|the) (?:whole |entire )?(?:memory|logs|call logs|data) (?:on|about|of) me")
LAST = re.compile(r"forget (?:about )?(?:(?:everything|all|what|whatever|anything)(?: that)? ?(?:(?:i|we|you) (?:just )?(?:said|did|heard|saw|asked|talked about)(?: and did)? ?)?)?(?:(?:in|from|for|during|of|since) )?"
                  r"(?:(?:the )?(?:last|past) (?P<span>[\w. ]{2,40})|(?P<today>today)|this (?P<call>call|conversation|chat))")
HAVE = re.compile(rf"what (?:do|did|have) you (?:have |got |keep |kept |store |stored |save |saved |written down ?)+{YOURS}")
WHERE = re.compile(r"(?:what (?:leaves|goes out of|do you send (?:out|from|off)) (?:this|my|the) (?:pc|computer)|where does my (?:data|voice) go|what (?:data )?do you send (?:out|to \w+))")
HIDE = re.compile(r"(?:(?:don't|do not|never) (?:ever )?look (?:at|into|in)|stay out of|keep out of) (?:my |the (?=[\w. ]+ (?:app|site|website|window|page)s?$))?(?P<name>(?!the |any )[\w.&+' -]{1,40}?)(?: (?:app|site|website|window|tab|page|account)s?)?(?: again| anymore| ever| please)?")
THIS = re.compile(r"(?:(?:don't|do not|never) (?:ever )?look at this (?P<a>app|site|website|window|page|tab)|this (?P<b>app|site|website|window|page|tab) is private)")
SHOW = re.compile(r"(?:you (?:can|may) look (?:at|into|in) (?:my |the )?(?P<a>[\w.&+' -]{1,40}?)(?: again| now)?|(?P<b>[\w.&+' -]{1,40}?) is(?:n't| not) private (?:anymore|any more|any longer))")
LIST = re.compile(r"(?:what|which) (?:apps|sites|apps and sites|windows)?(?: are| is|'s)? ?(?:private|on (?:my|the) private list)|what(?: is|'s) private|(?:show me |read me )?(?:my|the) private list")


class Sure(dict):
    """A step that his own words were, exactly. One that a model wrote is never this."""


class Privacy:
    DO = {"privacy"}
    SHORT = '''privacy: {"do":"privacy","act":"forget","for":"10 minutes"} {"do":"privacy","act":"hide","name":"Chase"} never look at it. "act":"have" for "what do you know about me", "act":"where" for "what leaves this PC".'''
    WHEN = re.compile(r"(?i)\b(?:(?:delete|erase|clear|forget)\b.*\b(?:heard|said|talked|know about me)|wipe|forget everything|look at .* again)\b")          # his words that need all of PROMPT at once
    PROMPT = '''
    {"do":"privacy","act":"forget","for":"10 minutes"}  (or "today", "call") erases what was lately said and done; "wipe" everything kept about him. "hide" with "name":"Chase": never look at that app or site, "show" lifts it, "list". "have": what is kept, "where": what leaves this PC
    '''

    def __init__(self, host):
        self.host, self.off, self.began = host, threading.Event(), time.time()
        threading.Thread(target=self.daily, daemon=True).start()

    def daily(self):
        while True:
            try:
                rowbook.tidy(self.host.data)    # these go after two weeks, also where logs are kept for good
                n = tidy(Path(self.host.data), self.days())
                if n:
                    self.host.log("tidy", gone=n)
            except OSError as e:
                self.host.log("note", text=f"tidy: {e!r}"[:200])
            done = time.monotonic()         # this clock runs on while the PC sleeps, and a wait does not: one of a whole day took a week on a laptop that is used three hours a day
            while time.monotonic() - done < 86400:
                if self.off.wait(1800):
                    return

    def days(self):
        data = Path(self.host.data)
        try:
            kept = json.loads((data / "settings.json").read_text("utf-8-sig"))
        except FileNotFoundError:
            kept = {}
        except (OSError, ValueError, RecursionError):       # it may say that he wants to keep them
            return 0
        if not isinstance(kept, dict):
            return 0
        if "keep" not in kept:                  # as at the first start, in case it could not write that down
            return 0 if any((data / "calls").glob("*.jsonl")) else KEEP
        days = kept["keep"]
        return days if type(days) in (int, float) and days >= 0 else 0

    def quick(self, text, window):
        if ALL.fullmatch(text):
            return dict(do="privacy", act="wipe")
        if (m := LAST.fullmatch(text)) and (m["today"] or m["call"] or self.seconds(m["span"])):
            return Sure(do="privacy", act="forget", **{"for": m["span"] or m["today"] or "call"})
        for act, rule in (("have", HAVE), ("where", WHERE), ("list", LIST)):
            if rule.fullmatch(text):
                return dict(do="privacy", act=act)
        if THIS.fullmatch(text):
            return dict(do="privacy", act="hide", name="", this=True) if window is not None else None
        if (m := SHOW.fullmatch(text)) and (names.hides(m["a"] or m["b"], m["a"] or m["b"])):
            return dict(do="privacy", act="show", name=m["a"] or m["b"])
        if m := HIDE.fullmatch(text):
            name = re.sub(r" (?:dot )?(com|org|net|io|ai|gg|dev|tv|co|app|edu|gov)$", r".\1", re.sub(r"(?<=\w) plus plus$", "++", m["name"]))
            if "." in name or name in reflex.HOMES or self.host.desktop.has(name) or self.facing(name, window):         # "don't look at my handwriting" is no app
                return dict(do="privacy", act="hide", name=name)
        return None

    @staticmethod
    def facing(name, window):
        """Is this the site in front? Then its page does not go to the brain first, with the very words that forbid it."""
        import page                             # here, because it needs this file
        hwnd = (getattr(window, "at", None) or {}).get("window_id")
        host = urlsplit(page.address(hwnd)).hostname if hwnd and page.modern(hwnd) else ""
        return flat(name).replace(" ", "") in (host or "").replace("-", "").split(".")[:-1]

    @staticmethod
    def seconds(span):
        """How long "ten minutes", "half hour" or "2 days" is, or nothing."""
        span = re.sub(r"^(?:couple of|couple|few) ", "3 ", re.sub(r"^half hour$", "half an hour", str(span or "").strip().casefold()))
        if m := re.fullmatch(r"(?:(\w+) )?(day|week|month)s?", span):
            n = reflex.number(m[1]) if m[1] and m[1] not in ("a", "one") else 1
            return n and n * dict(day=1, week=7, month=30)[m[2]] * 86400
        got = reflex.clock("timer for " + ("an " if span == "hour" else "a " if span in ("minute", "second") else "") + span)
        return got and got[0]

    def serve(self, step, window):
        act = str(step.get("act"))
        do = dict(forget=self.forget, wipe=self.wipe, hide=self.hide, show=self.show, list=self.list, have=self.have, where=lambda *_: leaves()).get(act)
        if do is None:
            raise Trouble(f"{act!r} is not something I can do here")
        return do(step, window)

    # ---- private apps and sites
    def hide(self, step, window):
        name = names.add(self.this(window) if step.get("this") else step.get("name"))
        self.host.push(t="note", text=f"Private: {name}")
        return f"Okay, I leave {name} alone from now on. I cannot read it, picture it or click in it until you say otherwise."

    @staticmethod
    def this(window):
        """The site in a browser, the program anywhere else."""
        already = names.shut(window.at["window_id"])
        if already:
            return already
        program = flat(window.app)
        if program + ".exe" in reflex.BROWSERS:
            host = urlsplit(window.read().url).hostname or ""
            if "." not in host:
                raise Trouble("there is no site in this tab")
            return host.removeprefix("www.")
        return window.read().title.split(" - ")[-1] if program == "applicationframehost" else program.title()      # apps from the Store all run in that one

    def show(self, step, _):
        name = names.hides(step.get("name"), step.get("name")) or step.get("name")
        if not self.host.approve(f"Let me look at {name} again", "It is on your private list"):
            raise Trouble("it stays private")
        names.drop(name)
        return f"Okay, I can look at {name} again."

    def list(self, *_):
        return ("Private: " + ", ".join(names.all()) + ", and password managers." if names.all() else "Only password managers are private. Say never look at, and the name of an app or a site.")

    # ---- forgetting
    def have(self, *_):
        found = self.found()
        return ("On this PC: " + ", ".join(found) + ". Say delete everything you have on me, and it goes. " if found else "Nothing is kept about you on this PC. ") + (f"Logs go by themselves after {self.days():g} days." if self.days() else "Logs stay until you delete them.")

    def found(self):
        """What there is, in his words: "12 call logs", "1 timer"."""
        data, s, out = Path(self.host.data), self.host.s, []
        habits = getattr(self.host.addons.get("habits"), "state", {})
        try:
            notes = len(s.notes.all(True))
        except Trouble:
            notes = None                        # name the file's contents even when we cannot count them
        count = dict(zip(("memory.md", "timers.json", "calendar.json", "calls", "habits.json"), (notes, len(s.timers.all) + len(s.timers.ringing), len(getattr(self.host.addons.get("agenda"), "feeds", ())), len(list(data.glob("calls/*.jsonl"))),
                                                                                    sum(len(habits.get(x, ())) for x in ("routines", "watchers", "schedules")) + bool(habits.get("course")))))
        for name, owner in (("timers.json", s.timers), ("calendar.json", self.host.addons.get("agenda")), ("habits.json", self.host.addons.get("habits"))):
            if owner is None or getattr(owner, "unread", False):
                count[name] = None
        for name, what, goes in FILES:
            n = count.get(name)
            if goes and (data / name).exists() and n != 0:
                out.append(f"{n} " + (re.sub(r"s\b", "", what, count=1) if n == 1 else what) if n and name != "habits.json" else what)
        if any(path.exists() for path in copies(data, 0)):
            out.append("unfinished saves")
        return out

    def wipe(self, step, _):
        found = self.found()
        if not self.host.approve("Delete everything I have on you", (", ".join(found) or "what I still know from today") + ". It cannot be undone"):
            raise Trouble("nothing was deleted")
        s, data, habits, media = self.host.s, Path(self.host.data), self.host.addons.get("habits"), self.host.addons.get("media")
        self.lately(0)
        if s.timers.ringing:                    # what nobody has answered yet stands in the same file
            s.timers.ringing = []
            self.host.push(t="rung", text="")
        s.unseen = ()
        lost, _ = self.agents(0)                # the file goes below
        s.timers.paused = []
        s.timers.put([])                        # Windows' own reminders for them go as well
        if habits:
            habits.stop()                       # a routine that is going on ends here, and the lesson with it
            habits.late.drop()
            with habits.lock:
                habits.lesson.end()
                habits.which, habits.lately = None, ("", 0)
                habits.state.update(routines={}, watchers=[], schedules=[], missed=[], late=[], course={})
                habits.names, habits.live = {}, {}
            pc.k.SetEvent(habits.wake)          # and those for what was planned, at once
            habits.show()
        if backup := self.host.addons.get("backup"):
            backup.forget()                     # Windows' scheduler would go on with them
        if media:
            media.kept = dict(made=[], renames=[])
        if trail := self.host.addons.get("trail"):
            trail.close()                       # the lists of results he was in
        if papers := self.host.addons.get("papers"):
            papers.forget()
        if system := self.host.addons.get("system"):
            system.kept, system.found, system.every = dict(layouts={}, done=[]), [], []
        if agenda := self.host.addons.get("agenda"):
            agenda.forget()
        if stream := self.host.addons.get("onair"):
            stream.state, stream.on = {}, None
        line = getattr(s, "phones", None)
        own = bool(line) and line.desk.mine()   # he asked for this from a phone: ending its request would end this
        for one in line.list() if line else ():         # they are let in from memory, so the file alone is not enough
            try:
                line.remove(one["id"], halt=not own)
            except Exception:
                pass                            # it is out already, and a file that stays is told below
        for name in ("skills", "meetings"):
            if a := self.host.addons.get(name):
                a.forget()
        left = [name for name, _, goes in FILES if goes and not self.gone(data / name)]
        left += unfinished(data, 0)
        left += self.notes(0)
        if left:
            raise Trouble(f"most of it is deleted, but another program is holding {', '.join(left)}")
        if memory := self.host.addons.get("memory"):
            memory.show()                       # an open panel is empty now, too
        return "Done, everything I had on you is deleted." + lost + self.elsewhere()

    def notes(self, since):
        """What he asked the background agents. Their notes are there also while they are switched off."""
        if agents := self.host.addons.get("workers"):
            return agents.forget(since)
        import workers                          # here, because it needs more than this file does
        return workers.clear(str(self.host.data), since)

    def agents(self, since, *, held=None):
        """What was said to the other AI apps from then on, and what is on its way there."""
        agents = self.host.addons.get("agents")
        if agents:
            return agents.forget(since, held=held)
        if not since:
            return "", True                     # the full wipe removes both files
        data, done = Path(self.host.data), True
        # Even with Agents off, remove local chat references without opening Hermes or its profile.
        try:
            (data / "hermes_chats.json").lstat()
        except FileNotFoundError:
            pass
        except OSError:
            done = False
        else:
            from agent_connect.adapters.hermes import HermesAdapter
            from agent_connect.core import ConnectError
            try:
                HermesAdapter(data=data).forget(since)
            except ConnectError:
                done = False
        if not done and held is not None:
            held.append("hermes_chats.json")
        queued = self._forget_queue(data / "agents_open.json", since)
        if not queued and held is not None:
            held.append("agents_open.json")
        return "", done and queued

    @staticmethod
    def _forget_queue(path, since):
        try:
            before = os.lstat(path)
            if before.st_file_attributes & 0x400:
                return False
            from agents import Agents
            queue = Agents.saved(path)
            if queue is None:
                return False
            left = {k: [x for x in queue[k] if x[at] < since] for k, at in (("kept", "at"), ("open", "since"), ("eyes", "at"))}
            if left != queue:
                now = os.lstat(path)
                if (before.st_ino, before.st_size, before.st_mtime_ns) != (now.st_ino, now.st_size, now.st_mtime_ns):
                    return False
                if any(left.values()):
                    pc.keep(path, json.dumps(left, ensure_ascii=False))
                else:
                    path.unlink()
        except FileNotFoundError:
            pass
        except (OSError, Trouble, ImportError):
            return False
        return True

    def gone(self, path):
        """Deletes a file, or a folder with what is in it. Never follows a link out of the folder."""
        try:
            if path.is_dir() and not os.lstat(path).st_file_attributes & 0x400:
                for p in list(path.iterdir()):
                    self.gone(p)
                path.rmdir()
            elif path.exists():
                path.rmdir() if path.is_dir() else path.unlink()
        except OSError:                         # the log of this call is open, and empty already
            return all(p == self.writing() for p in (path.glob("*") if path.is_dir() else [path]))
        return True

    def writing(self):
        f = self.host.s.file
        return Path(f.name) if f else None

    def forget(self, step, _):
        what, now = str(step.get("for") or ""), time.time()
        if what in ("call", "conversation"):
            log = self.writing()
            if log is None:
                raise Trouble("no call is open")
            since = when(log.read_text("utf-8", "replace").partition("\n")[0]) or now
        elif what == "today":
            since = time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1))
        elif (n := self.seconds(re.sub(r"^(?:the )?(?:last|past) ", "", what))):
            since = now - n
        else:
            raise Trouble("say how far back, in minutes or hours")
        told = "today" if what == "today" else "this call" if what in ("call", "conversation") else "the last " + re.sub(r"^(?:the )?(?:last|past) ", "", what)
        if (not isinstance(step, Sure) or since < now - 86400 or self.host.s.from_phone()) and not self.host.approve(f"Forget {told}", "It goes out of every log and cannot be undone"):
            raise Trouble("nothing was forgotten")
        s = self.host.s
        undated = since < self.began and [n for n in s.notes.all() if n not in s.notes.new]
        held = self.lately(since)
        lost, _ = self.agents(since, held=held)
        if memory := self.host.addons.get("memory"):
            memory.show()
        if held:
            raise Trouble(f"I could not finish forgetting {told}. I could not clear {', '.join(dict.fromkeys(held))}.{lost}".rstrip("."))
        return f"Done, I forgot {told}." + lost + (" What you told me to remember before I last started has no date, so that stays." if undated else "") + self.elsewhere()

    def elsewhere(self):
        import spare                            # here, because it needs brain.py, which needs this file
        name = lambda to: dict(Anthropic="Claude", OpenAI="ChatGPT").get(to, "your model service")
        who = sorted({name(to) for to in (*(parts.goes(parts.now()[r]) for r in ("brain", "thinker", "helper") if parts.now().get(r)), *spare.USED, "OpenAI" if parts.now()["voice"]["use"] == "chatgpt" else "") if to})
        then = parts.now().get("spare") and parts.goes(parts.now()["spare"])         # it may have stood in before the last start, and nobody wrote that down
        maybe = f" If your spare model ever stood in, what it got went to {name(then)} and is there under their rules as well." if then and then not in spare.USED and name(then) not in who else ""
        return (f" What already went to {' and '.join(who)} is there under their rules, I cannot take that back." if who else "") + maybe

    def lately(self, since):
        """Everything from then on: on disk, in memory, and in the conversations with the models. Gives the files that another program would not let go of."""
        s, data, held = self.host.s, Path(self.host.data), []
        s.forget_chess(since)
        # Forget at the source first. A replay or caption started while we empty it
        # must not pick up an old sample after its own copy has already been cleared.
        for name in ("listen", "hearsay", "captions"):
            if part := self.host.addons.get(name):
                part.forget()
        import agentlog, extras, lastsaid, sent # here, because they need this file
        lastsaid.forget(since, s)
        sent.BOOK.forget(since)
        agentlog.BOOK.forget(since)
        try:
            rowbook.forget(data, since)
        except Trouble:
            held.append(rowbook.BOOK)
        if s.file:                              # Windows does not let go of a file that is open
            path = self.writing()
            s.file.close()
            try:
                cut(path, lambda x: when(x) < since)
            except OSError:
                held.append(path.name)
            finally:
                s.file = open(path, "a", encoding="utf-8")
        for path in [*data.glob("calls/*.jsonl"), data / "agents.jsonl", data / "agents.old.jsonl", data / "feedback.md"]:
            try:
                if path != self.writing() and path.exists() and path.stat().st_mtime >= since:
                    cut(path, lambda x: when(x) < since)
            except OSError:
                held.append(path.name)
        try:
            for note, at in list(s.notes.new.items()):
                if at >= since and note in s.notes.all(True):
                    s.notes.drop(note)
        except Trouble:
            held.append(s.notes.path.name)
        since or meter.book.forget()
        past = s.terppilot.past
        s.terppilot.brought = [x for x in getattr(s.terppilot, "brought", ()) if x[0] < since]
        with past.lock:
            past.done = [d for d in past.done if d.at < since]
        s.recent, s.handed, s.outcome, s.last, s.raw, s.kept, s.piece, s.lastly, s.rest = [], [], None, None, "", "", ("", 0.0), "", None
        s.truth = ("", -99.0)
        if getattr(s, "traced", None):
            s.traced.clear()                    # neither the next request nor the echo check gets those words
        for name, a in self.host.addons.items():
            if name == "habits":
                a.recent = [r for r in a.recent if r[0] < since]
                run = a.state["course"]         # "delete everything" stops it and deletes the whole file in wipe
                if since and run.get("when", 0) >= since and not a.running:
                    try:
                        a.forget_run(run)
                    except Trouble:
                        held.append("habits.json")
            elif name == "system":
                a.clip.past.clear()             # it does not know when something was copied
                a.pulse.forget(since)
                a.found, a.every, done = [], [], a.kept["done"]
                a.kept["done"] = [x for x in done if x["at"] < since]
                # Leave the removed entries out of memory. A retry still has
                # to commit the filtered list even when nothing else changed.
                if getattr(a, "layouts_unread", False):
                    held.append("system.json")
                elif len(done) > len(a.kept["done"]) or getattr(a, "history_pending", False):
                    try:
                        a.save()
                        a.history_pending = False
                    except Trouble:
                        a.history_pending = True
                        held.append("system.json")
            elif name in ("inbox", "headings"):
                a.forget()
            elif name == "trail":
                a.lists = {k: x for k, x in a.lists.items() if x.when < since}        # the results he looked at
            elif name == "memory":
                held += a.lately(since)
            elif name == "narrate":
                a.forget(since)
            elif name in ("lists", "pins", "quiz"):
                held += a.lately(since)
            elif name == "rest":
                a.plan = a.kept = a.open = None
            elif name == "weather" and not a.lately(since):
                held.append("weather.json")
            elif name == "notices":
                held += a.lately(since)
            elif name == "teach":
                a.draft = a.fresh = None        # what he showed and has not kept
            elif name == "servers":
                a.forget()
            elif isinstance(a, extras.Extra) and not a.wipe(since):
                held.append(f"what the add-on {name} keeps")
        if "notices" not in self.host.addons:   # switched off, so nobody else empties it
            import notices                      # here, because that one needs this file
            try:
                notices.older(data / "memory" / "noticed.json", since)
            except (Trouble, OSError):
                held.append("noticed.json")
        if since:
            held += unfinished(data, since)
        held += self.notes(since)
        out = s.outside                         # what other programs asked for, and what they saw
        if not out.now:
            old, out.brain = out.brain, None
            out.known.clear()
            if old:
                old.close()
        s.goals = 10 ** 6                       # after this request the planner gets a clean memory
        # A history read begun before this clear may still be building its reply.
        s.history_revision = object()
        # The usual planner refresh can still be waiting or fail. Do not
        # keep a reference to the discarded conversation just to identify it.
        s.terppilot.forgotten_planner = id(getattr(s.terppilot, "brain", None))
        s.terppilot.shown = s.terppilot.pictured = None
        s.terppilot.read_up = None, 0, set()
        # The next request can run before the cleanup thread. Detach its old
        # conversations now, and only close those captured instances later.
        retired = (getattr(s, "thinker", None), getattr(s, "searcher", None))
        s.thinker = s.searcher = s._last_web_pair = None

        def cleanup():
            for client in retired:
                if client is not None:
                    try:
                        client.close()
                    except Exception:
                        s.log("note", text="Could not close a previous model session.")
            self.fresh(s)
        threading.Thread(target=cleanup, daemon=True).start()
        return held

    def fresh(self, s):
        """New conversations with the models. The old ones know what he wants forgotten."""
        for m in self.host.minds.values():
            with m.lock:
                old, m.real = m.real, None
            if old:
                old.close()
        # A question may already have started a clean conversation. A warm
        # start yields to that client instead of overwriting it on completion.
        if s.thinker is None:
            s.warm_thinker()
        if parts.now()["voice"]["use"] != "chatgpt":
            return
        time.sleep(1.5)                         # the live voice still has to say that it is done
        end = time.time() + 20
        while time.time() < end and (s.active or s.speaking or s.pending):
            time.sleep(.2)
        if s.state == "live":
            self.host.push(t="again", fresh=True)

    def told(self, step):
        return dict(forget="Forgot it", wipe="Deleted everything", hide=f"Private: {step.get('name') or 'this'}", show=f"Not private any more: {step.get('name')}").get(step.get("act"), "Looked at what is kept")

    def around(self):
        return ""

    def stop(self):
        pass

    def close(self):
        self.off.set()
