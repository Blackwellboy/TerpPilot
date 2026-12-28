"""The best one on several pages of results, without a model: "go through all the pages and find the cheapest", "check the next three pages for one under 50",
"is there a cheaper one on the other pages".

results.py knows what stands on one page and compares it, trail.py finds the page's own pager, presses it and sees that the page changed, webstate.py tells a wall
from a list. This only goes from one to the next: slowly, at most ten pages or as many as he said, and for at most a minute. What it did not see it says.
Nothing is pressed but the pager, and on the way back to the answer the address of a page he was on may be opened again."""
import re
import time
from dataclasses import dataclass, field, replace
from urllib.parse import urlsplit

import reflex
import results
import trail
import undo
import webstate
from page import comtypes                   # through there, because it first says how this program uses threads
from pc import Declined, Trouble
from pilot import Halt, Private, Stop, Unsure

MOST, FURTHEST = 10, 50                     # pages, when he says none, and whatever he says
APART = 1.0                                 # seconds between two pages, so that no site is hammered
TURNING, ALL = 45, 60                       # no new page after so many seconds, so that the way back fits into the minute

# ---- his words ----------------------------------------------------------------
MANY = r"(?P<n>\w+(?: (?:one|two|three|four|five|six|seven|eight|nine))?)"
OF = r"(?: of (?:the )?(?:search )?results)?"
PAGES = (rf"(?:(?P<first>(?:the )?(?:first|top) {MANY} (?:result )?pages)|(?P<next>(?:the )?next (?:{MANY.replace('<n>', '<m>')} (?:result )?pages|(?P<one>page)))|"
         r"(?P<others>(?:all |any |each )?(?:of )?(?:the )?(?:other|remaining|following|rest of the) (?:result )?pages|another page)|(?P<all>(?:(?:all|every one|each) (?:of )?(?:the |these |those )?(?:result )?pages|(?:every|each)(?: single)? (?:result )?page)))" + OF)
THING = rf"(?:{results.NOUN}|{results.SORT})s?"
WALK = r"(?:(?:go|look|search|flip|click|scan|run|browse|read|page) (?:through|over|across|on|in|at)|check(?: out)?|search|scan|go to|browse|read)"
GIVE = r"(?:find|get|tell|show|give|pick|see|look for|search for)(?: me| us)?(?: out)?(?: (?:what|which)(?:'s| is| one is| one's))?"
BEST = rf"(?:the )?{results.BEST}(?: {THING})?"
BETTER = r"(?:(?P<cheaper>cheaper|less expensive|lower priced|more affordable)|(?P<nicer>(?:better|higher)(?: |-)rated)|(?P<faster>faster|quicker))"
A = rf"(?:an?|any|some|anything|something) {BETTER}(?: {THING})?"
ONE = rf"(?:(?:one|ones|any|anything|something|an?|some)(?: {THING})?|{THING})"
TAIL, THERE = r"(?P<tail>(?: .+)?)", r"(?:on|across|in|from|over|through|of|among)"
SEE = r"(?:(?:see|check|look|tell me|find out) (?:if|whether) (?:there's|there is|there are)|is there|are there|find(?: me)?|look for|do you see)"
ASKS = [re.compile(rule) for rule in (
    rf"{WALK} {PAGES} (?:and|to|then|and then) {GIVE} (?:{BEST}|{A})(?: is)?{TAIL}",
    rf"{WALK} {PAGES} (?:and|to|then|and then) {GIVE} {ONE}(?P<must> .+)",
    rf"{WALK} {PAGES} for (?:{BEST}|{A}){TAIL}",
    rf"{WALK} {PAGES} for {ONE}(?P<must> .+)",
    rf"(?:{GIVE}|(?:what|which)(?:'s| is| one is)) {BEST}(?P<mid>(?: .+?)?) {THERE} {PAGES}{TAIL}",
    rf"{SEE} {A}(?P<mid>(?: .+?)?) {THERE} {PAGES}{TAIL}",
    rf"{SEE} {ONE}(?P<must> .+?) {THERE} {PAGES}",
    rf"(?:do|does) {PAGES} have (?:{A}{TAIL}|{ONE}(?P<must> .+))")]


def asked_pages(said):
    """His words as a step, or nothing when one of them is not understood. said: as reflex.plain gives it."""
    if "page" not in said or len(said) > 130 or said.split()[-1] in reflex.UNFINISHED | {"and", "than", "over", "under", "or", "not", "is", "are", "most", "least"}:
        return None
    for rule in ASKS:
        m = rule.fullmatch(said)
        if not m:
            continue
        got = m.groupdict()
        ends = [results.limits(got.get(k) or "") for k in ("mid", "tail", "must")]
        if None in ends or got.get("must") and not ends[2] or ends[0] and ends[1]:
            continue
        want = ends[0] | ends[1] | ends[2]
        # words such as "here" are no limit, so "a phone on here" asks for nothing
        by = next((k for k in results.BY if got.get(k)), None) or ("price" if got.get("cheaper") else "rating" if got.get("nicer") else "time" if got.get("faster") else "rating" if "stars" in want and "under" not in want else "price")
        scope = next(k for k in ("first", "next", "others", "all") if got.get(k))
        step = dict(do="gather", scope=scope, by=by, **want)
        said_many = got.get("n") if scope == "first" else got.get("m")
        if got.get("one"):
            step["pages"] = 1
        elif said_many:
            n = dict(few=3, couple=2).get(said_many) or trail.counted(said_many)
            if not n:
                return None
            step["pages"] = n
        if got.get("cheaper") or got.get("nicer") or got.get("faster"):
            step["than"] = True
        return step | (dict(more=True) if not want else {})         # "with free delivery" may still come
    return None


# ---- what was seen --------------------------------------------------------------
@dataclass
class Sheet:
    """One page of the results as it was read."""
    items: list
    number: int = None                      # as its pager says, if it does
    url: str = ""
    whole: bool = True
    pager: object = field(default=None, repr=False)

    @property
    def keys(self):
        return {(i.key, i.price) for i in self.items}


def things(rows):
    """results.cards(), and where it took the picture and the name of one thing for two, only the one that has the price. An advert is one by its address, too."""
    items = results.cards(rows, ()) or []
    same = lambda i: (results.home(i.address), i.name)
    priced = {same(i) for i in items if i.price is not None}
    kept = [i for i in items if i.price is not None or i.sold or same(i) not in priced]
    if len(kept) < len(items):                  # the halves had shared an address, so each was known by its words
        kept = results.numbered([replace(i, key=results.home(i.address) if i.address else "") for i in kept])
    return [replace(i, ad=i.ad or bool(trail.ADVERT.search(i.address))) for i in kept]


def compared(sheets, want):
    """(all the things once, those that fit, the best ones first, the sign of their money). Raises Unsure where the pages cannot be compared."""
    low, all_ = {}, results.merge(*[s.items for s in sheets])
    for i in (i for s in sheets for i in s.items if i.price is not None and not i.sold):
        low[i.key] = min(low.get(i.key, i), i, key=lambda i: i.price)
    for n, i in enumerate(all_):                # the same thing at two prices: merge() keeps the one it saw first, but the lower one is the answer
        x = low.get(i.key)
        if x and i.price is not None and (x.money, x.per) == (i.money, i.per) and x.price < i.price:
            all_[n] = replace(i, **{k: getattr(x, k) for k in ("price", "low", "upto", "old", "sure", "row")})
    base, some, sign = results.sorted_out(all_, want)
    return base, some, results.pick(some, want["by"], len(some) or 1), sign


def stands(sheets, item):
    """The page that the best one stands on: the first with this price, for an advert comes again on every page."""
    return next((s for s in sheets if (item.key, item.price) in s.keys), next((s for s in sheets if any(i.key == item.key for i in s.items)), sheets[0]))


plural = lambda n, word: f"{n:,} {word}{'s' * (n != 1)}"


def named(sheet, sheets):
    """On which page, in words: by its own number, or else by when it was looked at."""
    return f"on page {sheet.number}" if sheet.number else "on the page you started from" if sheet is sheets[0] else f"{plural(sheets.index(sheet), 'page')} further on"


def summed(sheets, want, than=None):
    """(what he hears, the page where the answer stands, the answer itself; None and None without one). than: the best one of the page he started from, when he asked for a better one."""
    by = want["by"]
    base, some, top, sign = compared(sheets, want)
    said, head = results.described(want, sign), f"{plural(len(sheets), 'page')}, {plural(len(base), 'thing')}."
    if not top:
        if said and not some:
            return f"{head} None of them is {said}, as far as the pages say.".replace("is with", "comes with").replace(" that are nonstop", " nonstop"), None, None
        return f"{head} None of them shows {dict(time='how long it takes', rating='a rating', reviews='any reviews').get(by, 'a price')}.", None, None
    best, out = top[0], [head]
    if said:
        out.append(f"{len(some)} {'is' if len(some) == 1 else 'are'} {said}.".replace("are with", "come with").replace("is with", "comes with").replace(" that are nonstop", " nonstop"))
    where = stands(sheets, best)
    if than is not None and results.value(best, by) >= results.value(than, by):
        kind = dict(price="cheaper", rating="rated higher", time="faster")[by]
        return " ".join(out + [f"None is {kind} than {results.tell(than)}, {named(stands(sheets, than), sheets)}."]), stands(sheets, than), than
    out.append(f"The {results.BY[by]} is {results.tell(best)}, {named(where, sheets)}.")
    if than is not None:
        out.append(f"Where you started it was {results.tell(than, False)}.")
    if best.ad and (real := results.pick([i for i in some if not i.ad], by)):
        out.append(f"The {results.BY[by]} that is not an advert is {results.tell(real[0], False)}, {named(stands(sheets, real[0]), sheets)}.")
    if best.bid and by == "price" and (real := results.pick([i for i in some if not i.bid], by)):
        out.append(f"The {results.BY[by]} with a fixed price is {results.tell(real[0], False)}, {named(stands(sheets, real[0]), sheets)}.")
    blank = sum(results.value(i, by) is None and not i.sold for i in some)
    if blank:
        out.append(f"{blank} {'shows' if blank == 1 else 'show'} no {dict(time='duration', rating='rating', reviews='reviews').get(by, 'price')}.")
    unsaid = sum(results.fits(i, want) is None and not i.sold and results.value(i, by) is not None and results.value(i, by) < results.value(best, by) for i in base)
    if unsaid:
        out.append(f"{unsaid} {'is' if unsaid == 1 else 'are'} {dict(price='cheaper', rating='rated higher').get(by, 'ahead of it')}, but {'does' if unsaid == 1 else 'do'} not clearly say whether the rest fits.")
    return " ".join(out), where, best


def ended(p):
    """Does the pager itself say that no page comes after this one?"""
    return bool(p) and not p.next and ("next" in p.off or p.now is not None and p.now == p.last)


def nearest(p, to):
    """Which way to a page whose number does not show: a number nearer to it than one step brings him, or next or previous."""
    now = p.now
    step = "next" if now < to else "previous"
    after = now + (1 if now < to else -1)
    n = min((n for n, r in p.numbers.items() if n != now and r["role"] in trail.PRESS and r["enabled"]), key=lambda n: abs(n - to), default=None)
    return ("page", n) if n is not None and abs(n - to) < abs(after - to) else (step, None)


class Gather:
    DO = {"gather"}
    PROMPT = """
    {"do":"gather","by":"price","scope":"all"}     goes through several pages of results and says the best one with its page. "scope": all, others, "first" or "next" with "pages":3. "by" and limits as in results. "than":true when he wants a cheaper or better one than here."""
    SHORT = '''gather: {"do":"gather","by":"price","scope":"all"} the same on all pages.'''
    WHEN = re.compile(r"(?i)\b(?:all|other|next|first|every|each)\b.*\bpages?\b")

    def __init__(self, host):
        self.host, self.turner, self.outcome = host, trail.Trail(host), ""
        self.clock, self.sleep, self.began, self.last = time.perf_counter, time.sleep, 0, 0

    def quick(self, said, window):
        if "page" not in said or window is None or not hasattr(window, "tap") or str(window.app).casefold() not in reflex.BROWSERS:
            return None
        return asked_pages(said)

    # ---- one page -------------------------------------------------------------
    def nap(self, seconds):
        """Wait, and hear "stop" while waiting."""
        end = self.clock() + seconds
        while True:
            self.host.terppilot.check()
            left = end - self.clock()
            if left <= 0:
                return
            self.sleep(min(left, .1))

    @staticmethod
    def look(page):
        """The page as it is now. Between two pages there is nothing to read for a moment."""
        try:
            page.steady()
        except Private:
            raise
        except Stop:
            pass

    def blocked(self, page):
        """What stands in place of the results, in a sentence, or nothing. A page that is still coming gets a moment."""
        end = self.clock() + 4
        while (it := webstate.of(page)) and it.kind in ("loading", "blank") and self.clock() < end:
            self.nap(.25)
            self.look(page)
        return f"{it.text} {it.help}".strip() if it and it.kind != "soldout" else ""

    def read(self, page, before=frozenset()):
        """The page once its list stands still. before: what the page before it had, which can stay for a moment after its number has changed."""
        end, had = self.clock() + 4, None
        while True:
            self.host.terppilot.check()
            late = self.clock() > end
            try:
                rows = self.turner.whole(page)
                items = things(rows)
            except Unsure:                      # it changed while it was read
                if late:
                    raise
                rows, items = [], []
            sheet = Sheet(items, url=page.url)
            if late or items and sheet.keys == had and sheet.keys - before:
                break
            had = sheet.keys
            self.nap(.25)
            if not rows:                        # the page itself can be another one by now
                self.look(page)
        if not items:                           # not clear as a whole: then what can be seen of it
            sheet.items, sheet.whole = results.Results(self.host).read(page)
        sheet.pager = trail.pager(rows, page.url)
        sheet.number = sheet.pager and sheet.pager.now
        return sheet

    def turn(self, page, act, n=None):
        """By the page's own pager, through the same question as any other press, and never sooner than a second after the last one."""
        self.nap(max(0, self.last + APART - self.clock()))
        try:
            self.turner.turn(page, act, n)
        finally:
            self.last = self.clock()

    # ---- back to where the answer stands ----------------------------------------
    def shows(self, page, sheet, item):
        """Is this the page: the answer stands on it at its price, or, without an answer, most of what was there."""
        now = Sheet(things(self.turner.whole(page)) or results.Results(self.host).read(page)[0]).keys
        return (item.key, item.price) in now if item else len(now & sheet.keys) > .5 * len(sheet.keys)

    def reach(self, page, sheet, sheets, item=None):
        """Bring that page back in front. Says whether it is there, and that is read from the page."""
        own = trail.opens(sheet.url) and not any(s is not sheet and trail.same_place(s.url) == trail.same_place(sheet.url) for s in sheets)
        press = True
        for _ in range(MOST + 2):
            self.host.terppilot.check()
            try:
                page.steady()
                bad = self.blocked(page)
                if not bad and self.shows(page, sheet, item):
                    return True
            except (Stop, comtypes.COMError):
                bad = "it cannot be read"
            if self.clock() - self.began > ALL:
                return False
            try:
                p = trail.pager(self.turner.whole(page), page.url) if press and not bad else None
                if p and sheet.number and p.now != sheet.number and (sheet.number in p.numbers or p.make and not own):
                    self.turn(page, "page", sheet.number)
                elif own:                       # its own address, once: loading it again and again helps nobody
                    own = False
                    self.visit(page, sheet, item)
                elif p and p.now and sheet.number and p.now != sheet.number:
                    self.turn(page, *nearest(p, sheet.number))
                elif p and p.previous:
                    self.turn(page, "previous")
                else:
                    return False
            except Declined:
                return False
            except (Stop, Trouble, comtypes.COMError):
                press = False
        return False

    def returned(self, page, start, e):
        """It ended before anything was compared: he is brought back from where that was, and the error says so."""
        why = "the page changed while I read it" if isinstance(e, comtypes.COMError) else str(e).rstrip(".")
        try:
            page.steady()
            if self.shows(page, start, None):
                return e                        # nothing was turned
        except (Stop, comtypes.COMError):
            pass
        try:                                    # a wall is the better reason
            why = self.blocked(page).rstrip(".") or why
        except (Stop, comtypes.COMError):
            pass
        return Trouble(why + (". You are back where you started" if self.reach(page, start, [start]) else ". I could not get back to where you started"))

    def visit(self, page, sheet, item):
        """Open the address of a page he was on a moment ago."""
        self.nap(max(0, self.last + APART - self.clock()))
        was = undo.spot(page)
        page.visit(sheet.url)
        self.last = self.clock()
        page.steady()
        undo.went(self.host.terppilot, self.host.desktop, was)
        self.settle(page, sheet, item)

    def settle(self, page, sheet, item):
        end = self.clock() + 4
        while self.clock() < end:
            try:
                if self.shows(page, sheet, item):
                    return
            except (Stop, comtypes.COMError):
                pass
            self.nap(.25)

    # ---- all of it --------------------------------------------------------------
    @staticmethod
    def asked(step):
        """(limits and what to compare by, which pages, how many, a better one than here?), checked: a brain writes the step too."""
        want = results.Results.asked({k: v for k, v in step.items() if k in ("by", "under", "over", "stars", "votes", "ad", "sold", "free", "direct", "incl", "money")})
        scope = str(step.get("scope") or ("first" if step.get("pages") else "all"))
        if scope not in ("all", "others", "first", "next"):
            raise Trouble('"scope" is all, others, first or next')
        try:
            n = int(step["pages"]) if step.get("pages") is not None else None
        except (TypeError, ValueError):
            raise Trouble('"pages" has to be a number') from None
        if n is not None and n < 1:
            raise Trouble('"pages" has to be a number above zero')
        if n is None and scope in ("first", "next"):
            n = 1 if scope == "next" else MOST
        than = step.get("than") is True
        if than and want["by"] not in ("price", "rating", "time"):
            raise Trouble('"than" goes with price, rating or time')
        return want, scope, min(n or MOST, FURTHEST), than

    def serve(self, step, window):
        self.outcome, page, me = "", window, self.host.terppilot
        if page is None or not hasattr(page, "tap") or str(page.app).casefold() not in reflex.BROWSERS:
            raise Trouble("there is no web page in front")
        want, scope, most, than = self.asked(step)
        self.began = self.clock()
        self.last = self.began - APART
        page.steady()                           # refuses a site that he hides
        if not page.doc:
            raise Unsure("there is no page here")
        if bad := self.blocked(page):
            raise Trouble(bad.rstrip("."))
        start = self.read(page)
        if not start.pager:
            raise Unsure("no page numbers, and no next or previous page that is certain")
        base, _, top, _ = compared([start], want)          # what cannot be compared here is for the brain, before anything is pressed
        if not any(results.value(i, want["by"]) is not None for i in base):
            raise Unsure("nothing on this page says what to compare")
        if than and not top:
            raise Unsure("nothing here to compare the others with")
        than = top[0] if than else None
        sheets = [start]
        try:
            here = start
            if scope != "next" and start.number != 1 and (start.number or start.pager.previous):
                if not start.number:
                    raise Unsure("it is not to be seen which page this is")
                try:
                    self.turn(page, "page", 1)
                    if bad := self.blocked(page):
                        raise Trouble(bad.rstrip("."))
                    try:
                        here = self.read(page, start.keys)
                        sheets = [here] if scope == "first" and start.number > most and not than else [start, here]
                        compared(sheets, want)
                    except Unsure as e:         # a page was turned already, so this is no longer for somebody who begins with nothing done
                        raise Trouble(f"the first page cannot be compared: {e}") from None
                except (Stop, Trouble, comtypes.COMError) as e:
                    raise self.returned(page, start, e) from None
            why = self.walk(page, here, sheets, want, most + (scope == "next"), scope)
        except Halt:                            # he hears what there is so far
            me.report = f"Stopped. So far: {self.told_so_far(sheets, want, than)}"
            raise
        say, where, item = summed(sheets, want, than)
        say += why
        partly = sum(not s.whole for s in sheets)
        say += f" Of {plural(partly, 'page')} I only saw what was on the screen." if partly else ""
        try:
            sure = self.reach(page, where or start, sheets, item)
        except Halt:
            me.report = f"Stopped. {say}"
            raise
        if sure:
            say += f" {f'Page {where.number}' if where.number else 'That page'} is open now." if where else " You are back where you started." if len(sheets) > 1 else ""
        else:
            say += " I could not get back to that page." if where else " I could not get back to where you started."
        self.outcome = say
        return self.outcome

    @staticmethod
    def told_so_far(sheets, want, than):
        try:
            return summed(sheets, want, than)[0]
        except (Stop, Trouble):
            return f"{plural(len(sheets), 'page')}."

    def walk(self, page, here, sheets, want, most, scope):
        """Page after page into sheets. Gives why it ended there, as a sentence to add, or nothing if it is all that he wanted."""
        site = urlsplit(here.url).hostname
        for _ in range(most + 1):
            if (here.number if scope == "first" and here.number else len(sheets)) >= most:
                return "" if scope in ("first", "next") or ended(here.pager) else f" There may be more: I stop after {most} pages."
            if ended(here.pager):
                return " There are no further pages."
            if not (here.pager and (here.pager.next or here.number and here.number + 1 in here.pager.numbers)):
                return " I see no way to a further page there."
            if self.clock() - self.began > TURNING:
                return " I stopped there, because it took so long."
            try:
                self.turn(page, "next")
                bad = self.blocked(page)
            except Declined:
                raise
            except (Stop, Trouble, comtypes.COMError) as e:
                bad = f"{str(e).rstrip('.')}." if isinstance(e, (Stop, Trouble)) else "The page changed while I read it."
                try:                            # a wall is the better reason
                    page.steady()
                    bad = self.blocked(page) or bad
                except (Stop, comtypes.COMError):
                    pass
            if bad:
                return f" I did not get further: {bad[:1].lower() + bad[1:]}"
            if urlsplit(page.url).hostname != site:
                return " The next page led to another site, so I stopped there."
            try:
                now = self.read(page, here.keys)
            except (Stop, comtypes.COMError):
                return " The page after that could not be read clearly, so I stopped there."
            now.number = now.number or here.number and here.number + 1
            if now.number and any(s.number == now.number for s in sheets):      # the one he started from
                if now.number == here.number:
                    return " The next page showed the same again."
                here = now
                continue
            if not now.keys - set().union(*(s.keys for s in sheets)):
                return " The next page showed the same things again."
            try:
                compared([*sheets, now], want)
            except (Stop, Trouble) as e:
                return f" I stopped before {'page ' + str(now.number) if now.number else 'the page after that'}: {str(e).replace(' here', ' there').rstrip('.')}."
            sheets.append(now)
            here = now
        return ""

    # ---- the rest of what an add-on has -------------------------------------------
    def around(self):
        return ""

    def told(self, step):
        return self.outcome.rstrip(".") or "Looked through the pages"

    def stop(self):
        pass                                    # it asks before every move whether he said stop

    def close(self):
        self.turner.close()
