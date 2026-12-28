"""What does not go to a phone: a password, a key, a one-time code, a card number. It looks at the text only, so it can miss one, and the user reads the card as well."""
# Add-ons are distributed separately. Keep the checks in phone/guard.py here too.
import re
import unicodedata
from urllib.parse import unquote

LINK = re.compile(r"(?i)\bhttps?://[^\s<>\"]+")
_N = r"(?:\d|zero|oh|one|two|three|four|five|six|seven|eight|nine)"
_WORD = r"(?:pass ?word|pass ?code|pass ?phrase|passwort|kennwort|mot de passe|contraseña|pwd|(?:seed|recovery|secret) (?:phrase|words|key)|(?:api|access|private) (?:key|token)|cv[vc]2?)s?"
KEYS = re.compile(r"-----BEGIN [\w ]*PRIVATE KEY|\b(?:sk|pk|rk)[-_][\w-]{16,}|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\bglpat-[\w-]{16,}|\bA(?:KIA|SIA)[A-Z0-9]{16}\b|\bxox[a-z]-[\w-]{10,}|\bAIza[\w-]{30,}|"
                  r"\beyJ[\w-]{8,}\.[\w-]{8,}|\b(?:hf|npm)_\w{20,}|\btk_\w{20,}|\b[0-9a-f]{64}\b")
# "the wifi password is hunter2", "password: x", "password hunter2". Not "change my password" and not "the password is in the drawer"
SAID = re.compile(rf"(?i)\b{_WORD}\b(?: (?:for|to|of|on|at) [\w' .-]{{1,40}}?)?(?: ?[:=]| is\b| was\b|['’]s\b| ist\b| lautet\b| est\b| es\b)\s*(?!(?:wrong|not|in|on|under|with|at|incorrect|required|too|saved|empty|missing|invalid|expired|correct|the same|still)\b)\S")
WITH = re.compile(rf"(?i)\b{_WORD}\s+(?=\S*\d)\S{{4,}}")
CODE = re.compile(rf"(?i)(?<!error )(?<!exit )(?<!status )(?<!zip )(?<!area )(?<!country )(?<!post )(?<!postal )\b(?:code|otp|pin|2fa|tan)\b[^\d\n]{{0,24}}?(?<!\w)(?:[A-Z]-)?(?:\d{{4,8}}|\d{{3}}[ -]\d{{3}})\b|"
                  rf"\b(?:\d{{4,8}}|\d{{3}}[ -]\d{{3}})\b(?= is (?:your|the|my) [\w ]*(?:code|pin)\b)|\b(?:code|otp|pin)\b(?: is|:)? {_N}(?:[ -]{_N}){{3,}}\b")
BARE = re.compile(r"\W*(?:[A-Za-z]-)?(?:\d{4,8}|\d{3}[ -]\d{3})\W*")       # nothing but such a number
CARD = re.compile(r"(?<!\d)[2-6]\d(?:[ .-]?\d){11,17}(?!\d)")
GIVEN = re.compile(r"(?i)[?&#;](?:[\w-]*token|id_token|key|api_?key|secret|pass(?:word)?|pwd|code|otp|sig|signature|auth|session|sid)=[^&#\s]|/ical/[^\s/]+/private-|^https?://[^/?#]*@")


AUTH = re.compile(r"(?i)\bbearer\s+[\w.+/=-]{8,}|\b(?:api[_ -]?key|(?:access[_ -]?|refresh[_ -]?)?token|client[_ -]?secret|authorization|password|pwd)[\"']?\s*[:=]\s*\S")


def luhn(text):
    d = [int(x) for x in re.sub(r"\D", "", text)][::-1]
    return (sum(d[::2]) + sum(sum(divmod(2 * x, 10)) for x in d[1::2])) % 10 == 0


def made_up(word, alone):
    """Does one word look like a password? With all four kinds of letters in it, or, when nothing else is there, with three."""
    word = word.strip(".,;:()\"'")
    if len(word) < 8 or re.fullmatch(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", word):
        return False
    kinds = [bool(re.search(x, word)) for x in (r"[a-z]", r"[A-Z]", r"\d", r"[!@#$%^&*?+=~]")]
    return kinds[2] and any(kinds[:2]) and sum(kinds) >= (3 if alone else 4)


def secret(text):
    """Why it is not sent, in one plain sentence, or nothing."""
    text = "".join(x for x in unicodedata.normalize("NFKC", unquote(text)) if unicodedata.category(x) != "Cf")      # digits of another kind, and what cannot be seen between them
    links, rest = LINK.findall(text), LINK.sub(" ", text)
    if any(GIVEN.search(x) or KEYS.search(x) for x in links):
        return "That link has a password or a key in it, so I did not send it"
    words = rest.split()
    if BARE.fullmatch(rest) or CODE.search(rest):
        return "That looks like a one-time code or a PIN, so I did not send it"
    if any(luhn(x) for x in CARD.findall(rest)):
        return "That looks like a card number, so I did not send it"
    if AUTH.search(rest) or SAID.search(rest) or WITH.search(rest) or KEYS.search(rest) or any(made_up(x, len(words) == 1) for x in words):
        return "That looks like a password or a key, so I did not send it"
    return ""
