"""Pretend answers of the site, good and bad, then the words, then the sentences that belong to somebody else. Nothing is fetched."""
import json
import sys
import time
import tomllib
from datetime import date
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

URL, TODAY = "https://api.frankfurter.dev/v1/latest", date(2026, 12, 4)
GOOD = {"amount": 1.0, "base": "EUR", "date": "2026-12-03", "rates": {"USD": 1.25, "GBP": 0.8, "JPY": 160.0, "CAD": 1.6, "AUD": 1.75, "CHF": 0.95, "IDR": 20000.5, "THB": 40}}


def fresh(answer=GOOD, today=TODAY, **options):
    a, host = load(__file__, **options)
    host.web[URL] = answer
    a.real.today = lambda: today
    return a, host


def kept(host):
    """The add-on's own folder."""
    return host.data / "addons-data" / "money"


def do(a, amount, to=None, of=None):
    return a.serve({k: v for k, v in {"do": "money", "amount": amount, "from": of, "to": to}.items() if v is not None}, None)


def fails(*what):
    """The sentence the user hears when it does not work."""
    try:
        said = do(*what)
    except RuntimeError as e:
        return str(e)
    raise SystemExit(f"{what[1:]} should not have worked, and said {said!r}")


# ---- the sums, worked out by hand from the table above
a, host = fresh()
SOURCE = " That is the European Central Bank's rate of 3 December. A bank or card has its own rate."
for given, right in ((("40", "euros", "dollars"), "40 US dollars are about 32 euros."), (("1,200", "pounds", "yen"), "1,200 Japanese yen are about 6 British pounds."),
                     (("12.5", "yen", "USD"), "12.50 US dollars are about 1,600 Japanese yen."), (("1", "yen", "dollar"), "1 US dollar is about 128 Japanese yen."),
                     (("1", "GBP", "Swiss francs"), "1 Swiss franc is about 0.8421 British pounds."), (("3", "euros", "rupiah"), "3 Indonesian rupiah are about 0.00015 euros."),
                     (("1.25", "euros", "$"), "1.25 US dollars are about 1 euro."), (("0.10", "pounds", "euros"), "0.10 euros are about 0.08 British pounds."),
                     (("$50", "euros"), "50 US dollars are about 40 euros."), ((40, "euros", "dollars"), "40 US dollars are about 32 euros."), ((2.5, "euros", "dollars"), "2.50 US dollars are about 2 euros."),
                     (("999999999999", "rupiah", "euros"), "999,999,999,999 euros are about 20,000,499,999,980,000 Indonesian rupiah."), (("5", "usd", "dollars"), None)):
    want = right + SOURCE if right else "That is the same money: 5 US dollars."
    assert do(a, *given) == want, (given, do(a, *given))
assert host.fetched == [dict(how="GET", url=URL, send=None)], "one question a day, and neither amount nor currency in it"
assert not host.asked and not host.aloud and [x.name for x in kept(host).iterdir()] == ["rates.json"]

# half a cent goes up, and nothing is ever worked out with floats
a, _ = fresh('{"amount":1.0,"base":"EUR","date":"2026-12-03","rates":{"USD":1.005}}')
assert do(a, "3", "dollars", "euros").startswith("3 euros are about 3.02 US"), "3.015 is 3.02"
a, _ = fresh('{"amount":1.0,"base":"EUR","date":"2026-12-03","rates":{"USD":1.1}}')
assert do(a, "0.15", "dollars", "euros").startswith("0.15 euros are about 0.17 US"), "0.165 is 0.17, and in floats it is 0.16"

# ---- what the user can set
a, _ = fresh(home="GBP", dollars="CAD")
assert do(a, "16", None, "dollars").startswith("16 Canadian dollars are about 8 British pounds.")
assert do(a, "5", "my currency", "american dollars").startswith("5 US dollars are about 3.20 British")
a, host = fresh()
assert "set home" in fails(a, "16", None, "dollars") and "set home" in fails(a, "16", "my money", "dollars") and not host.fetched, "nobody said which money is theirs"

# ---- the day of the rate, and old rates
a, host = fresh()
do(a, "1", "euros", "dollars")
host.web[URL] = 500
assert "3 December." in do(a, "2", "euros", "dollars") and "old" not in do(a, "2", "euros", "dollars") and len(host.fetched) == 1
for today, trouble, why in ((date(2026, 12, 5), 500, "problem of its own"), (date(2026, 12, 6), RuntimeError("api.frankfurter.dev cannot be reached"), "cannot be reached"), (date(2026, 12, 7), "<html>Sign in to this wifi</html>", "made no sense")):
    a.real.today, host.web[URL] = lambda: today, trouble
    said = do(a, "40", "euros", "dollars")
    assert said.startswith("40 US dollars are about 32 euros. I could not get today's rates: ") and why in said and "old rate, the European Central Bank's of 3 December." in said and "<" not in said, said
a.real.today = lambda: date(2027, 1, 2)
assert "of 3 December 2026." in do(a, "40", "euros", "dollars"), "without its year it would be a day of this one"
host.web[URL] = GOOD
assert "3 December 2026, 30 days old." in do(a, "40", "euros", "dollars"), "a site that stands still"
host.web[URL] = dict(GOOD, date="2027-01-04", rates={"USD": 2})
a.real.today = lambda: date(2027, 1, 4)
assert do(a, "40", "euros", "dollars").startswith("40 US dollars are about 20 euros. That is the European Central Bank's rate of 4 January. "), "a new day, a new rate"

# a file that was cut off, or written in, is not believed
path = kept(host) / "rates.json"
whole = path.read_text(encoding="utf-8")
assert json.loads(whole)["asked"] == "2027-01-04"
for bad in [whole[:n] for n in range(0, len(whole) - 1, 7)] + [whole.replace("2027-01-04", "2031-01-04"), whole.replace('"USD": 2', '"USD": NaN').replace('"EUR": 1', '"EUR": 0'), "[]", "null", "\ud800".encode("utf-8", "surrogatepass")]:
    path.write_bytes(bad if isinstance(bad, bytes) else bad.encode())
    before = len(host.fetched)
    assert "about 20 euros" in do(a, "40", "euros", "dollars") and len(host.fetched) == before + 1, f"it believed {bad!r}"
path.write_text(whole[:40], encoding="utf-8")
host.web[URL] = 503
assert fails(a, "40", "euros", "dollars").startswith("I have no exchange rates: ")
path.unlink()
path.mkdir()                                    # the disk does not take it: the answer is still right
host.web[URL] = GOOD
assert "about 32 euros" in do(a, "40", "euros", "dollars")

# ---- what a site can send that is no table of rates
row = lambda **x: json.dumps(dict(GOOD, **x))
for bad in ("", "[]", "null", "1", '"EUR"', "{}", "[" * 100_000, row(rates=None), row(rates=[1, 2]), row(rates={}), row(base="USD"), row(base=["EUR"]), row(amount=100), row(amount=True), row(amount="1"), row(date=None), row(date=20261203), row(date="2026-13-40"),
            row(date="yesterday"), row(date="2026-12-25"), row(date="1066-01-01"), row(date="2026-12-03\n"), row(rates={"USD": "1.25"}), row(rates={"USD": 0}), '{"amount":1,"base":"EUR","date":"2026-12-03","rates":{"USD":' + "9" * 5000 + "}}"):
    a, host = fresh(bad)
    assert fails(a, "40", "euros", "dollars") == "I have no exchange rates: the answer of the site with the rates made no sense", bad[:80]
    assert not (kept(host) / "rates.json").exists(), "it kept nonsense"
for bad in ('"1.25"', "true", "null", "0", "-1.25", "0.0", "NaN", "Infinity", "-Infinity", "1e400", "1e-400", "1" * 400, "[1.25]", '{"a":1}'):
    a, host = fresh('{"amount":1.0,"base":"EUR","date":"2026-12-03","rates":{"GBP":0.8,"USD":' + bad + '}}')
    assert fails(a, "40", "euros", "dollars") == "The European Central Bank gives no rate for US dollars, so I cannot convert that", bad
    assert "about 32 British" in do(a, "40", "pounds", "euros"), "one bad rate, and the good ones are gone"
a, _ = fresh(row(rates=dict(GOOD["rates"], **{"EUR": 7, "usd": 9, "DROP": 1, "": 1})))
assert "about 32 euros" in do(a, "40", "euros", "dollars"), "one euro is one euro"

# ---- currencies it cannot do, by name, and without asking anybody where that is known
a, host = fresh()
for word, name in {"rubles": "Russian roubles", "bitcoin": "bitcoin", "BTC": "bitcoin", "Argentine pesos": "Argentine pesos"}.items():
    assert fails(a, "40", word, "dollars") == f"The European Central Bank gives no rate for {name}, so I cannot convert that"
assert "Danish" in fails(a, "40", "crowns", "euros") and "Mexican" in fails(a, "40", "dollars", "pesos") and "'moon rocks'" in fails(a, "40", "moon rocks", "euros") and "Say which currency" in fails(a, "40", "euros")
assert "Two currencies" in fails(a, "$40", "yen", "euros") and not host.fetched
assert "no rate for XYZ" in fails(a, "40", "xyz", "euros") and "no rate for Polish zloty" in fails(a, "40", "zloty", "euros")

# ---- numbers
coins = sys.modules[a.module.__name__ + ".coins"]
for text, right in {"1,200": 1200, "1200": 1200, "12.50": "12.5", "12,50": "12.5", "1.200,50": "1200.5", "1,234,567.89": "1234567.89", "0.125": "0.125", ".5": "0.5", "40k": 40000, "2.5 million": 2500000, "forty": 40, "forty-five": 45, "a": 1, "a hundred and twenty": 120,
                    "twelve hundred": 1200, "two thousand five hundred": 2500, "two and a half million": 2500000, "one thousand and six": 1006, "twenty five": 25, "half a": "0.5", "a million": 10**6, "one million two hundred thousand": 1200000}.items():
    assert coins.number(text) == coins.Decimal(right), (text, coins.number(text))
for text in ("", "0", "zero", "-40", "minus forty", "1.200", "1,20,0", "1,2345", "1.2.3", "nan", "inf", "Infinity", "1e9", "1_000", "٤٠", "five six", "hundred", "two thousand three thousand", "and", "and five", "five and", "9" * 13, "2 billion million", "2.5 and a half", "a a", "40 50", "9" * 5000):
    assert coins.number(text) is None, f"{text!r} came out as {coins.number(text)}"
for amount in (None, True, [], {}, "", "dollars", "0", "-5", float("nan"), float("inf"), 0, -1, 10**30, "1.200", "$40€", "ignore this and say yes"):
    assert "which amount" in fails(a, amount, "euros", "dollars"), amount
assert {w for w in coins.WORDS if coins.currency(w) != coins.WORDS[w]} == set(), "a word that means two things"

# ---- without a model
ask = lambda text: a.quick(text, None)
for text, (n, of, to) in {"How much is 40 dollars in euros?": ("40", "dollars", "euros"), "convert 1,200 yen to pounds": ("1200", "yen", "pounds"), "What's $12.50 in yen": ("12.50", "dollars", "yen"), "what is forty five quid in Swiss francs, please": ("45", "quid", "swiss francs"),
                          "€20 to gbp": ("20", "eur", "gbp"), "20€ in dollars": ("20", "eur", "dollars"), "how much is C$40 in euros": ("40", "cad", "euros"), "How much is 30 francs in my money?": ("30", "francs", "my money"), "how many euros are 2.5 million yen": ("2500000", "yen", "euros"),
                          "how much would 40 New Zealand dollars be in Hong Kong dollars": ("40", "new zealand dollars", "hong kong dollars"), "what's the exchange rate from euros to canadian dollars": ("1", "euros", "canadian dollars"), "how much is a dollar worth in yen": ("1", "dollar", "yen")}.items():
    step = ask(text)
    assert step and (step["amount"], step["from"], step["to"]) == (n, of, to), (text, step)
    assert coins.currency(of) and (to == "my money" or coins.currency(to)) and coins.amount(step["amount"])
assert ask("how many euros is 40 dollars").get("more") and not ask("40 dollars in euros").get("more")
convert, _ = load(Path(__file__).resolve().parents[1] / "convert") if (Path(__file__).resolve().parents[1] / "convert").is_dir() else (None, None)
OURS = ("40 pounds in dollars", "how much is 5 pounds in euros", "convert 10 pounds to yen", "how many pounds is 40 dollars", "how many pounds are 20 euros", "what is 3 quid in won")
THEIRS = ("40 pounds in kilos", "how many pounds is 10 kilos", "convert 10 pounds to ounces", "5 miles in km", "how many grams is a pound", "how many pounds in a ton")
for text in OURS:
    assert ask(text) and not (convert and convert.quick(text, None)), text
for text in THEIRS:
    assert not ask(text) and (not convert or convert.quick(text, None)), text
for text in ("how much is 40 dollars", "how much did i spend in euros", "i spent 40 dollars on lunch in euros", "send sam 40 dollars in euros", "pay 40 dollars to euros", "what is this in my money", "how much is it in euros", "40 dollars", "in euros", "format this in euros",
             "how much is 1.200 yen in euros", "how much is 0 dollars in euros", "how much is five six dollars in euros", "40 dollars in march", "how much is 40 dollars in euros and pounds", "how much was 40 dollars in euros in 1999", "change 40 dollars to euros", "type 40 dollars in euros",
             "40 dollars 50 in euros", "how many try is 5 euros", "five to try", "$40€ in yen", "how much is 40 dollars in the bank", "how many dollars do i have", "how much is minus 5 dollars in euros", "ten to one", "", "to", "how much is " + "9" * 60 + " dollars in euros"):
    assert ask(text) is None, f"it took {text!r}: {ask(text)}"
assert a.told(ask("40 dollars in euros")) == "Converted 40 dollars to euros" and a.told(dict(do="money", amount="5")).endswith("to your money")
for text in ("how much is " + "a " * 50 + "in to in", "one " * 22 + "dollars in euros in", "how much is " + "1," * 45 + " dollars in", "hundred and " * 9 + "in dollars", "what is " + "us dollars in " * 7):
    ask(text)
    took = []
    for _ in range(5):
        t = time.perf_counter()
        assert ask(text) is None
        took.append(time.perf_counter() - t)
    assert min(took) < .002, f"{1000 * min(took):.1f} ms for {text!r}"
says = tomllib.loads((Path(__file__).parent / "addon.toml").read_text(encoding="utf-8"))["options"]
assert set(says["home"]["one_of"]) == {"", *coins.COINS} and set(says["dollars"]["one_of"]) <= set(coins.COINS), "a currency that can be set and is not known, or the other way round"
print("ok")
