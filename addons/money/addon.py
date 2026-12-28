"""What an amount is in other money: "how much is 40 dollars in euros", "convert 1,200 yen to pounds", "what is 30 francs in my money".

The rates are those the European Central Bank sets once on every working day. The answer always says from which day, and that a bank has others.
coins.py knows the words and the numbers, rates.py gets the rates. This one is also the example for [sites] and [options] in addon.toml.
"""
import re
from datetime import date
from decimal import ROUND_HALF_UP, Context, Decimal

from . import coins, rates

LONG = 120                      # letters: nobody asks for a conversion in more
EXACT = Context(prec=60, rounding=ROUND_HALF_UP)
WHOLE_ONLY = {"JPY", "KRW", "IDR", "ISK", "HUF"}               # nobody has a hundredth of these in the pocket
MONTHS = "January February March April May June July August September October November December".split()
OLD = 6                         # days. Over Christmas or Easter there are none for five

_COIN = rf"(?:{coins.KNOWN})"
_WORD = "(?:" + "|".join([*coins.SMALL, *coins.TENS, *coins.SCALE, "hundred", "half", "and", "an", "a"]) + ")"
_NUMBER = rf"[0-9][0-9.,]*(?:k| ?(?:thousand|grand|million|billion))?|{_WORD}(?:[ -]{_WORD}){{0,9}}"
_SUM = rf"(?:(?:{coins.SIGN}) ?(?:{_NUMBER})|(?:{_NUMBER}) ?(?:(?:{coins.SIGN})|\b{_COIN}))"
_TO = rf"(?:{_COIN}|{'|'.join(sorted(coins.MINE, key=len, reverse=True))})"
POLITE = re.compile(r"^(?:(?:hey|hi|ok|okay|so|and|um|uh|please|terp|can you|could you|tell me|do you know)[\s,]+)+")
AFTER = re.compile(r"(?:[\s,]+(?:please|thanks|thank you|terp|roughly|right now|today))+$")
ASKED = [re.compile(x) for x in (
    rf"(?:(?:how much|what) (?:is|are|would|will)|what's|how much's)(?: be)? (?P<sum>{_SUM})(?: be)?(?: worth)? (?:in|to|into) (?P<to>{_TO})",
    rf"(?:convert )?(?P<sum>{_SUM}) (?:in|to|into) (?P<to>{_TO})",
    rf"how (?:many|much in) (?P<to>{_COIN}) (?:is|are|are in|are there in|do i get for|would i get for|can i get for|will i get for) (?P<sum>{_SUM})",
    rf"what(?:'s| is) the (?:exchange rate|rate) (?:from|for|of) (?P<one>{_COIN}) (?:to|in|into) (?P<to>{_TO})")]


def told(n, code, rate=False):
    """An amount as it is said: with cents where there are some, and more of a very small one, so that it is never nothing. rate: for one of the other, where cents say too little."""
    places = (4 if n < 10 else 2) if rate else 0 if code in WHOLE_ONLY or n >= 10**6 else 2
    if n < 1:
        places = max(places, 1 - n.adjusted())          # two figures: 0.0058
    figure = f"{n.quantize(Decimal(1).scaleb(-places), context=EXACT):,f}"
    return figure.removesuffix(".00") if places == 2 else figure.rstrip("0") if "." in figure else figure


def given(n):
    """What the user said, as they said it."""
    figure = f"{n:,f}"
    figure = figure.rstrip("0").rstrip(".") if "." in figure else figure
    return figure + "0" if re.search(r"\.[0-9]$", figure) else figure


class Addon:
    DO, WHOLE = {"money"}, True                 # WHOLE: 12.50 and $ lose their marks otherwise
    PROMPT = """
    You can convert money with today's reference rates, whenever an amount in one currency is wanted in another. Never do it from memory:
    {"do":"money","amount":"40","from":"dollars","to":"euros"}      The answer is told to the user by itself, with the day of the rate.
    "from" and "to" are the user's own words, so write "dollars" when they only said dollars. "USD" or "Canadian dollars" only when they said which, or the page does. 50 cents are 0.50 dollars.
    "In my money": leave out "to". "What is this in my money": read amount and currency from the window; is there no single one they can mean, ask. An exchange rate is amount 1.
    Not for units such as pounds of weight, for what was spent, for paying, for shares, or for the rate of another day.
    """

    def __init__(self, host):
        self.host, self.today = host, date.today

    def serve(self, step, window):
        said, home, dollars = step.get("amount"), self.host.options["home"], self.host.options["dollars"]
        got = coins.amount(said) if isinstance(said, (str, int, float)) and not isinstance(said, bool) else None
        if not got:
            raise RuntimeError("I am not sure which amount you mean. Say it as 1200 or 12.50, up to a trillion")
        a, b = coins.currency(step.get("from") or got[1], dollars, home), coins.currency(step.get("to") or "my money", dollars, home)
        if step.get("from") and got[1] and coins.currency(got[1], dollars, home) != a:
            raise RuntimeError("Two currencies are named for that amount. Say which one it is")
        have = f"{given(got[0])} {coins.called(a, got[0] == 1)}"
        if a == b:
            return f"That is the same money: {have}."
        for code in (a, b):                     # these are never in the table, so nobody has to be asked
            if code in coins.NONE:
                raise RuntimeError(self.none(code))
        table, why = rates.table(self.host, self.today())
        for code in (a, b):
            if code not in table.rates:
                raise RuntimeError(self.none(code))
        n = EXACT.divide(EXACT.multiply(got[0], table.rates[b]), table.rates[a])
        figure = told(n, b, got[0] == 1)
        return f"{have} {'is' if got[0] == 1 else 'are'} about {figure} {coins.called(b, figure == '1')}. {self.source(table, why)}"

    def none(self, code):
        return f"The European Central Bank gives no rate for {coins.called(code)}, so I cannot convert that"

    def source(self, table, why):
        today = self.today()
        on, age = f"{table.on.day} {MONTHS[table.on.month - 1]}" + f" {table.on.year}" * (table.on.year != today.year), (today - table.on).days
        said = f"That is the European Central Bank's rate of {on}"
        if why:
            said = f"I could not get today's rates: {why}. So that is with an old rate, the European Central Bank's of {on}"
        elif age > OLD:
            said += f", {age} days old"
        return f"{said}. A bank or card has its own rate."

    def quick(self, text, window):
        if len(text) > LONG or not re.search(r"(?i)\b(?:in|to|into|how many)\b", text):
            return None
        text = " ".join(text.casefold().replace("’", "'").split())
        text = AFTER.sub("", POLITE.sub("", text).rstrip(".!? "))
        m = next((m for x in ASKED if (m := x.fullmatch(text))), None)
        if not m:
            return None
        got = (Decimal(1), m["one"]) if "one" in m.groupdict() else coins.amount(m["sum"])
        if not got or not got[1]:
            return None
        step = dict(do="money", amount=given(got[0]).replace(",", ""), to=m["to"], **{"from": coins.SIGNS.get(got[1], got[1])})
        return dict(step, more=True) if m.end("to") < len(text) else step         # "40 dollars" may go on with "and 50 cents"

    def way_back(self, step):
        """It only looks, so "undo that" is about what was done before it."""
        return {}

    def told(self, step):
        return f"Converted {step.get('amount', '')} {step.get('from', '')} to {step.get('to') or 'your money'}"
