"""Which currency a word means, and which amount: "40 dollars", "$12.50", "two and a half million yen". Certain, or nothing."""
import re
from decimal import Decimal

# Those with a rate of the European Central Bank: code: (one, many, the words for it)
COINS = {
    "EUR": ("euro", "euros", "euro euros"), "USD": ("US dollar", "US dollars", "us/american/u.s. dollar/dollars/buck/bucks"), "GBP": ("British pound", "British pounds", "pound/pounds quid sterling british/uk/english pound/pounds"),
    "JPY": ("Japanese yen", "Japanese yen", "yen japanese yen"), "CHF": ("Swiss franc", "Swiss francs", "franc/francs swiss franc/francs"), "CNY": ("Chinese yuan", "Chinese yuan", "yuan renminbi rmb chinese yuan"),
    "CAD": ("Canadian dollar", "Canadian dollars", "canadian dollar/dollars"), "AUD": ("Australian dollar", "Australian dollars", "australian dollar/dollars"), "NZD": ("New Zealand dollar", "New Zealand dollars", "new_zealand dollar/dollars"),
    "HKD": ("Hong Kong dollar", "Hong Kong dollars", "hong_kong dollar/dollars"), "SGD": ("Singapore dollar", "Singapore dollars", "singapore dollar/dollars"),
    "SEK": ("Swedish krona", "Swedish kronor", "kronor swedish krona/kronor/kroner/crown/crowns"), "NOK": ("Norwegian krone", "Norwegian kroner", "norwegian krone/kroner/crown/crowns"),
    "DKK": ("Danish krone", "Danish kroner", "danish krone/kroner/crown/crowns"), "ISK": ("Icelandic krona", "Icelandic kronur", "icelandic krona/kronur/kroner/crown/crowns"), "CZK": ("Czech koruna", "Czech koruna", "koruna korunas czech koruna/korunas/crown/crowns"),
    "PLN": ("Polish zloty", "Polish zloty", "zloty zlotys złoty polish zloty/zlotys"), "HUF": ("Hungarian forint", "Hungarian forints", "forint forints hungarian forint/forints"), "RON": ("Romanian leu", "Romanian lei", "lei romanian leu/lei"),
    "TRY": ("Turkish lira", "Turkish lira", "lira liras turkish lira/liras"), "ILS": ("Israeli shekel", "Israeli shekels", "shekel shekels israeli shekel/shekels"), "INR": ("Indian rupee", "Indian rupees", "rupee rupees indian rupee/rupees"),
    "IDR": ("Indonesian rupiah", "Indonesian rupiah", "rupiah indonesian rupiah"), "KRW": ("South Korean won", "South Korean won", "won korean/south_korean won"), "THB": ("Thai baht", "Thai baht", "baht thai baht"),
    "MYR": ("Malaysian ringgit", "Malaysian ringgit", "ringgit malaysian ringgit"), "PHP": ("Philippine peso", "Philippine pesos", "philippine/filipino peso/pesos"), "MXN": ("Mexican peso", "Mexican pesos", "mexican peso/pesos"),
    "BRL": ("Brazilian real", "Brazilian reais", "reais brazilian real/reais/reals"), "ZAR": ("South African rand", "South African rand", "rand rands south_african rand/rands")}
# Those people ask for and the bank has none for, so that this can be said by name
NONE = {"RUB": ("Russian roubles", "ruble/rubles rouble/roubles russian ruble/rubles/rouble/roubles"), "BTC": ("bitcoin", "bitcoin bitcoins"), "ETH": ("ether", "ethereum ether"), "ARS": ("Argentine pesos", "argentine/argentinian peso/pesos"),
        "CLP": ("Chilean pesos", "chilean peso/pesos"), "COP": ("Colombian pesos", "colombian peso/pesos"), "TWD": ("Taiwan dollars", "taiwan/taiwanese dollar/dollars"), "UAH": ("Ukrainian hryvnia", "hryvnia hryvnias ukrainian hryvnia"),
        "VND": ("Vietnamese dong", "dong vietnamese dong"), "EGP": ("Egyptian pounds", "egyptian pound/pounds"), "PKR": ("Pakistani rupees", "pakistani rupee/rupees"), "LKR": ("Sri Lankan rupees", "sri_lankan rupee/rupees"),
        "AED": ("Emirati dirhams", "emirati/uae dirham/dirhams"), "SAR": ("Saudi riyals", "saudi riyal/riyals"), "MAD": ("Moroccan dirhams", "moroccan dirham/dirhams"), "BGN": ("Bulgarian lev", "lev leva bulgarian lev/leva"), "NGN": ("Nigerian naira", "naira nigerian naira")}
UNSURE = {"crowns": "Swedish, Norwegian, Danish or Czech crowns", "pesos": "Mexican or Philippine pesos"}
UNSURE |= {w: UNSURE["crowns"] for w in ("crown", "krona", "krone", "kroner", "kronas")} | {"peso": UNSURE["pesos"]}
SIGNS = {"us$": "usd", "c$": "cad", "ca$": "cad", "a$": "aud", "au$": "aud", "nz$": "nzd", "hk$": "hkd", "s$": "sgd", "r$": "brl", "$": "dollars", "€": "eur", "£": "gbp", "¥": "jpy", "₹": "inr", "₩": "krw", "₺": "try", "₪": "ils", "₱": "php", "฿": "thb", "₽": "rub", "₿": "btc"}
DOLLARS = {"dollar", "dollars", "buck", "bucks"}


def spelled(text):
    """"yen japanese yen" and "us/american dollar/dollars": every way to say one, with its words side by side."""
    out, front = [], ()
    for part in text.split():
        words = [w.replace("_", " ") for w in part.split("/")]
        out += [f"{f} {w}" for f in front for w in words] or words
        front = words if any(w in LANDS for w in words) else ()
    return [w for w in out if w not in LANDS]


LANDS = set("us|american|u.s.|british|uk|english|japanese|swiss|chinese|canadian|australian|new zealand|hong kong|singapore|swedish|norwegian|danish|icelandic|czech|polish|hungarian|romanian|turkish|israeli|indian|indonesian|korean|south korean|thai|malaysian|"
            "philippine|filipino|mexican|brazilian|south african|russian|argentine|argentinian|chilean|colombian|taiwan|taiwanese|ukrainian|vietnamese|egyptian|pakistani|sri lankan|emirati|uae|saudi|moroccan|bulgarian|nigerian".split("|"))
WORDS = {w: code for code, row in (COINS | NONE).items() for w in [code.casefold(), *spelled(row[-1])]}
MINE = {"my money", "my currency", "my own money", "my own currency", "home currency", "my home currency"}
ENGLISH = {"try", "cop", "mad", "ron"}          # also words of their own, so quick leaves them alone. A step may still name them
KNOWN = "|".join(re.escape(w) for w in sorted({*WORDS, *DOLLARS, *UNSURE} - ENGLISH, key=lambda w: (-len(w), w)))
SIGN = "|".join(re.escape(s) for s in sorted(SIGNS, key=len, reverse=True))

SMALL = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
SCALE = dict(k=10**3, thousand=10**3, grand=10**3, million=10**6, billion=10**9)
MOST = 10**12                   # nobody asks for more, and every figure of the answer is still right


def currency(text, dollars="USD", home=""):
    """The code for what the user said, or an error that says what is not clear about it."""
    word = " ".join(str(text or "").casefold().split())
    word = SIGNS.get(word, word)
    if word in MINE:
        if not home:
            raise RuntimeError("I do not know which money is yours. Say its name, or set home under [options.money] in data/setup.toml")
        return home
    if word in DOLLARS:
        return dollars
    if word in UNSURE:
        raise RuntimeError(f"Which ones: {UNSURE[word]}?")
    if code := WORDS.get(word) or (word.upper() if re.fullmatch(r"[a-z]{3}", word) else ""):
        return code
    raise RuntimeError(f"I do not know the currency {re.sub(r'[^ -~]', '', word)[:30] or 'you mean'!r}. Say its name, such as Swiss francs" if word else "Say which currency")


def called(code, one=False):
    return COINS[code][0 if one else 1] if code in COINS else NONE[code][0] if code in NONE else code


def digits(text):
    """1,200 and 12.50, also 12,50 and 1.200,50. "1.200" is a thousand to one and a little more than one to the next, so it is nothing."""
    if re.fullmatch(r"[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]{1,4})?|[0-9]{1,13}(?:\.(?:[0-9]{1,2}|[0-9]{4}))?|0?\.[0-9]{1,6}", text):
        return Decimal(text.replace(",", ""))
    if re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{3})+,[0-9]{1,2}|[0-9]{1,13},[0-9]{1,2}", text):
        return Decimal(text.replace(".", "").replace(",", "."))
    return None


def below(words):
    """Up to 999, and "twelve hundred"."""
    if "hundred" in words:
        at = words.index("hundred")
        front, rest = words[:at], words[at + 1:]
        n = 1 if front == ["a"] else SMALL.get(front[0], 0) if len(front) == 1 else 0
        rest = rest[1:] if rest[:1] == ["and"] and len(rest) > 1 else rest
        more = below(rest) if rest and "hundred" not in rest else 0 if not rest else None
        return 100 * n + more if n and more is not None and more < 100 else None
    if len(words) == 1:
        return SMALL.get(words[0], TENS.get(words[0]))
    if len(words) == 2 and words[0] in TENS and 0 < SMALL.get(words[1], 0) < 10:
        return TENS[words[0]] + SMALL[words[1]]
    return None


def number(text):
    """All of the words as one number above nothing, or None. Nothing is left over and nothing is guessed."""
    words = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", re.sub(r"(?<=[0-9])k\b", " k", str(text).casefold())).split()
    if not 0 < len(words) < 14:
        return None
    total, last = Decimal(0), 10**12
    if words in (["a"], ["an"]):
        total, words = Decimal(1), []
    elif words in (["half", "a"], ["half", "an"]):
        total, words = Decimal("0.5"), []
    while words:
        at = next((i for i, w in enumerate(words) if w in SCALE), None)
        part, rest = (words[:at], words[at + 1:]) if at is not None else (words, [])
        part = part[1:] if total and part[:1] == ["and"] else part
        half = part[-3:] == ["and", "a", "half"]
        part = part[:-3] if half else part
        n = digits(part[0]) if len(part) == 1 else None
        n = n if n is not None else 1 if part == ["a"] and at is not None else below(part)
        scale = SCALE[words[at]] if at is not None else 1
        if n is None or scale >= last or total and n * scale >= last or half and n != int(n):
            return None
        total, last, words = total + (n + Decimal("0.5") * half) * scale, scale, rest
    return total if 0 < total <= MOST else None


def amount(text):
    """(how much, the word or sign for the currency, or ""): "$40", "40 USD", "forty dollars", "40"."""
    text = " ".join(str(text).casefold().split())
    m = re.fullmatch(rf"(?P<sign>{SIGN}|[a-z]{{3}} (?=[0-9]))? ?(?P<n>.+?)(?: ?(?P<after>{SIGN})| ?(?P<word>{KNOWN}))?", text) if len(text) < 100 else None
    if not m or sum(map(bool, (m["sign"], m["after"], m["word"]))) > 1:
        return None
    n = number(m["n"])
    return (n, (m["sign"] or m["after"] or m["word"] or "").strip()) if n else None
