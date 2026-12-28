"""Passwords, keys, card numbers and codes: never kept in a note, and taken out before a line of the history is written."""
from __future__ import annotations

import re

GONE = "(not kept)"
KEYS = re.compile(r"-----BEGIN [\w ]*PRIVATE KEY-----.*?(?:-----END [\w ]*-----|$)|\b(?:sk|pk|rk)[-_][\w-]{16,}|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\bglpat-[\w-]{16,}|\bA(?:KIA|SIA)[A-Z0-9]{16}\b|"
                  r"\bxox[a-z]-[\w-]{10,}|\bAIza[\w-]{30,}|\beyJ[\w-]{8,}\.[\w-]{8,}(?:\.[\w-]*)?|\b(?:hf|npm)_\w{20,}|(?<=bearer )[\w.~+/=-]{12,}|\b[0-9a-f]{64}\b|(?<=://)[^/\s:@]+:[^/\s@]+(?=@)", re.I | re.S)
SETS = re.compile(r"(?i)\b(\w*(?:secret|token|passw(?:or)?d|api_?key|access_?key|private_?key)\w*[\"']?\s?[=:]\s?[\"']?)(?=[^\s\"']*\d)[^\s\"']{8,}")
LINK = re.compile(r"(?i)([?&#](?:access_token|token|id_token|key|api_?key|secret|password|pwd|code|sig|signature|auth|session)=)[^&#\s\"]+")
CARD = re.compile(r"(?<![\d.])[2-6]\d(?:[ -]?\d){11,17}(?![\d.])")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b", re.I)
SOCIAL = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_N = r"(?:\d|zero|oh|one|two|three|four|five|six|seven|eight|nine)"
_NOT = "".join(f"(?<!{w} )" for w in "error exit status zip area country post postal".split())
CODE = re.compile(rf"(?i){_NOT}\b((?:code|otp|pin|passcode|verification|2fa)\b[^\d\n]{{0,24}}?\b)(?:\d{{4,8}}|\d{{3}}[ -]\d{{3}})\b|\b\d{{4,8}}\b(?= is (?:your|the|my) [\w ]*(?:code|pin)\b)")
THING = r"(?:password|passcode|passphrase|passwort|kennwort|contraseña|mot de passe|(?:seed|recovery|secret) (?:phrase|words)|(?:secret|private|api) key|security code|cv[vc]|(?:credit |debit |bank )?card number|account number|social security number)s?"
SAID = re.compile(rf"(?i)\b({THING}(?: (?:for|to|of|on) [\w' .]{{1,30}}?)?(?: is| was| are|'s|:| =| should be| ist| es| est)|{_NOT}\b(?:pin|code)(?: (?:for|to|of|on) [\w' ]{{1,30}}?)?(?: is|:| =)(?= ?{_N}))"
                  r"(?!\s*(?:wrong|not|in|on|incorrect|required|too|saved|empty|missing|invalid|expired|correct|the same|there|being|hidden|stored|written)\b)\s*[^\n]+?(?=[.!?](?:\s|$)|[\"\n]|$)")
WITH = re.compile(r"(?i)\b((?:password|passcode|passphrase)(?: to| as| with)? )(?=[^\s\"]*\d)[^\s\"]{4,}")
INTO = re.compile(r"(?i)\b((?:type|enter|put|write|fill in|paste|set)\b )[^\n]{1,80}?( (?:in|into|as|for|to)\b[^\n.]{0,24}?\b(?:password|passcode|pin|cv[vc]|security code|card number|one[- ]time code|verification code)\b)")


def luhn(text: str) -> bool:
    d = [int(x) for x in re.sub(r"\D", "", text)][::-1]
    return 13 <= len(d) <= 19 and (sum(d[::2]) + sum(sum(divmod(2 * x, 10)) for x in d[1::2])) % 10 == 0


def iban(text: str) -> bool:
    t = text.replace(" ", "").upper()
    return 15 <= len(t) <= 34 and t.isascii() and int("".join(str(int(x, 36)) for x in t[4:] + t[:4])) % 97 == 1


def scrub(text: str) -> str:
    """The same text without what nobody should find in a file."""
    text = SETS.sub(r"\1" + GONE, LINK.sub(r"\1" + GONE, KEYS.sub(GONE, text)))
    text = CARD.sub(lambda m: GONE if luhn(m[0]) else m[0], SOCIAL.sub(GONE, IBAN.sub(lambda m: GONE if iban(m[0]) else m[0], text)))
    text = WITH.sub(r"\1" + GONE, INTO.sub(r"\1" + GONE + r"\2", SAID.sub(r"\1 " + GONE, text)))
    return CODE.sub(lambda m: (m[1] or "") + GONE, text)


def secret(text: str) -> bool:
    return scrub(text) != text
