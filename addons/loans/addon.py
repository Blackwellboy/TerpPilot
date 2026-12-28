"""Who has what: things that were lent, things that were borrowed and parcels on their way, with the day they are due.

One small file, loans.json, read again before every change and after it. What came back stays in it as done.
"""
import json
import re
from datetime import date, timedelta

DAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
MONTHS = "january february march april may june july august september october november december".split()
NUMBERS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())} | {"a": 1, "an": 1}
KINDS = ("lent", "borrowed", "parcel")
MOST = 500                          # that many can be open at once
WHO = r"(?P<who>[A-Z][\w'’-]*(?: [A-Z][\w'’-]*)?)"
THING = r"(?:my|the|a|an|his|her|their|some) (?P<thing>[\w'’-]+(?: [\w'’-]+){0,3}?)"
UNTIL = r"(?: (?:until|till|by) (?P<due>[\w ]+))?"
ADD = [("lent", re.compile(rf"I (?:just |have )?(?:lent|loaned) {WHO} {THING}{UNTIL}")),
       ("lent", re.compile(rf"I (?:just |have )?(?:lent|loaned) {THING} to {WHO}{UNTIL}")),
       ("borrowed", re.compile(rf"I (?:just |have )?borrowed {THING} from {WHO}{UNTIL}"))]
BACK = [("lent", re.compile(rf"{WHO} (?:gave|brought) (?:me )?(?:back )?{THING}(?: back)?")),
        ("borrowed", re.compile(rf"I (?:gave|brought) {WHO} {THING} back")), ("borrowed", re.compile(rf"I (?:gave|brought) {THING} back to {WHO}"))]
HAS = re.compile(rf"(?:who (?:still )?has|who did i (?:lend|loan)|when (?:is|are)|where (?:is|are)) {THING}(?P<end> due| due back| to)?", re.I)
LISTS = [("lent", re.compile(r"(?:what (?:have|did) i (?:lent|lend|loaned|loan)(?: out)?|who (?:still )?has (?:something|anything|things|stuff) of mine)", re.I)),
         ("borrowed", re.compile(r"what (?:have|did) i borrow(?:ed)?", re.I)),
         ("parcel", re.compile(r"(?:what|which) (?:parcels|packages) (?:am i waiting for|are on their way)", re.I)),
         ("due", re.compile(r"what(?: is|'s) (?:due back|overdue)(?: soon)?", re.I))]
# With one of these in it the sentence says more than a thing and a name, so the planner reads it.
MORE = set("and but or because so which that who when if then than yesterday today tonight tomorrow ago last again not never back until till for by "
           "to for from in on at with money call email attention hand is was has had".split())


def today():
    return date.today()


def plain(value, most=60):
    """One line of text out of whatever a model wrote."""
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        return ""
    return " ".join("".join(c if c.isprintable() else " " for c in str(value)).split())[:most].strip(" .,;")


def bare(thing):
    return re.sub(r"^(?:my|the|a|an|his|her|their|our|your|some) (?=.)", "", plain(thing), flags=re.I)


def words(thing):
    return set(re.findall(r"\w+", bare(thing).lower()))


def ahead(n, unit, now):
    if unit.startswith("day"):
        return now + timedelta(days=n)
    if unit.startswith("week"):
        return now + timedelta(weeks=n)
    month = now.month - 1 + n
    year, month = now.year + month // 12, month % 12 + 1
    last = (date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)).day
    return date(year, month, min(now.day, last))


def when(said, now):
    """The day somebody means, or an error. Nothing is guessed: 3/4 is another day in another country."""
    s = re.sub(r"^(?:(?:on|by|until|till|for|before|due|this|the) )+", "", re.sub(r"[,.]", " ", plain(said).lower()).strip())
    s = " ".join(s.split())
    s = re.sub(r"\b(\d+)(?:st|nd|rd|th)\b", r"\1", s).replace(" of ", " ")
    simple = {"today": 0, "tonight": 0, "tomorrow": 1, "day after tomorrow": 2, "next week": 7, "yesterday": -1}
    if s in simple:
        return now + timedelta(days=simple[s])
    if s in ("next month", "end month", "end the month"):
        return ahead(1, "month", now) if s == "next month" else ahead(1, "month", now.replace(day=1)) - timedelta(days=1)
    try:
        if re.fullmatch(r"\d{4}-\d\d-\d\d", s):
            day = date.fromisoformat(s)
            if abs((day - now).days) > 3660:
                raise ValueError
            return day
        m = re.fullmatch(r"(next )?(\w+day)", s)
        if m and m[2] in DAYS:                                      # always the first one that comes, and the answer names the date
            return now + timedelta(days=(DAYS.index(m[2]) - now.weekday() - 1) % 7 + 1)
        m = re.fullmatch(r"(?:in )?(\w+) (days?|weeks?|months?)", s)
        if m and (m[1] in NUMBERS or re.fullmatch(r"[0-9]{1,3}", m[1])):
            n = NUMBERS[m[1]] if m[1] in NUMBERS else int(m[1])
            if n <= 366:
                return ahead(n, m[2], now)
        m = re.fullmatch(r"([0-9]{1,2}) ([a-z]+)(?: ([0-9]{4}))?", s) or re.fullmatch(r"([a-z]+) ([0-9]{1,2})(?: ([0-9]{4}))?", s)
        if m:
            day, month = (m[1], m[2]) if m[1].isdigit() else (m[2], m[1])
            found = [i + 1 for i, x in enumerate(MONTHS) if month in (x, x[:3])]
            if found and m[3]:
                got = date(int(m[3]), found[0], int(day))
                if abs((got - now).days) <= 3660:
                    return got
            elif found:
                got = date(now.year, found[0], int(day))
                return got if got >= now else date(now.year + 1, found[0], int(day))
    except (ValueError, OverflowError):
        pass
    raise RuntimeError(f"I did not understand the day \"{plain(said, 40)}\", so nothing was written down. Say it like 30 December or in two weeks")


def spoken(iso, now):
    day = date.fromisoformat(iso)
    near = {-1: "yesterday", 0: "today", 1: "tomorrow"}.get((day - now).days)
    return near or f"{DAYS[day.weekday()].title()}, {day.day} {MONTHS[day.month - 1].title()}" + (f" {day.year}" if day.year != now.year else "")


def right(e):
    """Is this an entry as this add-on writes them? The file is on the user's PC, so anything can stand in it."""
    try:
        for key in ("since", "due", "done"):
            if e[key] or key == "since":
                date.fromisoformat(e[key])
        return (type(e["id"]) is int and e["kind"] in KINDS and isinstance(e["who"], str) and isinstance(e["thing"], str) and bool(e["thing"])
                and set(e) == {"id", "kind", "thing", "who", "since", "due", "done"})
    except (KeyError, TypeError, ValueError):
        return False


class Addon:
    DO = {"loans"}
    WHOLE = True                    # names are known by their capital
    PROMPT = """
    You keep a list of what the user lent, borrowed, or expects as a parcel, and when it is due. What came of it is told by itself.
    {"do":"loans","act":"lent","thing":"drill","who":"Sam","due":"friday"}      the user gave it to Sam. "borrowed": the user has it from Sam. "parcel": it is on its way, who is the shop
    {"do":"loans","act":"back","thing":"drill","who":"Sam"}      it was given back, or the parcel arrived
    {"do":"loans","act":"due","thing":"drill","due":"in two weeks"}      another day
    {"do":"loans","act":"list","which":"lent"}      also borrowed, parcel, due (overdue or soon), all. With "who" or "thing" only those
    {"do":"loans","act":"forget","thing":"drill"}      take it off the list, only when the user wants it deleted
    due is the day in the user's words, or yyyy-mm-dd. Leave out due and who when the user did not say them. Never make up a name or a day.
    This list is not a reminder, not money at a bank, and does not track a parcel on the internet.
    """

    def __init__(self, host):
        self.host = host
        self.file = host.data / "loans.json"
        self.changes, self.mark = {}, 0         # what undo can take back: {mark: (id, before, after)}
        self.last, self.lost = None, ""
        try:
            self.known = self.read()
        except RuntimeError:
            self.known = []                     # serve reads again, and says it

    # ---- the file

    def read(self):
        """What is in the file now. One that is damaged is kept under another name, never written over."""
        try:
            text = self.file.read_text("utf-8")
        except FileNotFoundError:
            return []
        except UnicodeDecodeError:
            text = ""
        except OSError:
            raise RuntimeError("I cannot read the list of loans right now") from None
        try:
            got = json.loads(text)
        except (ValueError, RecursionError):
            got = None
        if isinstance(got, list) and all(map(right, got)) and len({e["id"] for e in got}) == len(got):
            return got
        n = 1
        while (beside := self.file.with_name(f"loans-damaged-{n}.json")).exists():
            n += 1
        try:
            self.file.replace(beside)
        except OSError:
            raise RuntimeError("the list of loans is damaged and I cannot put it aside, so I left it alone") from None
        self.lost = f"The old list was damaged. I kept it as {beside.name} and began a new one. "
        return []

    def write(self, entries):
        self.host.keep("loans.json", json.dumps(entries, ensure_ascii=False, indent=1))
        if self.read() != entries:
            raise RuntimeError("the list of loans did not take the change")
        self.known = entries

    def change(self, entries, before, after):
        """Puts one entry in place of another. before is None for a new one, after is None for one that goes."""
        new = [after if e == before else e for e in entries] if before else entries + [after]
        self.write([e for e in new if e])
        self.mark += 1
        self.changes[self.mark] = ((before or after)["id"], before, after)
        self.changes.pop(self.mark - 50, None)
        self.last = self.mark

    # ---- which one is meant

    def find(self, entries, thing, who, kind=""):
        """All that fit. A thing with exactly those words comes before one that has more."""
        want = words(thing)
        fit = [e for e in entries if (not kind or e["kind"] == kind) and (not who or words(who) <= words(e["who"])) and want <= words(e["thing"])]
        return [e for e in fit if words(e["thing"]) == want] or fit

    def one(self, entries, thing, who, kind):
        if not words(thing) and not who:
            raise RuntimeError("say which thing you mean")
        found = self.find([e for e in entries if not e["done"]], thing, who, kind)
        if not found:
            raise RuntimeError(f"there is no {bare(thing) or 'open thing'}{' with ' + who if who else ''} on the list")
        if len(found) > 1:
            raise RuntimeError("that could be more than one, so I changed nothing. Which do you mean: " + self.names(found) + "?")
        return found[0]

    def names(self, found):
        short = [f"the {e['thing']}" + (f" {'with' if e['kind'] == 'lent' else 'from'} {e['who']}" if e["who"] else "") for e in found[:4]]
        return ", or ".join(short) + (", or another" if len(found) > 4 else "")

    def line(self, e):
        now = today()
        late = bool(e["due"]) and date.fromisoformat(e["due"]) < now
        day = spoken(e["due"], now) if e["due"] else ""
        if e["kind"] == "parcel":
            return f"The {e['thing']}{' from ' + e['who'] if e['who'] else ''} " + (
                f"should have arrived {day if day == 'yesterday' else 'by ' + day}." if late else f"should arrive by {day}." if day else "is on its way.")
        first = f"{e['who']} has the {e['thing']}" if e["kind"] == "lent" else f"You have the {e['thing']} from {e['who']}"
        on = day if day in ("yesterday", "today", "tomorrow") else "on " + day
        return first + (f", overdue: it was due {on}." if late else f", due back {on}." if day else ", with no day set.")

    # ---- the steps

    def serve(self, step, window):
        self.last = None                                    # way_back is asked right after this
        act = plain(step.get("act")).lower()
        entries = self.read()
        self.known = entries
        lost, self.lost = self.lost, ""
        try:
            return lost + self.act(act, step, entries)
        except RuntimeError as e:
            raise RuntimeError(lost + str(e)) from None

    def act(self, act, step, entries):
        thing, who, now = bare(step.get("thing")), plain(step.get("who"), 40), today()
        if who.lower() in ("me", "i", "myself", "user", "the user"):
            who = ""
        if act in KINDS:
            return self.add(act, thing, who, step, entries, now)
        if act == "list":
            return self.tell(thing, who, plain(step.get("which")).lower(), entries, now)
        if act == "undo":
            return self.undo(step, entries)
        if act not in ("back", "due", "forget"):
            raise RuntimeError("I can only write down, change and list what was lent, borrowed or sent")
        kind = plain(step.get("which")).lower()
        e = self.one(entries, thing, who, kind if kind in KINDS else "")
        if act == "back":
            self.change(entries, e, e | {"done": now.isoformat()})
            return {"lent": f"{e['who']} gave back the {e['thing']}", "borrowed": f"You gave back the {e['thing']} to {e['who']}",
                    "parcel": f"The {e['thing']} arrived"}[e["kind"]] + ". It is off the open list."
        if act == "due":
            new = e | {"due": when(step.get("due"), now).isoformat()}
            if new != e:
                self.change(entries, e, new)
            return self.line(new)
        if not self.host.approve(f"Delete the {e['thing']} from the list of loans", self.line(e)):
            return "All right, it stays on the list."
        if self.read() != entries:                          # the question can stand there for long
            raise RuntimeError("the list changed while I asked, so I deleted nothing")
        self.change(entries, e, None)
        return f"The {e['thing']} is off the list."

    def add(self, kind, thing, who, step, entries, now):
        if not words(thing):
            raise RuntimeError("say what it was")
        if not who and kind != "parcel":
            raise RuntimeError("say who has it" if kind == "lent" else "say who it is from")
        due = when(step["due"], now).isoformat() if step.get("due") else ""
        opened = [e for e in entries if not e["done"]]
        if any((e["kind"], words(e["thing"]), e["who"].lower()) == (kind, words(thing), who.lower()) for e in opened):
            raise RuntimeError("that is on the list already. Say another day if you want to change it")
        if len(opened) >= MOST:
            raise RuntimeError(f"there are {MOST} open things on the list, and that is the most it takes")
        e = dict(id=max([e["id"] for e in entries], default=0) + 1, kind=kind, thing=thing, who=who, since=now.isoformat(), due=due, done="")
        self.change(entries, None, e)
        return "Written down. " + self.line(e)

    def tell(self, thing, who, which, entries, now):
        opened = [e for e in entries if not e["done"]]
        found = self.find(opened, thing, who, which if which in KINDS else "")
        soon = max(0, min(self.host.options["soon"], 3660))
        if which == "due":
            found = [e for e in found if e["due"] and (date.fromisoformat(e["due"]) - now).days <= soon]
        if not found and thing:
            done = [e for e in self.find(entries, thing, who, which if which in KINDS else "") if e["done"]]
            if done:
                e = max(done, key=lambda e: (e["done"], e["id"]))
                return f"The {e['thing']} {'arrived' if e['kind'] == 'parcel' else 'was given back'}: {spoken(e['done'], now)}."
        if not found:
            about = f" for {thing}" if thing else f" for {who}" if who else ""
            return {"lent": f"There is nothing lent out on the list{about}.", "borrowed": f"There is nothing borrowed on the list{about}.",
                    "parcel": f"There is no parcel on the list{about}.",
                    "due": f"Nothing on the list is overdue or due in the next {soon} days{about}."}.get(which, f"There is nothing open on the list{about}.")
        found.sort(key=lambda e: (e["due"] or "9999", e["id"]))
        return " ".join(self.line(e) for e in found[:8]) + (f" And {len(found) - 8} more." if len(found) > 8 else "")

    def undo(self, step, entries):
        mark = step.get("mark", max(self.changes, default=None))
        if type(mark) is not int or mark not in self.changes:
            raise RuntimeError("there is no change to the list of loans that I can take back")
        number, before, after = self.changes[mark]
        if next((e for e in entries if e["id"] == number), None) != after:
            raise RuntimeError("that one was changed again since, so I left it alone")
        new = [before if e["id"] == number else e for e in entries] if after else sorted(entries + [before], key=lambda e: e["id"])
        self.write([e for e in new if e])
        del self.changes[mark]
        e = before or after
        return f"Taken back. {self.line(e)}" if before and not e["done"] else f"Taken back. The {e['thing']} is off the list."

    def way_back(self, step):
        """The change this one made. {} when it made none, so that "undo that" goes to what was done before it."""
        return dict(do="loans", act="undo", mark=self.last) if self.last else None if plain(step.get("act")).lower() == "undo" else {}

    # ---- the user's own words

    def quick(self, text, window):
        s = " ".join(text.split()).rstrip(".?!")
        if len(s) > 120:
            return None
        s = re.sub(r"^(?:Hey |Please |please )|,? please$", "", s)
        for which, form in LISTS:
            if form.fullmatch(s):
                return dict(do="loans", act="list", which=which)
        if re.fullmatch(r"(?:undo|take back) the last loan", s, re.I):
            return dict(do="loans", act="undo")
        if m := HAS.fullmatch(s):                           # only about something that is on the list
            return dict(do="loans", act="list", thing=m["thing"], more=True) if self.sure(m["thing"]) else None
        for kind, form in ADD:
            if (m := form.fullmatch(s)) and not words(m["thing"]) & MORE:
                step = dict(do="loans", act=kind, thing=m["thing"], who=m["who"], more=True)
                if m["due"]:
                    try:
                        when(m["due"], today())
                    except RuntimeError:
                        return None
                    step["due"] = m["due"]
                return step
        for kind, form in BACK:                             # Sam gives back what was lent, and I what was borrowed
            if (m := form.fullmatch(s)) and "back" in s.split() and self.sure(m["thing"], m["who"], kind):
                return dict(do="loans", act="back", which=kind, thing=m["thing"], who=m["who"], more=True)
        return None

    def sure(self, thing, who="", kind=""):
        return len(self.find([e for e in self.known if not e["done"]], thing, who, kind)) == 1

    def told(self, step):
        return {"list": "Looked at your loans", "undo": "Took back a change to your loans"}.get(step.get("act"), "Changed your loans")
