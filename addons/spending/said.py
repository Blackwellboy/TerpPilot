"""Amounts, currencies, days and spans of time, as people say or write them. Money is Decimal from the first moment: never a float."""
import re
from datetime import date, timedelta
from decimal import Decimal

MOST = Decimal(10_000_000)
SIGNS = {"$": "USD", "€": "EUR", "£": "GBP", "¥": "JPY", "₹": "INR", "zł": "PLN"}
NAMES = {**SIGNS, **{word: code for code, words in dict(USD="dollar dollars buck bucks", EUR="euro euros", GBP="pound pounds quid", JPY="yen", CHF="franc francs", INR="rupee rupees", PLN="zloty zlotys",
                                                      SEK="krona kronor", KRW="won").items() for word in words.split()}}
DOLLARS = ("USD", "CAD", "AUD", "NZD", "SGD", "HKD")
WHOLE = {"JPY", "KRW", "VND", "CLP", "ISK"}      # there is nothing smaller than one of these

ONES = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
MONTHS = "january february march april may june july august september october november december".split()
WEEK = "monday tuesday wednesday thursday friday saturday sunday".split()


def number(text, point="."):
    """"1,250.50" or "12,5" as a Decimal, or None when it could be two different sums: "1.250" is one of these.
    point: what stands before the cents where this was written."""
    text, group = re.sub(r"[\s\u00a0\u202f'’]", "", str(text)), "," if point == "." else "."
    sign, text = ("-", text[1:]) if text[:1] in ("-", "−") else ("", text)
    if not re.fullmatch(r"[0-9.,]{1,20}", text):
        return None
    p, g = re.escape(point), re.escape(group)
    if re.fullmatch(rf"\d{{1,3}}(?:{g}\d{{3}})+(?:{p}\d{{1,2}})?|\d+(?:{p}\d{{1,2}})?", text):
        text = text.replace(group, "").replace(point, ".")
    elif re.fullmatch(rf"\d+{g}\d{{1,2}}|\d{{1,3}}(?:{p}\d{{3}})+{g}\d{{1,2}}", text):       # the other way of writing it, and it can only be that
        text = text.replace(point, "").replace(group, ".")
    else:
        return None
    return Decimal(sign + text)


def counted(text):
    """"two hundred and fifty" is 250. "Twelve fifty" is None: that is 12.50 to one and 1250 to another."""
    total, now, last = 0, 0, 1000
    for word in text.replace("-", " ").split():
        if word == "and":
            continue
        if word in ("a", "an") and not total + now:
            now, last = 1, 1
        elif word in ONES and last > 19 and (ONES[word] < 10 or last >= 100):
            now, last = now + ONES[word], 1
        elif word in TENS and last >= 100:
            now, last = now + TENS[word], 20
        elif word == "hundred" and 0 < now < 10:
            now, last = now * 100, 100
        elif word == "thousand" and 0 < now and not total:
            total, now, last = now * 1000, 0, 1000
        else:
            return None
    return Decimal(total + now) if total + now else None


def currency(text):
    """The three letters of a currency, "" for none, or None for one nobody knows."""
    text = " ".join(str(text or "").split()).strip(".")
    if m := re.fullmatch(r"(us|u\.s\.|american|canadian|australian|british) (dollars?|pounds?)", text.casefold()):
        return {"us": "USD", "u.s.": "USD", "american": "USD", "canadian": "CAD", "australian": "AUD"}.get(m[1]) if m[2][0] == "d" else "GBP" if m[1] == "british" else None
    return "" if not text else NAMES.get(text.casefold()) or (text.upper() if re.fullmatch(r"[A-Za-z]{3}", text) else None)


def money(amount, code):
    """How it is told: $12.50, €8, 40 CAD."""
    figure = f"{abs(amount):,.2f}".removesuffix(".00")
    sign = next((s for s, c in SIGNS.items() if c == code and len(s) == 1), "")
    return "-" * (amount < 0) + (sign + figure if sign else f"{figure} {code}".rstrip())


def back(today, months):
    """The first of the month so many months ago."""
    n = today.year * 12 + today.month - 1 - months
    return date(n // 12, n % 12 + 1, 1)


def day(text, today):
    """The day that is meant, never one that is still to come. An error in words when that is not clear."""
    t = re.sub(r"[\s,]+", " ", str(text or "").casefold()).strip().removeprefix("on ").strip()
    if t in ("", "today", "just now", "now", "this morning", "this afternoon", "this evening", "tonight"):
        return today
    if t in ("yesterday", "last night", "yesterday evening", "yesterday morning"):
        return today - timedelta(1)
    if t in ("the day before yesterday", "day before yesterday"):
        return today - timedelta(2)
    got = None
    try:
        if m := re.fullmatch(r"(\d{1,3}|[a-z]+) days? ago", t):
            n = int(m[1]) if m[1].isdigit() else counted(m[1])
            got = n and today - timedelta(int(n))
        elif m := re.fullmatch(rf"(last |this |this past )?({'|'.join(WEEK)})", t):
            ago = (today.weekday() - WEEK.index(m[2])) % 7
            got = today - timedelta(ago or 7 * (m[1] in ("last ", "this past ")))
        elif m := re.fullmatch(r"(\d{4})-(\d\d?)-(\d\d?)", t):
            got = date(*map(int, m.groups()))
        elif m := re.fullmatch(r"(?:the )?(\d\d?)(?:st|nd|rd|th)", t):
            got = next(d for d in (some(back(today, n), int(m[1])) for n in range(4)) if d and d <= today)
        else:
            names = "|".join(f"{x[:3]}(?:{x[3:]})?" for x in MONTHS)
            m = re.fullmatch(rf"(?:the )?(?P<d>\d\d?)(?:st|nd|rd|th)?(?: of)? (?P<m>{names})(?: (?P<y>\d{{4}}))?", t) or re.fullmatch(rf"(?P<m>{names})(?: the)? (?P<d>\d\d?)(?:st|nd|rd|th)?(?: (?P<y>\d{{4}}))?", t)
            if m:
                month = next(n for n, x in enumerate(MONTHS, 1) if x.startswith(m["m"][:3]))
                got = date(int(m["y"]), month, int(m["d"])) if m["y"] else next(d for d in (some(date(today.year - n, month, 1), int(m["d"])) for n in range(9)) if d and d <= today)
    except (ValueError, OverflowError, StopIteration):
        raise RuntimeError(f"there is no such day as {t[:40]}")
    if not got:
        raise RuntimeError(f"I do not know which day {t[:40]!r} is. Say it as yesterday, Monday or 3 December")
    if got > today:
        raise RuntimeError(f"{told(got, today)} has not come yet, and I only keep what is spent")
    return got


def some(first, n):
    """That day in the month that begins with first, when it has one."""
    d = first + timedelta(n - 1)
    return d if n and d.month == first.month else None


def told(d, today, full=False):
    """The day as it is said back. full: with its year, where he has to be able to say yes to it."""
    ago = (today - d).days
    if ago in (0, 1) and not full:
        return ("today", "yesterday")[ago]
    near = f"{WEEK[d.weekday()].capitalize()} " if 0 <= ago < 8 and not full else ""
    return f"{near}{d.day} {MONTHS[d.month - 1].capitalize()}" + f" {d.year}" * (full or d.year != today.year)


def span(text, today):
    """The same as spell, and "since March" goes on until today."""
    since, until, words = spell(text, today)
    if since and since <= today and str(text).casefold().strip().startswith("since "):
        return since, today, f"since {told(since, today)}" if since < today else "today"
    return since, until, words


def spell(text, today):
    """(from, to, how it is told) for "this month", "last week", "march" or "2026-03-01 to 2026-03-14". No words: everything there is, (None, None, "")."""
    t = re.sub(r"[\s,]+", " ", str(text or "").casefold()).strip().removeprefix("in ").removeprefix("since ").strip()
    since = lambda d: (d, today, f"since {told(d, today)}" if d < today else "today")
    whole = lambda a, b: (a, b, f"from {told(a, today)} to {told(b, today)}")
    if t in ("", "all", "everything", "ever", "all time", "so far", "total", "altogether"):
        return None, None, ""
    if m := re.fullmatch(r"(this|last|the) (week|month|year)", t):
        monday = today - timedelta(today.weekday())
        now, before = dict(week=(monday, monday - timedelta(7)), month=(back(today, 0), back(today, 1)), year=(date(today.year, 1, 1), date(today.year - 1, 1, 1)))[m[2]]
        return whole(before, now - timedelta(1)) if m[1] == "last" else since(now)
    if m := re.fullmatch(r"(?:the )?(?:last|past) (\d{1,3}|[a-z]+) (day|week)s?", t):
        n = int(m[1]) if m[1].isdigit() else int(counted(m[1]) or 0)
        if n:
            return since(today - timedelta(n * (7 if m[2] == "week" else 1) - 1))
    if m := re.fullmatch(rf"({'|'.join(MONTHS)})(?: (\d{{4}}))?", t):
        first = date(int(m[2] or today.year), MONTHS.index(m[1]) + 1, 1)
        first = first.replace(year=first.year - 1) if first > today and not m[2] else first
        end = (first + timedelta(31)).replace(day=1) - timedelta(1)
        return since(first) if first <= today <= end else whole(first, end)
    if m := re.fullmatch(r"(20\d\d)", t):
        return whole(date(int(t), 1, 1), date(int(t), 12, 31)) if int(t) != today.year else since(date(today.year, 1, 1))
    if " to " in t:
        a, b = (day(x, today) for x in t.split(" to ", 1))
        if a > b:
            raise RuntimeError("that span ends before it begins")
        return whole(a, b)
    d = day(t, today)
    return d, d, told(d, today)
