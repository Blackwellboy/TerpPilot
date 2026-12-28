"""A list of what was spent, by voice: "I spent 12.50 on lunch", "how much did I spend on food this month", "undo the last expense".

It lies in host.data as spending.csv, which opens in Excel; table.py reads and writes it, said.py understands amounts and days.
Sums of different currencies are never added together, and nothing is told as noted before it was read back from the disk.
"""
import re
import time
from dataclasses import replace
from datetime import date
from decimal import Decimal

from . import said
from .table import Entry, Table, tidy

KINDS = {kind: words.split() for kind, words in dict(
    food="food breakfast lunch dinner supper brunch groceries snack snacks coffee tea pizza burger burgers sushi takeout takeaway drinks",
    transport="transport gas petrol diesel fuel taxi cab uber bus train subway metro tram parking tolls",
    home="home rent furniture", bills="bills electricity internet insurance", health="health pharmacy medicine dentist doctor gym", clothes="clothes shoes clothing jacket shirt pants socks",
    fun="fun movies cinema concert games", gifts="gifts gift present presents flowers", travel="travel hotel flight flights").items()}
KIND = {word: kind for kind, words in KINDS.items() for word in words}
KEPT = 20                       # so many changes can be taken back
TIMES = {"lunch", "dinner", "supper", "brunch", "breakfast", "games", "movies", "cinema", "concert", "gym", "travel", "parking", "uber", "bus", "train"}     # "I spent two on games" may be two hours
FRESH = 600                     # seconds in which "that was 15 not 50" means what was just noted

# ---- how it is said ----------------------------------------------------------
ONE = "|".join([*said.ONES, *said.TENS, "hundred", "thousand"])
COIN = r"dollars?|bucks?|euros?|pounds?|quid|yen|usd|eur|gbp|cad|aud|chf"
_SUM = r"(?:[$€£] ?)?\d[\d.,]*(?<![.,])(?: ?[$€£]| (?:{coin}))?|(?:an? |(?:{one})[ -])(?:(?:{one}|and)[ -])*(?:(?:{one}) )?(?:{coin})|(?:{one})(?:[ -](?:{one}|and))*".replace("{one}", ONE).replace("{coin}", COIN)
_THING = r"(?:(?:a|an|some|my) )?(?:(?!(?:the|this|that|not|no|last|next|and|or|of|to|a|an|some|my|your|his|her|their|our|on|in|for|(?!morning|evening|birthday|wedding|spring)[a-z'-]+ing)\b)[a-z'-]+ )?(?:" + "|".join(w for w in KIND if w not in KINDS or w in ("food", "clothes")) + ")"
_DAY = r"today|yesterday|the day before yesterday|(?:on |last )?(?:" + "|".join(said.WEEK) + ")"
_SPAN = r"today|yesterday|(?:this|last) (?:week|month|year)|(?:in |since )?(?:" + "|".join(m for m in said.MONTHS if m not in ("march", "may")) + r")|(?:in|since) (?:march|may)|in total|so far"
rule = lambda text: re.compile(text)
POLITE = rule(r"^(?:(?:hey|ok|okay|terp|please|can you|could you|and|so|oh|um|uh|well)[\s,]+)+")
AFTER = rule(r"(?:[\s,]+(?:please|thanks|thank you|terp))+$")
SPENT = [rule(rf"(?:(?P<early>today|yesterday),? )?i (?:just )?(?:spent|paid) (?P<sum>{_SUM}) (?:on|for) (?P<what>{_THING})(?:,? (?P<day>{_DAY}))?"),
         rule(rf"(?:log|note|record|note down|write down) (?:an |my |a new )?expense(?: of|:|,)? (?P<sum>{_SUM}) (?:on|for) (?P<what>{_THING})(?:,? (?P<day>{_DAY}))?")]
BARE = rule(rf"(?P<sum>{_SUM}) (?:on|for) (?P<what>{_THING}),? (?P<day>{_DAY})")            # with a currency and a day behind it. "Forty dollars for gas" alone may be the end of something else
ASKED = rule(rf"how much (?:money )?(?:did i spend|have i spent)(?: (?:on|for) (?P<what>{_THING}))?(?:,? (?P<span>{_SPAN}))?|how much (?:money )?(?:did i spend|have i spent) (?P<span2>{_SPAN}) (?:on|for) (?P<what2>{_THING})")
MOST = rule(rf"(?:what was|what is|what's|tell me|show me) my (?:biggest|largest|highest|most expensive) (?:expense|spending)(?:,? (?P<span>{_SPAN}))?")
SHOW = rule(rf"(?:show me|tell me|read me|read|what (?:was|were|are|is)|list) my (?:(?P<last>last|latest|recent) )?expenses?(?:,? (?P<span>{_SPAN}))?")
UNDO = rule(r"(?:undo|remove|delete|cancel|take back) (?:the|my|that) (?:last|latest) expense|undo that expense")
FIX = rule(rf"(?:no,? |sorry,? |wait,? )?(?:(?:that|it) was|(?:that|it) should be|i meant|make (?:that|it)) (?P<sum>{_SUM}),? (?:and )?not (?P<was>{_SUM})")


def heard(text):
    """An amount as it is said, with its currency as it is said: "forty dollars", "$12.50". None when it could be two sums."""
    m = re.fullmatch(rf"(?P<a>[$€£])? ?(?P<n>.+?) ?(?P<b>[$€£]|(?<= )(?:{COIN}))?", text)
    if not m or m["a"] and m["b"]:
        return None
    n = said.number(m["n"]) if m["n"][0].isdigit() else said.counted(m["n"])
    return (n, m["a"] or m["b"] or "") if n else None


def one(word):
    """"Groceries" and "grocery" are the same to somebody who asks."""
    return word[:-3] + "y" if len(word) > 4 and word.endswith("ies") else word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def split(text):
    return [one(w) for w in re.findall(r"[^\W_]+(?:'[^\W_]+)?", text.casefold()) if w not in ("a", "an", "the", "my", "some", "of", "and", "for", "on")]


ROOT = {one(word): kind for word, kind in KIND.items()}


def kind_of(entry):
    """Its category, or the one its words tell when the user left that cell empty."""
    return entry.category.casefold() or next((ROOT[w] for w in reversed(split(entry.what)) if w in ROOT), "")


def fits(entry, want):
    """Is this one of what was asked for? "Food" is a category, "coffee" is only coffee."""
    if not want.strip():
        return True
    want = split(want)
    if not want:                    # "???" is not everything
        return False
    return want == split(kind_of(entry)) or all(w in split(entry.what) for w in want)


def many(n, what="expense"):
    return f"{n} {what}{'s' * (n != 1)}"


class Addon:
    DO = {"spending"}
    WHOLE = True                # the point in 12.50 is needed
    PROMPT = """
    The user's own expense list, only for money the user says is spent already. Never for paying, for a price on a page, for budgets or for a table in front:
    {"do":"spending","act":"add","amount":"12.50","currency":"euros","what":"lunch","category":"food","when":"yesterday"}  one step for each expense. "currency" and "when" only as the user said them: no currency said, leave it out. "when" is one day: yesterday, Monday, 3 December. Money that came back is never added: change or remove what it was for. category: food, transport, home, bills, health, clothes, fun, gifts, travel or other
    {"do":"spending","act":"sum","what":"food","period":"this month"}  a total. "what" is a category or a word in it. "period": today, last week, this month, March, last 30 days, 2026-03-01 to 2026-03-14. Leave out what was not said
    {"do":"spending","act":"biggest","period":"this week"}      "list" shows them one by one
    {"do":"spending","act":"remove"}  the last one. An older one with "find":"lunch", "was":"50" or "day":"Monday"
    {"do":"spending","act":"change","was":"50","amount":"15"}  found the same way; what becomes new is amount, currency, what, category or when
    {"do":"spending","act":"where"}  where the table lies
    The user is asked before one is removed or changed, and is told the answer by itself, so end with done and no expect. Give no advice about money. An amount that is not clear: ask.
    """

    def __init__(self, host):
        self.host, self.table, self.last, self.at = host, Table(host), None, 0
        self.past, self.marks, self.did = [], 0, None           # what can be taken back: (number, the table before, the table after, what to ask or ""). did: the number of what the last step changed
        self.today = date.today

    # ---- what the planner or quick wants --------------------------------------------
    def serve(self, step, window):
        act = str(step.get("act") or "")
        self.did = None
        if act == "back" and step.get("mark"):          # only TerpPilot says that, see way_back
            return self.back(step["mark"], self.today())
        if act not in ("add", "sum", "biggest", "list", "remove", "change", "where"):
            raise RuntimeError(f"the expense list cannot do {act[:30] or 'nothing'}")
        if act == "where":
            return "It is spending.csv in TerpPilot's folder, under data, addons-data, spending. Excel opens it. Close it there before you tell me a new expense."
        return getattr(self, act)(step, self.today())

    def amount(self, given):
        """An amount out of a step, and the currency when it stands in it as well."""
        if isinstance(given, bool) or not isinstance(given, (str, int, float)) or given == "":
            raise RuntimeError("tell me the amount")
        got = heard(str(given).strip().casefold())
        if re.match(r"[$€£]?\s*[-−]\s*[$€£]?\d|minus ", str(given).strip().casefold()):
            got = Decimal(-1), ""
        if got is None:
            raise RuntimeError(f"I am not sure which amount {tidy(given, 30)!r} is. Say it again, such as 12.50. Nothing was changed")
        if not 0 < got[0] < said.MOST:
            raise RuntimeError("an expense is more than nothing and less than ten million. For money that came back, change or remove what it was for. Nothing was changed")
        return got

    def currency(self, word, table):
        """What the user said. "Dollars" are the ones in the table when there are others than American ones, and nothing said is what is used most."""
        if not str(word or "").strip():
            return table.usual() or ""
        code = said.currency(word)
        if code is None:
            raise RuntimeError(f"I do not know the currency {tidy(word, 20)!r}. Say its three letters, such as EUR. Nothing was changed")
        return table.usual(said.DOLLARS) or code if str(word).strip().casefold() in ("$", "dollar", "dollars", "buck", "bucks") else code

    def what(self, text):
        text = tidy(text)
        if not text:
            raise RuntimeError("say what it was for. Nothing was changed")
        if re.search(r"(?:\d[ -]?){12,}", text):
            raise RuntimeError("that looks like a card or account number, and those do not belong in a plain table. Nothing was changed")
        return text

    def kind(self, text):
        return " ".join(re.sub(r"[^\w &]", " ", tidy(text, 30)).split()).casefold()

    def add(self, step, today):
        amount, sign = self.amount(step.get("amount"))
        what, on = self.what(step.get("what")), said.day(step.get("when"), today)
        table = self.table.load(today)
        entry = Entry(on, amount.quantize(Decimal("0.01")), self.currency(step.get("currency") or sign, table), what, self.kind(step.get("category")) or next((ROOT[w] for w in reversed(split(what)) if w in ROOT), ""))
        was = table.raw
        entry = table.add(entry, today)
        self.last, self.at = entry, time.monotonic()
        self.changed(was, f"Remove from your expenses: {self.line(entry, today, True)}")
        return f"Noted: {self.line(entry, today)}."

    def line(self, e, today, full=False):
        return f"{said.money(e.amount, e.currency)} for {tidy(e.what, 60) or 'something without a name'}, {said.told(e.on, today, full)}"

    # ---- asking ------------------------------------------------------------------
    def those(self, step, today):
        """What was asked for: the entries, how the span is told, what for, and what is not in it although it might belong there."""
        table = self.table.load(today)
        since, until, told = said.span(step.get("period"), today)
        inside = [e for _, e in sorted(table.entries.items()) if since is None or since <= e.on <= until]
        want = tidy(step.get("what"), 40)
        got, notes = [e for e in inside if fits(e, want)], []
        if since is None and got:
            first, later = min(e.on for e in got), sum(e.on > today for e in got)
            told = "dated later than today" if first > today else f"since {said.told(first, today)}, the first one noted" if first < today else "today"
            if later and first <= today:
                notes.append(f"{later} of them {'is' if later == 1 else 'are'} dated later than today")
        loose = [e for e in inside if not kind_of(e)]
        if want and one(want.casefold()) in {one(k) for k in KINDS} and loose:
            notes.append(f"{many(len(loose), 'more expense') if got else many(len(loose))} without a category {'is' if len(loose) == 1 else 'are'} not in it")
        if ahead := sum(e.on > today for e in table.entries.values() if fits(e, want)) if until == today else 0:
            notes.append(f"{many(ahead)} dated later than today {'is' if ahead == 1 else 'are'} not in it")
        if table.bad:
            some = [str(n) for n in table.bad[:3]]
            notes.append(f"I could not read line{'s' * (len(table.bad) > 1)} {', '.join(some)}{f' and {len(table.bad) - 3} more' if len(table.bad) > 3 else ''} of the table, so what stands there is not in it")
        return got, told, want, "".join(f" {x[0].upper()}{x[1:]}." for x in notes)

    def nothing(self, want, told, notes):
        return f"Nothing is noted{f' for {want}' if want else ''}{f' {told}' if told else ''}.{notes}"

    def sum(self, step, today):
        got, told, want, notes = self.those(step, today)
        if not got:
            return self.nothing(want, told, notes)
        sums = {}
        for e in got:
            sums[e.currency] = sums.get(e.currency, Decimal(0)) + e.amount
        parts = [said.money(total, code) + " without a currency" * (not code and len(sums) > 1) for code, total in sorted(sums.items(), key=lambda x: -sum(e.currency == x[0] for e in got))]
        apart = " I do not add different currencies together." * (len(parts) > 1)
        return f"{', and '.join(parts)}{f' for {want}' if want else ''} {told}, from {many(len(got))}.{apart}{notes}"

    def biggest(self, step, today):
        got, told, want, notes = self.those(step, today)
        if not got:
            return self.nothing(want, told, notes)
        best = {}
        for e in got:
            if e.currency not in best or e.amount > best[e.currency][0].amount:
                best[e.currency] = [e]
            elif e.amount == best[e.currency][0].amount:
                best[e.currency].append(e)
        parts = [self.line(b[0], today) + (f", and {len(b) - 1} more of the same amount" if len(b) > 1 else "") for b in best.values()]
        if len(parts) > 1:
            return f"The biggest in each currency, {told}: {'; '.join(parts)}. I do not compare currencies.{notes}"
        return f"{parts[0]}. That is the biggest{f' for {want}' if want else ''} {told}.{notes}"

    def list(self, step, today):
        got, told, want, notes = self.those(step, today)
        if not got:
            return self.nothing(want, told, notes)
        n = said.number(step.get("n") or 5)
        n = max(1, min(int(n or 5), 10))
        newest = [e for _, e in sorted(enumerate(got), key=lambda x: (x[1].on, x[0]), reverse=True)] if step.get("period") else got[::-1]       # without a span: as they were noted
        return "\n".join([f"{self.line(e, today)}." for e in newest[:n]] + [f"And {len(got) - n} more {told}."] * (len(got) > n)) + notes

    # ---- taking back and changing ----------------------------------------------------
    def meant(self, step, table, today, by=()):
        """The line that is meant: the newest that fits what was said of it, or else the last one noted."""
        find, was, on = tidy(step.get("find"), 40), step.get("was"), step.get("day")
        was = self.amount(was)[0] if was not in (None, "") else None
        on = said.day(on, today) if on else None
        lines = [at for at, e in sorted(table.entries.items()) if fits(e, find) and was in (None, e.amount) and on in (None, e.on)]
        if not lines:
            raise RuntimeError("no expense like that is noted. Nothing was changed" if table.entries else "no expense is noted yet")
        mine = [at for at in lines if table.entries[at] == self.last]
        return mine[-1] if mine and not (find or on) else lines[-1]

    def remove(self, step, today):
        table = self.table.load(today)
        at = self.meant(dict(step, find=step.get("find") or step.get("what"), was=step.get("was") or step.get("amount"), day=step.get("day") or step.get("when")), table, today)
        entry, raw = table.entries[at], table.raw
        if not self.host.approve(f"Remove from your expenses: {self.line(entry, today, True)}"):
            return "It is still there."
        self.same(raw, today)
        table.swap(at, None, today)
        self.last = None
        self.changed(raw, "")                   # to have it again loses nothing, so that needs no yes
        return f"Removed: {self.line(entry, today)}."

    def change(self, step, today):
        table = self.table.load(today)
        at = self.meant(step, table, today)
        entry, raw, new = table.entries[at], table.raw, {}
        if step.get("amount") not in (None, ""):
            new["amount"], sign = self.amount(step["amount"])
            new["amount"] = new["amount"].quantize(Decimal("0.01"))
            step = dict(step, currency=step.get("currency") or sign)
        if step.get("currency"):
            new["currency"] = self.currency(step["currency"], table)
        if step.get("what"):
            new["what"] = self.what(step["what"])
        if step.get("category"):
            new["category"] = self.kind(step["category"])
        if step.get("when"):
            new["on"] = said.day(step["when"], today)
        after = replace(entry, **new)
        if not new:
            raise RuntimeError("say what it should be instead. Nothing was changed")
        if after == entry:
            return f"It says that already: {self.line(entry, today)}."
        more = f" and its category to {after.category or 'none'}" if after.category != entry.category else ""
        if not self.host.approve(f"Change the expense {self.line(entry, today, True)}, to {self.line(after, today, True)}{more}"):
            return "It is as it was."
        self.same(raw, today)
        table.swap(at, after, today)
        self.last, self.at = after, time.monotonic()
        self.changed(raw, f"Change the expense {self.line(after, today, True)}, back to {self.line(entry, today, True)}")
        return f"Changed. It says now: {self.line(after, today)}{f', {after.category}' if more else ''}."

    def changed(self, was, ask):
        self.marks = self.did = self.marks + 1
        self.past = [*self.past[1 - KEPT:], (self.did, was, self.table.raw, ask)]

    def back(self, mark, today):
        """The table as it was before the last change here. Only while nothing else has happened to it, or that would be lost."""
        now = self.table.load(today).raw
        number, was, after, ask = self.past[-1] if self.past else (0, b"", b"", "")
        if number != mark or now != after:
            raise RuntimeError("the expense table was changed since, so I left it alone")
        if ask and not self.host.approve(ask):
            raise RuntimeError("you said no")
        self.same(now, today)
        self.table.back(was, today)
        self.past, self.last = self.past[:-1], None
        n = len(self.table.entries)
        return f"Took that back. {many(n)} {'is' if n == 1 else 'are'} noted."

    def way_back(self, step):
        """For "undo that", asked right after each step: exactly what that one changed, and nothing when it changed nothing. {} for what only looked."""
        return dict(do="spending", act="back", mark=self.did) if self.did else {} if step.get("act") in ("sum", "biggest", "list", "where") else None

    def same(self, raw, today):
        """The yes was for what the table said then."""
        if self.table.load(today).raw != raw:
            raise RuntimeError("the expense table was changed while I asked, so I left it alone. Say it again")

    # ---- without a model ---------------------------------------------------------------
    def quick(self, text, window):
        if len(text) > 120:
            return None
        text = " ".join(text.casefold().replace("’", "'").split())
        asks = text.endswith("?")
        text = AFTER.sub("", POLITE.sub("", text).rstrip(".!? "))
        if m := UNDO.fullmatch(text):
            return dict(do="spending", act="remove")
        if m := ASKED.fullmatch(text):
            what, span = m["what"] or m["what2"], m["span"] or m["span2"]
            return dict(do="spending", act="sum", **self.kept(what=what and self.bare(what), period=span)) if what or span else None
        if m := MOST.fullmatch(text):
            return dict(do="spending", act="biggest", **self.kept(period=m["span"]))
        if m := SHOW.fullmatch(text):
            single = m["last"] in ("last", "latest") and "expenses" not in text
            return dict(do="spending", act="list", **self.kept(period=m["span"], n=1 if single else None))
        if asks:
            return None
        if m := FIX.fullmatch(text):
            new, was = heard(m["sum"]), heard(m["was"])
            if new and was and self.last and time.monotonic() - self.at < FRESH and was[0] == self.last.amount:
                return dict(do="spending", act="change", was=str(was[0]), amount=str(new[0]), **self.kept(currency=new[1]))
            return None
        m = next((m for r in SPENT if (m := r.fullmatch(text))), None) or BARE.fullmatch(text)
        got = m and heard(m["sum"])
        if not got or m.re is BARE and not got[1] or m.re is not BARE and m.groupdict().get("early") and m["day"]:
            return None
        if not got[1] and " spent " in m[0] and got[0] <= 24 and got[0] == got[0].to_integral() and "." not in m["sum"] and m["what"].split()[-1] in TIMES:
            return None             # hours or money: the planner asks
        return dict(do="spending", act="add", amount=str(got[0]), what=self.bare(m["what"]), **self.kept(currency=got[1], when=m.groupdict().get("early") or m["day"]))

    def bare(self, what):
        return re.sub(r"^(?:a|an|some|my) ", "", what)

    def kept(self, **what):
        return {k: v for k, v in what.items() if v}

    def told(self, step):
        return dict(add="Noted an expense", sum="Added up your expenses", biggest="Looked for the biggest expense", list="Looked at your expenses", remove="The last expense", change="An expense", where="Your expense table").get(step.get("act"), "Expenses")
