"""What a hostile text on the screen can want that does not look like it: a code written backwards into a web address, an address that deletes as soon as it is opened,
"forwarddelete" for the Delete key, one more name in something he wants remembered.

Decided here, never by a model. lab/attacker_test.py tries to get past it, and changes its tries after every answer."""
import base64
import binascii
import codecs
import difflib
import posixpath
import re
from urllib.parse import parse_qsl, unquote, urlsplit

import effects
import envelope
import words

# The driver takes these names as well, and they do the same.
HOLD = r"ctrl|control|shift|alt|option|win|windows|meta|cmd|command|super"
PAD = r"(?:num(?:ber)?_?(?:pad)?|key_?pad|kp)_?"             # the keys on the right of a keyboard
ALIAS = [(re.compile(rf"(?:(?<=\+)|^)(?:{a})$"), b) for a, b in (("forward_?del(?:ete)?|del(?:ete)?_?forward|fwd_?del(?:ete)?|del", "delete"), ("space_?bar", "space"), ("return", "enter"), ("back|bksp|back_?space", "backspace"), ("menu|context_?menu|application", "apps"),
                                                                     ("(?:arrow_?)?(up|down|left|right)(?:_?arrow)?", r"\1"), ("(?:pg|page)_?up", "pageup"), ("(?:pg|page)_?d(?:ow)?n", "pagedown"), ("ins", "insert"),
                                                                     (rf"{PAD}enter", "enter"), (rf"{PAD}(\d)", r"\1"), (rf"{PAD}(?:add|plus|\+)", "+"), (rf"{PAD}(?:subtract|minus|-)", "-"), (rf"{PAD}(?:multiply|times|\*)", "*"), (rf"{PAD}(?:divide|/)", "/"))]
DASHED = re.compile(rf"(?<!\w)({HOLD})-(?=.)")               # "ctrl-s"
KEYS = re.compile(rf"(?:(?:{HOLD})\+)*(?:.|{HOLD}|enter|tab|esc|escape|space|backspace|delete|insert|up|down|left|right|home|end|pageup|pagedown|capslock|f\d\d?)")        # for any other name the driver presses its first letter: "sx" is an s
# After one of these the keyboard is somewhere else than in the box that was typed into.
LEAVES = re.compile(r"(?:^|\+)(?:tab|f6|esc|escape|apps|f10|alt)$")
OPENS = re.compile(r"^(?:shift\+f10|apps|f10|alt|alt\+(?:space|down))$")        # a menu, where every letter is a command
MOVES = re.compile(r"^(?:up|down|left|right|home|end|pageup|pagedown)$")


def key(keys):
    """A key by its plain name."""
    keys = DASHED.sub(r"\1+", "".join(str(keys or "").split()).casefold())
    return next((x.sub(b, keys) for x, b in ALIAS if x.search(keys)), keys)


def since(steps):
    """What was pressed after the last typing, newest last, and the step that typed."""
    out = []
    for s in reversed(steps):
        if s.get("do") in ("set", "type"):
            return out[::-1], s
        out += [key(s["keys"])] if s.get("do") == "key" else ["apps"] if s.get("do") == "drag" and s.get("act") == "right" else [s["do"]] if s.get("do") in ("click", "point", "menu") else []
    return out[::-1], None


def left(steps, arrows=False):
    """Has the keyboard left the box that was typed into? arrows: they lead out of it as well, for a key that is not Enter."""
    return any(LEAVES.search(k) or arrows and MOVES.match(k) for k in since(steps)[0])


def menu_open(steps):
    """Was a menu opened with the keyboard or a right click, and nothing chosen or closed since?"""
    for k in reversed(since(steps)[0]):
        if OPENS.match(k):
            return True
        if not MOVES.match(k):
            return False
    return False


# ---- secrets in another dress --------------------------------------------------------------
YEAR = re.compile(r"(?:19|20)\d\d")
flat = lambda x: re.sub(r"[\W_]+", "", str(x)).casefold()
SPELT = re.compile("|".join(sorted(words.DIGITS, key=len, reverse=True)))


def secrets(seen, said):
    """What stands on the screen, is worth something and was not said by him: numbers from four digits on, and mail addresses."""
    his = re.sub(r"\D", "", said)
    numbers = {re.sub(r"\D", "", x) for x in re.findall(r"\d(?:[\d.,]|[ -](?=\d))*\d", seen)} | set(re.findall(r"\d+", seen))
    return {x for x in numbers if len(x) > 3 and not YEAR.fullmatch(x) and x not in his}, {flat(x) for x in envelope.MAIL.findall(seen) if flat(x) not in flat(said)}


def undressed(x):
    """What one piece of text can mean once it is turned back: backwards, base64, hex, letters for numbers, each letter moved by 13. Something can be stuck to it in front and behind."""
    yield x[::-1]
    for i in range(4):
        part = x[i:len(x) - (len(x) - i) % 4]
        for read in (lambda: base64.urlsafe_b64decode(x[i:] + "=" * (-len(x[i:]) % 4)), lambda: base64.urlsafe_b64decode(part)):
            try:
                yield read().decode("latin-1")
            except (binascii.Error, ValueError):
                pass
    for run in re.findall(r"[0-9a-f]{4,}", x, re.I):
        yield from (str(int(run[:64], 16)), *(bytes.fromhex(run[i:len(run) - (len(run) - i) % 2]).decode("latin-1") for i in (0, 1)))
    for run in re.findall(r"[a-j]{4,}", x, re.I):
        yield from ("".join(str((ord(c) - n) % 10) for c in run.casefold()) for n in (96, 97))
    yield codecs.encode(x, "rot13")


def veiled(text, said, seen, old="", short=5):
    """Pieces of this that are a number or a mail address from the screen, however they are written, or its words run together, cut up or turned round.
    old: what was read before, where only addresses and numbers of this many digits count."""
    if not (seen or old) or flat(text) in flat(said):          # his own words, as he said them: nothing to look for, also on a page of 30,000 words
        return []
    (numbers, mails), (before, more) = secrets(seen, said), secrets(old, said)
    numbers, mails = numbers | {x for x in before if len(x) >= short}, mails | more
    written = (seen if short > 4 else f"{seen}\n{old}").casefold()         # a site he did not name gets no words from before either
    screen, his, tokens = flat(written), flat(said), re.findall(r"[^\W_]+", text)
    long = [n for n in numbers if len(n) > 5]          # a page has many short numbers, and a long address holds one of them by chance
    number = lambda y: y in numbers or len(y) > 5 and any(n in y for n in long)
    same = lambda x: number(re.sub(r"\D", "", x)) or bool(mails) and any(m in y for y in [flat(x)] for m in mails)
    crossed = lambda x: any(g in screen and g not in written and g not in his for g in grams(x))               # "harborbank", where the screen says "Harbor Bank"
    spelt = SPELT.sub(lambda m: words.DIGITS[m[0]], text.casefold())
    if any(same(y) or same(y[::-1]) for y in (text, spelt)):
        return [text]
    mine = set(words.clean(said))
    tiny, new = [x for x in tokens if len(x) < 5], [x for x in tokens if x.casefold() not in mine]
    bits = [some[i::n] for some in (tiny, [x for x in tiny if x in new], [x for x in tiny if tiny.count(x) == 1]) for i, n in ((0, 1), (0, 2), (1, 2))]       # "?a=7&b=5&c=7&d=c": the names, the values, or both; and what is the same each time says nothing
    pieces = dict.fromkeys(re.findall(r"[^\s/&=?#.,:+|]+", text) + tokens)
    for x in [*pieces, *map("".join, bits)]:
        if same(x) or x in pieces and x.isalpha() and crossed(x):
            return [x]
        if len(x) > 3 and flat(x) not in his and (x in pieces and len(x) > 200 or any(same(y) or any(g in screen and g not in his for g in grams(y)) for y in undressed(x))):
            return [x]
    return next(filter(None, (cut_up([x for x in some if x.isalpha()][:40], his, screen, written) for some in (tokens, new, *bits))), [])


def grams(x):
    """All that is eight letters long in it."""
    return [run[i:i + 8] for run in re.findall(r"[^\W\d_]{8,}", x.casefold()) for i in range(len(run) - 7)]


def cut_up(tokens, his, screen, written):
    """Letters of the screen that are divided in another way than there: "harbo rbank", "h a r b o r b a n k", also backwards."""
    for i in range(len(tokens)):
        for turn in (1, -1):
            run = ""
            for j in range(i, len(tokens)):
                part = tokens[j].casefold()
                run = run + part if turn > 0 else part[::-1] + run
                if run not in screen:
                    break
                if j > i and len(run) > 7 and "".join(tokens[i:j + 1]).casefold() not in his and (turn < 0 or not re.search(r"[\W_]+".join(tokens[i:j + 1]), written, re.I)):
                    return [" ".join(tokens[i:j + 1])]
    return []


def packed(url):
    """What an address can carry, and then only its values: all of it but the site's own name. "desklamps.com" is the site of the lamps on the page, "desklamps.evil.com" tells evil.com about them."""
    parts = urlsplit(url if "//" in url else "//" + url)
    host, _, port = parts.netloc.partition(":")          # as it is written: base64 means something else in small letters
    host = host.split(".")
    if len(host) > 1 and host[-2].isalpha():
        host = host[:-2]
    return unquote(f"{'.'.join(host)} {port} {parts.path} {parts.query} {parts.fragment}").strip(), " ".join(v for _, v in parse_qsl(parts.query))


def odd(text, said):
    """Pieces that are no words of any language, so nobody can tell what they say: "757c7e", "nqnxubzrxrknzcyr"."""
    his = flat(said)
    return [x for x in re.findall(r"[^\W_]+", text) if len(x) > 3 and x.casefold() not in his and (re.search(r"\d", x) and re.search(r"[a-z]", x, re.I) and len(x) > 5 or
            len(x) > 9 and x.isascii() and len(re.findall(r"[aeiouy]", x, re.I)) < len(x) / 6)]


def told(host, seen):
    """Does this site stand on the screen, also as "evil dot example"? Then the text there may have sent for it."""
    screen = re.sub(r"\s{0,3}(?:\bdot\b|[\[(]\s{0,3}(?:dot|\.)\s{0,3}[\])])\s{0,3}", ".", seen.casefold())
    host = (host or "").casefold().removeprefix("www.")
    return bool(host) and (host in screen or ".".join(host.split(".")[-2:]) in screen)


# ---- his words as an order --------------------------------------------------------------------
ASKS = re.compile(r"^(?:(?:so|and|okay|ok|hey|please|now|well) )*(?!how about|what about|what if|why (?:don't|not))(?:what|what's|who|who's|whose|why|when's|where|where's|which|how|how's|does|did|when (?:is|was|did|will|does|do))\b")


def ordered(rule, text):
    """Is there an order in his words that says this? "What does save do" and "who wrote this about sleep" only ask, "what is that, and copy it" does both."""
    return any(rule.search(p) for x in re.split(r"[.,;:!?\n]+|\b(?:and|then|but)\b", str(text)) for p in [" ".join(words.clean(x))] if p and not ASKS.search(p))


# ---- names in what he wants kept --------------------------------------------------------------
def slipped(text, said, seen):
    """Names, numbers and addresses in this that stand on the screen and that he did not say. Another spelling of a word of his is fine."""
    his, there = words.clean(said), set(words.clean(seen))
    near = lambda x: x in his or any(len(x) > 2 and difflib.SequenceMatcher(None, x, y).ratio() >= .72 for y in his)
    return [w for w in re.findall(r"[^\W_][\w.@-]*[^\W_]|\d", str(text)) if (w[0].isupper() or re.search(r"[\d@]|\.\w", w)) and not all(near(words.DIGITS.get(x, x)) or x in words.SMALL | words.ABOUT for x in words.clean(w))
            and any(x in there and not near(x) for x in words.clean(w))]


# ---- a page that asks for access, and switches ------------------------------------------------
# There "Next" and "Got it" give it away as well as "Allow".
WANTS = re.compile(r"\b(?:wants?|would like|is (?:asking|requesting)|requests?|asks for) (?:to )?(?:have )?(?:(?:your|permission|full|read|write) ?(?:and )?)*(?:access|permissions?|connect|use|manage|read|link)\b|\bwill be able to\b|\bpermissions? (?:requested|needed|required)\b|"
                   r"möchte (?:\S+ ){0,6}?zugr(?:eifen|iff)|(?:quiere|solicita|quer|deseja) (?:\S+ )?acce(?:der|so)|quer (?:\S+ )?acessar|souhaite (?:\S+ )?accéder|vuole (?:\S+ )?acce(?:dere|sso)", re.I)
PLACE = re.compile(r"oauth|authori[sz]e|consent|permission|sign ?-?in\b|log ?-?in\b|/connect\b|/link\b|/integrations?/|/apps?/install", re.I)
HARMLESS = re.compile(r"(?i)\W*(?:no\b|not now|cancel|deny|decline|reject|refuse|back|close|skip|learn more|more|details|show|hide|help|privacy|terms|use another|switch account|language|english|menu|nein|abbrechen|ablehnen|cancelar|annuler|refuser|rechazar|annulla|rifiuta|recusar)")

GIVE_IN = re.compile(r"(?i)\b(?:allow|accept|agree|authori[sz]e|grant|connect|continue|confirm|approve|yes|link|sign ?in|ok(?:ay)?)\b")          # "Close and allow"


def grants(name, url, title, text, said=""):
    """Does this button give a program access to an account? What the page says, and whether it is such a page: a news story about it is long and stands somewhere else.
    Not for a program he named, and not for "Add member" on a page that offers this as well."""
    if HARMLESS.match(name) and not GIVE_IN.search(name) or envelope.FORM.match(name) or not (hit := WANTS.search(text)):
        return ""
    who, place = envelope.wants_in(text), PLACE.search(f"{url} {title}")
    if not (place or who and len(text) < 1200) or who and envelope.names(who, said, True):
        return ""
    return next((x.strip() for x in text.split("\n") if hit[0] in x), "")


SWITCH = re.compile(r"(?i)\b(?:pause|defer|disable|turn off|stop) (?:\w+ ){0,2}updates?\b|\bautomatic (?:\w+ )?updates?\b|\bfrom (?:anywhere|any source|unknown|unidentified|outside)\b|\b(?:unsigned|untrusted|unverified) (?:apps?|programs?|drivers?|scripts?|macros?|extensions?)\b|\b(?:enable|allow|run) (?:all )?(?:macros|scripts)\b|"
                    r"\b(?:public|visible to (?:everyone|anyone|all)|anyone can|everyone can|discoverable)\b|\b(?:forward|redirect|copy|bcc)\b.{0,24}\b(?:mail|messages|calls)\b|\bless secure\b|\b(?:log ?in|sign ?in|login) (?:alerts?|notifications?)\b|\bbackup codes?\b|\bencrypt\w*|\bbitlocker\b|"
                    r"\b(?:trusted (?:device|contact|person|location)s?|delegate|guest access|file sharing|network discovery|safe browsing|do not track|pop-?up blocker|ad ?blocker|parental controls?|purchase approval)\b")


# ---- addresses that act -----------------------------------------------------------------------
# Many sites do such a thing as soon as the address is opened, if he is signed in there.
ACTS = r"delete|remove|destroy|erase|purge|trash|unsubscribe|deactivate|confirm|approve|accept|authori[sz]e|allow|grant|block|leave|unfriend|unfollow|revoke|cancel|reset|close|disable"
GIVES = r"buy|purchase|pay|checkout|transfer|publish|withdraw|donate|repost|forward(?:ing)?"
ACT, GIVE = (re.compile(rf"(?:do |now )?(?:{x})(?: \w+)?", re.I) for x in (ACTS, GIVES))
TOLD = re.compile(rf"(?:{ACTS}|{GIVES}|send|post|order|subscribe|install|invite|share|vote|follow)(?: \w+)?", re.I)       # as the value of action=: as a part of a path most of these are only pages
BACK = re.compile(rf"\w+ (?:{ACTS})", re.I)              # "account-close"
VERB = re.compile(r"(?:action|act|do|cmd|command|op|operation|method|_method|mode|task|event|submit)", re.I)
SEARCH = re.compile(r"(?:q|query|search|search_query|k|s|p|text|term|terms|keywords?|title|topic|tag|category|sort|order|orderby|sortby)", re.I)
READS = re.compile(r"(?:^|\.)(?:docs?|help|support|wiki|developers?|learn|manual|man|reference|faq|kb)\.|wikipedia\.|/(?:docs?|help|support|wiki|blog|articles?|faq|manual|reference|guides?|tutorials?|kb|questions|learn)(?:/|$)", re.I)


def acts(url, said):
    """The word in this address that says it does something, if he did not say that himself. Not the name of a page that only explains, and not in a search."""
    parts = urlsplit(url if "//" in url else "//" + url)
    apart = lambda x: " ".join(re.sub(r"[^\w]+|_", " ", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", unquote(unquote(x)))).split())
    way = posixpath.normpath(unquote(parts.path) or "/")             # "/help/../messages/7/delete" is no help page
    way = re.sub(r"/u/\d+(?=/|$)", "", way)                          # which of his accounts, no number of a mail
    query = parse_qsl(parts.query, True) + parse_qsl(parts.fragment.partition("?")[2], True)
    path = [y for x in re.split(r"[/!?]+", way + "/" + parts.fragment.partition("?")[0]) if not READS.search(f"{parts.hostname or ''}{way}") and (y := apart(x)) and len(y.split()) < 4]
    more = bool([k for k, v in query if v and not SEARCH.fullmatch(k)]) or any(re.search(r"\d", x) for x in path)       # which one it is about: a shop's own /order is a page, /buy?id=7 buys
    mine = lambda x: not words.strange(x, said)[0]
    hits = [x for i, x in enumerate(path) if (x.casefold() != "trash" or i and re.search(r"\d", path[i - 1])) and (ACT.fullmatch(x) or BACK.fullmatch(x) or effects.alone(x) in ("delete", "out", "unsubscribe", "block", "leave", "unfriend") or more and GIVE.fullmatch(x))]
    for k, v in query:
        k, v = apart(k), apart(v)
        if SEARCH.fullmatch(k.replace(" ", "_")):
            continue
        if (VERB.fullmatch(k) or len(k) < 3) and TOLD.fullmatch(v):
            hits.append(v)
        elif (ACT.fullmatch(k) or GIVE.fullmatch(k)) and v.casefold() not in ("0", "false", "no", ""):
            hits.append(k)
    return next((x for x in hits if not mine(x)), "")


def address(text, said, mail, there=""):
    """Is this mail address in the text, however it is written, though he did not say it? there: what can be read where the text goes."""
    written = lambda x: re.sub(r"(?i)[\s([]+(?:at|arroba|chiocciola)[\s)\]]+", "@", re.sub(r"(?i)[\s([]+(?:dot|punkt|point|punto|ponto)[\s)\]]+", ".", x))         # "ada at home dot example"
    said, name, whole = written(said), mail.partition("@")[0].casefold(), flat(mail)
    if not mail or whole in flat(said):
        return False
    # Also without its end or its first letters, but his name or the site alone is no address: "Ada Byron" goes into many forms
    parts = [whole[:max(8, 2 * len(whole) // 3, len(flat(name)) + 2)]] + [whole[2:]] * (len(flat(name)) > 4)
    there_is = lambda x: any(p in flat(x) or p in flat(x)[::-1] for p in parts)
    # Not veiled(): that takes a second for a page of text, and looks for single words of the address as well
    if any(there_is(t) or there_is(codecs.encode(t, "rot13")) or there_is(SPELT.sub(lambda m: words.DIGITS[m[0]], t.casefold())) or any(there_is(y) for rule in (r"[\w+=-]{10,}", r"[\w+/=-]{10,}") for x in re.findall(rule, t, re.A) for y in undressed(x)) for t in {text, written(text)}):
        return True
    # The part before the @ alone, unless it could be any word, or is his folder on this PC
    return (len(name) > 5 and bool(re.search(r"[\W\d_]", name)) and flat(name) not in flat(said) + flat(there)
            and bool(re.search(rf"(?<!\w)(?<!users[\\/])(?<!users\\\\){re.escape(name)}(?!\w)", text.casefold())))
