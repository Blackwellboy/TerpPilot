"""The day's table of rates: from the internet once a day, kept in host.data, and read with the same doubt from either place.

The answer of the site looks like {"amount": 1.0, "base": "EUR", "date": "2026-12-24", "rates": {"USD": 1.0695, "JPY": 173.21}}. What comes from outside
can be anything, so what is not a plain rate is left out, and a table that is not one of euros with a day is not taken at all.
"""
import json
import re
from datetime import date, timedelta
from decimal import Decimal

# All of them and always the same address: so the site learns neither the amount nor which money it is about
SITE = "https://api.frankfurter.dev/v1/latest"
LEAST, HIGHEST = Decimal("0.000001"), Decimal(10**9)       # one euro in any money there is


class Table:
    """rates: how much one euro is. on: the day the bank set them. asked: the day they were fetched."""

    def __init__(self, on, rates, asked):
        self.on, self.rates, self.asked = on, rates, asked


def day(text):
    if not isinstance(text, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        raise ValueError("no day")
    return date.fromisoformat(text)


def rate(n):
    """A number that can be a rate, or None. True is a number to Python, and so is NaN."""
    if isinstance(n, bool) or not isinstance(n, (int, Decimal)):
        return None
    n = Decimal(n)
    return n if n.is_finite() and LEAST <= n <= HIGHEST else None


def read(text, today, asked=None):
    """A Table, or a ValueError."""
    try:
        said = json.loads(text, parse_float=Decimal)            # as it is written, never through a float
        if not isinstance(said, dict) or said.get("base") != "EUR" or rate(said.get("amount")) != 1 or not isinstance(said.get("rates"), dict):
            raise ValueError("not the rates of one euro")
        on, asked = day(said.get("date")), asked or day(said.get("asked"))
        if not date(1999, 1, 1) <= on <= today + timedelta(1):         # one day ahead: where the user lives it may still be yesterday
            raise ValueError("not a day it can be from")
        rates = {code: n for code, x in said["rates"].items() if re.fullmatch(r"[A-Z]{3}", code) and (n := rate(x)) is not None}
    except (RecursionError, ArithmeticError) as e:
        raise ValueError("no rates") from e
    if not rates:
        raise ValueError("no rates")
    return Table(on, rates | {"EUR": Decimal(1)}, asked)


def keep(path, table):
    """For the rest of the day. When the disk does not take it, the next question fetches it again, and nothing is lost."""
    text = json.dumps(dict(amount=1, base="EUR", date=str(table.on), asked=str(table.asked), rates={}))
    text = text.replace('"rates": {}', '"rates": {' + ", ".join(f'"{code}": {n}' for code, n in sorted(table.rates.items())) + "}")
    new = path.with_suffix(".new")
    try:
        new.write_text(text, encoding="utf-8")
        new.replace(path)                       # whole or not at all
    except OSError:
        pass


def kept(path, today):
    try:
        return read(path.read_text(encoding="utf-8"), today)
    except (OSError, ValueError):               # none yet, or cut off, or somebody wrote in it
        return None


def table(host, today):
    """(the rates, why they are old ones or "")."""
    path = host.data / "rates.json"
    old = kept(path, today)
    if old and old.asked == today:
        return old, ""
    try:
        new = read(host.fetch(SITE).text, today, today)
    except ValueError:
        why = "the answer of the site with the rates made no sense"
    except RuntimeError as e:
        why = str(e).rstrip(".") or "the site with the rates did not answer"
    else:
        keep(path, new)
        return new, ""
    if not old:
        raise RuntimeError(f"I have no exchange rates: {why}")
    return old, why
