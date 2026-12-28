"""Late, or still in line: what he wanted at a time that has gone by, and what waits behind something else.

  Late    a request for a time, or what he wanted after a watch, that did not get its turn when it was due: the PC slept, this program was closed, or a question stood open for long.
          All of it is told in one go and with one question, once he is there to hear it. What only shows or reads something is done with a word, if it is not older than half an hour
  Line    what stands behind the work or the question of this moment. The bar shows it, and "what's waiting?", "skip that one" and "do the last one first" are answered at once

A yes here only brings a request to its turn. What it sends or deletes then asks for itself, as ever.
"""
import ctypes as c
import re
import threading
import time
from ctypes import wintypes as w

import door
import effects
import native
import pc
import tongue
import words
from when import clock

SOON = 180          # seconds that nobody calls late: until then it is simply done
STALE = 1800        # older than that, and he is asked about the harmless ones as well: nobody expects a window to open any more
AWAY = 300          # seconds without a key or the mouse, and he is not there to be asked

# ---- what only shows, reads or tells ----------------------------------------
LOOKS = re.compile(r"(?:(?:please|just|now|can you|could you) )*(?:(?:open|bring) up|open(?! source)|(?:show|display)(?= (?:me|us|my|the|all|what|today|tomorrow)\b)|read|tell me|let me know|play|pause|look (?:at|up|for)|search|google|find|(?:what|what's|how|who|when|where|which)(?! (?:about|if)\b)|"
                   r"check (?:if|whether|that|how|what|when|who|for|(?:my|the) (?:mail|mails|email|emails|inbox|messages|calendar|weather|news|time|price|score|status|traffic|build)\b))(?!\S)")
MORE = re.compile(r"(?:my|the) [\w' ]+")                  # "open my calendar and the notes"
DOES = re.compile(r"\b(?:send|post|reply|write|answer|message|text|tweet|publish|upload|download|buy|sell|order|pay|bid|delete|remove|sign|submit|book|install|close|quit|shut|restart|type|fill|change|set|turn|move|"
                  r"rename|save|accept|approve|call|garage|doors?|gate|blinds|tell(?! me\b)|on|off|(?:open|start) (?:an?|new)|to(?! me\b)|e-?mail(?:ing)? (?!from\b|about\b)\w+|add|put|make|create|start|stop|record|mute|unmute|enable|disable|allow|share|public|"
                  r"everyone|everybody|press|click|tap|check out|copy|paste|print|mark|archive|clear|empty|reset|reboot|run|launch|update|setup|exe|connect|disconnect|log|apply|enter|unlock|lock|subscriptions?|campaign|ads?|"
                  r"trades?|swap|bet|stake|long|short|positions?|transfer|withdraw|deposit|goes)\b")


def harmless(ask):
    """Does this request only show, read or tell something? What is not known for sure is not."""
    parts = [" ".join(words.clean(x)) for x in re.split(r"[,;\n]|[.!?](?=\s|$)|\b(?:and|then|but|also|while|before|after|until|unless)\b", str(ask).casefold())]
    parts = [x for x in parts if x]
    return bool(parts) and bool(LOOKS.match(parts[0])) and all((LOOKS.match(x) or MORE.fullmatch(x)) and not DOES.search(x) and not any(r.search(x) for r in effects.WORDS.values()) for x in parts)


def quiet():
    """How many seconds ago the last key or the mouse was."""
    class Last(c.Structure):
        _fields_ = [("size", w.UINT), ("at", w.DWORD)]
    last = Last(c.sizeof(Last))
    c.windll.user32.GetLastInputInfo(c.byref(last))
    return ((c.windll.kernel32.GetTickCount() - last.at) & 0xFFFFFFFF) / 1000


class Zone(c.Structure):
    _fields_ = [("bias", w.LONG), ("name", w.WCHAR * 32), ("begin", w.WORD * 8), ("plus", w.LONG), ("other", w.WCHAR * 32), ("begins", w.WORD * 8), ("more", w.LONG), ("key", w.WCHAR * 128), ("fixed", w.BOOLEAN)]


def zone():
    """The time zone Windows is set to. Summer time is part of it, so that changes nothing here."""
    z = Zone()
    c.windll.kernel32.GetDynamicTimeZoneInformation(c.byref(z))
    return z.key, z.bias, bool(z.fixed)


def follow_zone():
    """A program goes on in the zone it was started in until it is told."""
    c.CDLL("ucrtbase")._tzset()


def cut(text, n=80):
    text = " ".join(str(text).split())
    return (text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "...").rstrip(".!?")


def listed(some, most=3):
    """For the ear."""
    rest = len(some) - most
    some = some[:most] + ([f"{rest} more that you see on your screen"] if rest > 0 else [])
    return some[0] if len(some) == 1 else ", ".join(some[:-1]) + " and " + some[-1]


def told(news, rows, now):
    """The headline of the card, what stands on it and what is said. news: what is only told; behind a line break what somebody else wrote, such as the name of a file: that is not read out into a question.
    rows: what he is asked about."""
    at = lambda r: "" if r["why"] == "after" else clock(r["at"], True, now)
    asleep = {r["why"] for r in rows}
    asleep = "The PC was asleep" if asleep == {"asleep"} else "I was closed" if asleep == {"closed"} else ""
    card, news = [words.shown(n) for n in news], [n.split("\n")[0] for n in news]
    card = "\n".join([*card, *(f"{words.shown(r['ask'])[:1].upper()}{words.shown(r['ask'])[1:]}, {'for ' + at(r) if at(r) else 'after what I watched for'}" for r in rows)])
    if len(rows) > 1:
        said = f"{asleep + ', so ' if asleep else ''}{len(rows)} things {'were not done' if asleep else 'are late'}: {listed([cut(r['ask']) + ' at ' * bool(at(r)) + at(r) for r in rows])}. Should I do that now?"
        return f"Do these {len(rows)} now", card, " ".join([*news, said])
    r = rows[0]
    said = (f"{'After that' if news else 'After something I watched for'} you wanted this: {cut(r['ask'])}. Should I do it now?" if r["why"] == "after" else f"{asleep} at {at(r)}, when this was due: {cut(r['ask'])}. Should I do it now?" if asleep else
            f"This was for {at(r)}, it is {clock(now, True, now)} now: {cut(r['ask'])}. Should I still do it?")
    return "Still do this", card, " ".join([*news, said])


def left(rows):
    """Not done, and he was not asked or did not answer."""
    after, off, slow = ([cut(r["ask"]) + r["when"] for r in rows if r["why"] in kinds] for kinds in (("after",), ("closed", "asleep"), ("behind",)))
    out = [f"I did not {x}." for x in after]
    out += [f"I was not running then, so I did not do {'this' if len(off) == 1 else 'these'}: {'; '.join(off[:4])}{f'; and {len(off) - 4} more' if len(off) > 4 else ''}."] if off else []
    out += [f"I did not get to {'this' if len(slow) == 1 else 'these'} in time, so I did not do {'it' if len(slow) == 1 else 'them'}: {'; '.join(slow[:4])}{f'; and {len(slow) - 4} more' if len(slow) > 4 else ''}."] if slow else []
    return " ".join(out + ["Say so if you still want it."]) if out else ""


class Late:
    """rows: dict(ask, id: of the schedule or watch, or None, at: when it was due, why: asleep, closed, behind (something else took long) or after (a watch), when: how it is told if he is not asked, harmless, do: runs it, so: False if it makes no sense any more)."""

    def __init__(self, host, settled=lambda: True, over=lambda rows, known=True: None):
        self.host, self.settled, self.over = host, settled, over        # settled: has every watch had its first look, so that all there is to tell is here. over: these are answered, or (known False) he has only been told
        self.lock, self.rows, self.news, self.gone, self.on, self.closed = threading.RLock(), [], [], None, False, False
        self.said = None                        # the question about them, as it was put last

    def add(self, rows=(), news=()):
        ids = {r["id"] for r in rows} - {None}
        with self.lock:                         # Monday's and Tuesday's of the same: the last one is enough
            older = [r for r in self.rows if r["id"] in ids]
            self.rows = sorted([r for r in self.rows if r["id"] not in ids] + list(rows), key=lambda r: r["at"])
            self.news += news
        self.over(older, False)
        with self.lock:
            if not self.rows and not self.news:
                return
            if self.gone:                       # a yes is for what he saw, so the question is put again with all of it
                self.gone.set()
            if not self.on:
                self.on = True
                threading.Thread(target=self.run, daemon=True, name="late").start()

    def drop(self, row=None):
        """He does not want this one, or none of them, any more. False if it is dealt with already."""
        with self.lock:
            hit = [r for r in self.rows if row is None or r is row]
            self.rows = [r for r in self.rows if not any(r is x for x in hit)]
            self.news = [] if row is None else self.news
            if hit and self.gone:
                self.gone.set()
        self.over(hit)
        return bool(hit)

    def close(self):
        """What he was not asked yet is in the file, and comes up again."""
        self.closed = True
        self.gone and self.gone.set()

    def there(self):
        """Can he hear it? Not behind the lock screen, and not while nobody has touched the PC: a question that nobody sees is over before he is back."""
        return getattr(self.host, "live", False) or not native.locked() and quiet() < AWAY

    def run(self):
        while not self.closed:
            end = time.monotonic() + 10         # a file has to stand still for five seconds first, a folder for eight
            while not self.closed and not self.settled() and time.monotonic() < end:
                time.sleep(.05)
            time.sleep(.05)                     # the last watch comes off the list just before it hands in what it found
            asks = getattr(self.host, "wanted", None)
            while asks and not self.closed and not (getattr(self.host, "up", True) and self.there()):
                time.sleep(.5)
            with self.lock:
                rows, news, self.news = list(self.rows), self.news, []
                if self.closed or not rows and not news:
                    self.on = False
                    return
                self.gone = threading.Event()
            try:
                self.put(rows, news, asks)
            except Exception as e:              # what is late after this one still has to be told
                self.host.log("late", trouble=repr(e)[:300])
                self.done(rows)

    def done(self, rows):
        """Take only rows still waiting. A successful skip cannot also go to work."""
        with self.lock:
            taken = [r for r in rows if any(r is x for x in self.rows)]
            self.rows = [r for r in self.rows if not any(r is x for x in taken)]
            return taken

    def put(self, rows, news, asks):
        now, gone = time.time(), self.gone
        for r in list(rows):
            if r.get("so") and r["so"]() is False:
                self.done([r])
                rows.remove(r)
                self.over([r], False)
                news = news + [f"I did not {cut(r['ask'])}, because that is not so any more. Say so if you still want it."]
        if not asks:
            self.done(rows)
            self.over(rows, False)
            return self.say(" ".join(filter(None, [*news, left(rows)])))
        with self.lock:                         # that took a moment, and he may have dropped one
            rows = [r for r in rows if any(r is x for x in self.rows)]
        at_once = [r for r in rows if r["harmless"] and r["why"] != "after" and now - r["at"] <= STALE]          # when it was that a watch would have seen it nobody knows
        rows = [r for r in rows if not any(r is x for x in at_once)]
        if at_once and (at_once := self.done(at_once)):
            self.over(at_once)
            news = news + [f"This was for {clock(at_once[0]['at'], True, now)}, I do it now: {cut(at_once[0]['ask'])}." if len(at_once) == 1 else f"These are late, I do them now: {listed([cut(r['ask']) for r in at_once])}."]
            threading.Thread(target=self.go, args=(at_once,), daemon=True).start()
        if not rows:
            return self.say(" ".join(news)) if news else None
        head, card, said = told(news, rows, now)
        asked, self.said = time.monotonic(), said
        self.host.log("late", asked=said)
        yes = asks(head, card, ask=said, gone=gone)
        if yes is None and gone.is_set():       # more has come, or he took one out: it is put again with what there is now
            with self.lock:
                self.news = (news if time.monotonic() - asked < 6 else []) + self.news         # he has not heard those yet
            return
        rows = self.done(rows)
        self.host.log("late", yes=yes, n=len(rows))
        self.over(rows, yes is not None)
        if yes is None:
            return self.host.push(t="habit", do="missed", text=left(rows)) if rows else None      # and it stays among the missed ones, for "do it after all"
        if yes:
            threading.Thread(target=self.go, args=(rows,), daemon=True).start()

    def say(self, text):
        if text := text.replace("\n", " "):
            if hides := getattr(getattr(self.host, "s", None), "hides", None):
                text = hides(text, "Something was due and was not done in time.")
            self.host.push(t="habit", do="missed", text=text)
            self.host.log("habit", missed=text)
            pc.news(self.host, text)

    def go(self, rows):
        for r in rows:                          # in line one behind the other, in the order in which they were due. So a stop is for all of them
            if not self.closed:
                threading.Thread(target=r["do"], daemon=True).start()
                time.sleep(.02)


# ---- what stands in line ----------------------------------------------------
NTH = {x: n for n, some in enumerate(("first 1st next", "second 2nd", "third 3rd", "fourth 4th", "fifth 5th", "sixth 6th", "seventh 7th", "eighth 8th")) for x in some.split()} | {"last": -1}
WHICH = rf"(?:(?P<all>all(?: of)?(?: them| it| that)?|everything|them all|both(?: of them)?)|(?P<it>(?:that|this)(?: one| thing)?|it)|(?:the )?(?P<n>{'|'.join(NTH)})(?: one| thing| request)?(?: in line)?|(?:the |that |my )?(?P<name>[\w' ]+?)(?P<one> one| thing)?)"
POLITE = re.compile(r"^(?:(?:hey|ok|okay|terp|terppilot|please|no|oh|actually|and|can you|could you|so) )+|(?: (?:please|thanks|thank you|terp|for now|for today))+$")
WAITS = re.compile(r"(?:what(?:'s| is| are|s|'re)?|which (?:things?|ones?|requests?) (?:is|are)|(?:is|are) there anything|is anything|anything) (?:still |else |else still )?(?:waiting|in line|in the (?:line|queue)|on hold behind (?:that|this|it))(?: (?:in line|in the (?:line|queue)|now|right now|behind (?:that|this|it)))?|"
                   r"what (?:do you still have|have you still got|else do you have) to do|(?:show|read|tell) me (?:the queue|the line|what(?:'s| is) (?:waiting|in line|in the queue))|how (?:many|much)(?: things| requests)? (?:are|is) (?:waiting|in line)")
SKIP = re.compile(rf"(?P<do>skip|leave out|don't do|do not do|drop|cancel|forget(?: about)?|never mind) {WHICH}")
FIRST = re.compile(rf"(?:(?:do|run|take|put|start|make) {WHICH} (?:first|next|to the front|at the front|before the others?)|start with {WHICH.replace('P<', 'P<s_')})")
NUDGE = re.compile(r"(?:(?:hello|hi) ?)+(?:are you (?:still )?(?:there|with me|listening)|(?:is )?any(?:body|one) there)?|are you (?:still )?(?:there|on it|busy|working(?: on (?:it|that|this))?|doing (?:it|that|this))|"
                   r"(?:(?:hello|hi) )*(?:i (?:just |already )?|didn't i |did i not )(?:ask|asked|tell|told) you (?:something|to do (?:something|that|it))|(?:so )?how(?:'s| is) (?:it|that|this) (?:going|coming along|looking)|how far (?:are you|is it|along are you)|"
                   r"(?:what(?:'s| is)|why(?:'s| is) (?:it|this|that)) taking (?:you )?so long|are you (?:almost |nearly )?(?:done|finished|ready)(?: yet| with (?:it|that|this))?|is (?:it|that|this) (?:done|finished|ready)(?: yet)?|"
                   r"what are you (?:still )?(?:doing|up to|working on)(?: right now| now)?|(?:is there )?any (?:news|progress|luck)(?: yet)?|(?:why is )?nothing(?: is|'s)? happening")
SAYS = re.compile(r"(?:(?:hello|hi) )*i (?:just |already )?(?:asked you to|told you to|said) (.+)")
SURE = ("skip", "leave out", "don't do", "do not do")        # the others can as well be about something in the window, unless he was just told what waits


class Line:
    """His requests that wait for their turn. s: the session. What other programs want has a line of its own, and his requests come before it."""

    def __init__(self, s):
        self.s, self.apart, self.shown, self.near, self.told, self.offered = s, [], [], [], (-99.0, []), []       # apart: what waits until he has dictated; shown: what the bar has; near: how it was at the last look; told: when he was told, and what; offered: which ones he was asked about by name

    def rows(self, late=True):
        """What waits, as (his words, the thing itself), the next one first. What he is being asked about because it is late comes before the rest."""
        s = self.s
        with s.jobs.mutex:
            jobs = [(getattr(j[3], "text", j[1]), j) for j in [*self.apart, *s.jobs.queue] if j[0] == s.epoch and j[1]        # not what is only being read ahead, or what he is still saying
                    and (j[3] in (None, "whole") or getattr(j[3], "sure", None) or hasattr(j[3], "leave") and not j[3].over)]
        rows = door.ask(s.host, "habits", "late.rows", other=(), right=lambda x: isinstance(x, list)) if late else ()
        return [(r["ask"], r) for r in list(rows)] + jobs

    def show(self):
        """For the bar, a few times a second. What gets its turn within a moment never waited."""
        if not (self.s.jobs.queue or self.apart or self.shown):
            return
        now = [(str(id(x)), cut(text, 120)) for text, x in self.rows(False)]
        before, self.near = self.near, now
        if now != self.shown and (now == before or not now or len(now) < len(self.shown)):
            self.shown = now
            self.s.push(**self.card())

    def card(self):
        return dict(t="line", rows=[dict(id=i, text=text) for i, text in self.shown])

    def clicked(self, d):
        """Skip on the bar: the very one that stood there, or nothing."""
        for text, x in self.rows(False):
            if (str(id(x)), cut(text, 120)) == (d.get("id"), d.get("text")):
                self.take(x)

    def take(self, x):
        """Out of the line. False if its turn has come."""
        s = self.s
        if isinstance(x, dict):
            return door.ask(s.host, "habits", "late.drop", x)
        with s.jobs.mutex:
            here = next((n for n, j in enumerate(s.jobs.queue) if j is x), None)
            if here is not None:
                del s.jobs.queue[here]
            elif not any(j is x for j in self.apart) or x[3].leave():        # that one waits until he has dictated, and then sees that it is over
                return False
        if hasattr(x[3], "leave") and here is not None:
            x[3].put(dict(status="stopped", say="Skipped."))
        return True

    def first(self, x):
        with self.s.jobs.mutex:
            q = self.s.jobs.queue
            here = next((n for n, j in enumerate(q) if j is x), None)
            if here is not None:
                del q[here]
                q.appendleft(x)
            return here is not None

    @staticmethod
    def about(text):
        """Read as words about the line: is it the question what waits, and which one is to go or to come first."""
        said = " ".join(words.clean(tongue.en(text)))
        said = POLITE.sub("", POLITE.sub("", said + " ").strip()).strip()
        return len(said) < 120 and (WAITS.fullmatch(said) or SKIP.fullmatch(said) or FIRST.fullmatch(said)) or None

    def asked(self, text, open_=False, many=False):
        """What to say to these words, and whether that took something out of the open question. None if they are not about the line.
        open_: a question waits for his yes, so "skip it" is his no to that. many: it has a numbered list of its own."""
        if not (m := self.about(text)):
            return self.how(text, open_)
        rows, now = self.rows(), time.monotonic()
        asks = [r for r in rows if isinstance(r[1], dict)]          # "the last one" is one of those he is being asked about, if there are any
        if m.re is WAITS:
            self.told, self.offered = (now, rows) if rows else (-99.0, []), []          # of nothing there is no first and no last: what comes in line after this is meant
            if len(rows) < 2:
                return f"One thing is waiting: {cut(rows[0][0])}." if rows else "Nothing is waiting.", False
            some = [f"{n}, {cut(t, 60)}" for n, (t, _) in enumerate(rows[:5], 1)]
            return f"{len(rows)} things are waiting. " + ". ".join(some) + "." + f" And {len(rows) - 5} more." * (len(rows) > 5), False
        if not rows:
            return None
        g = m.groupdict()
        skip, fresh = "do" in g, now - self.told[0] < 45
        if skip and g["do"] not in SURE and (not fresh or g["it"] or g["all"]):
            return None
        g = {k: g[k] or g.get("s_" + k) for k in ("all", "it", "n", "name", "one")}
        some = self.told[1] if fresh else asks if g["n"] and asks else rows          # "that one", "both" and "the second one" are about what he heard
        if g["all"]:
            if not skip or open_ and not fresh:
                return None
            if not g["all"].startswith("both"):
                return self.act(self.offered if fresh and self.offered and g["all"] != "everything" else rows, skip)
            if len(some) == 2:
                return self.act(some, skip)
            hit = []
        elif g["it"]:
            if (open_ or g["it"] == "it" or skip and m["do"].startswith("do")) and not fresh:      # "skip it" may as well be about the song, and "don't do that" about what is being done
                return None
            hit = some if len(some) == 1 else []
        elif g["n"]:
            if many and not fresh:
                return None
            if not -len(some) <= NTH[g["n"]] < len(some):
                return f"Only {len(some)} {'is' if len(some) == 1 else 'are'} waiting.", False
            hit = [some[NTH[g["n"]]]]
        else:
            want = set(words.clean(g["name"])) - words.SMALL - words.FILLER
            hit = [r for r in rows if want and want <= set(words.clean(r[0]))]
            if not hit or skip and not (g["one"] or len(want) > 1 or fresh):
                return None
        if len(hit) != 1:
            # Repeating "that one" must not widen a choice between named jobs.
            self.offered = (hit or (fresh and self.offered) or rows)[:5]
            self.told = now, self.offered
            return "Which one? " + ". ".join(f"{n}, {cut(t, 60)}" for n, (t, _) in enumerate(self.told[1][:5], 1)) + ".", False
        return self.act(hit, skip)

    def how(self, text, open_):
        """"Hello? Are you still on it?" while something is being done: he hears how far it is. As a request of its own it would wait behind that very work."""
        said, goal = " ".join(words.clean(POLITE.sub("", tongue.en(text)))), self.s.active or ""
        doing = " ".join(words.clean(tongue.en(goal)))
        again = SAYS.fullmatch(said)
        if not goal or getattr(self.s, "pondering", False) or NUDGE.fullmatch(doing) or not (NUDGE.fullmatch(said) or again and len(more := set(words.clean(again[1])) - words.FILLER - words.SMALL - {"do"}) > 1 and more <= set(doing.split())):
            return None
        if open_:
            return "I need your answer first.", False
        did = getattr(self.s, "did", "")
        return f"I'm still on it: {cut(goal, 60)}. " + (f"Last step: {cut(did, 60)}." if did else "Still working out how."), False

    def act(self, rows, skip):
        self.told, self.offered = (-99.0, []), []                 # the numbers have changed
        if not skip:
            text, x = rows[0]
            return f"Okay, this comes next: {cut(text)}." if not isinstance(x, dict) and self.first(x) else f"That one waits for your yes: {cut(text)}." if isinstance(x, dict) else f"That one is not waiting any more: {cut(text)}.", False
        gone = [(text, x) for text, x in rows if self.take(x)]
        asked = any(isinstance(x, dict) for _, x in gone)
        if not gone:
            return f"That one is not waiting any more: {cut(rows[0][0])}.", False
        return (f"Okay, I skip this one: {cut(gone[0][0])}." if len(gone) == 1 else f"Okay, I skip all {len(gone)}."), asked
