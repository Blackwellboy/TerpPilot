"""A longer request begins while he is still saying it: "open Notepad, open Spotify, and then write my shopping list".

    b = Begun()
    b.hears(text)           more of his words are written down, text is all of the request so far. Gives the part that can be done now, or nothing
    b.begins()              that part is on its way. part.ends(...) says what came of it
    b.against(goal)         he is done: what of it is done already, what is left to do, and what he did not ask for after all

Only what KINDS names can begin early: it leaves everything as it is, so being too early costs him a look. fits() goes by the words, and pilot.py looks at KINDS
once more when it knows what they come to, right before it is done. A part has to be over for certain: the next one has begun with a verb of its own and one word more, and
the part read the same the time before. A pause says nothing. It goes in order and only while nothing is in doubt: from the first part that is anything else, and from
the first "no", "wait", "if" or "tomorrow" on, all that is left waits until he is done, as it always did.
"""
import re
import time

import reflex
import split
import tongue
import words

KINDS = {"app", "go", "tab", "far tab", "scroll"}       # the kinds of reflex.find(): opening or bringing up an app or a site by its name, going to a tab, scrolling. Nothing else, ever
OPENS = re.compile(r"(?:open(?: up)?|launch|start(?: up)?|fire up|boot up|pull up|bring up|show(?: me)?|navigate to|(?:go|switch|get|take me|bring me|get me)(?: back)?(?: over)? to) (?:(?:the|my) )?(.+)")
# Names that do more than come up, or that are about something that never begins early. "Open that" waits as well: what it is may still come
NEVER = re.compile(r"\b(?:settings?|control panel|registry|\w*install\w*|setup|updat\w*|repair|reset|recovery|remov\w*|delet\w*|eras\w*|clean\w*|format\w*|shut ?down|restart|reboot|(?:log|sign) ?(?:off|out|in|up)|timers?|alarms?|reminders?|calls?|agents?|codex|"
                   r"wallet|banks?|first|second|third|last|results?|links?|files?|folders?|documents?|banking|pay\w*|checkout|cart|orders?|it|this|that|these|those|one|here|there)\b")
JOINT = re.compile(rf"[\s,.;]*+{reflex.THEN_ON}|(?P<marks>[\s,.;]++)", re.I)
SOFTLY = re.compile(reflex.SOFTLY, re.I)
QUOTE = re.compile(r"[\"\u201c\u201d\u201e\u00ab\u00bb\u2039\u203a?\u00bf]")          # somebody else's words, or a question
UNSURE = re.compile(r"\b(?:maybe|perhaps|might|kidding|should i|which)\b", re.I)
LONG, WAITS = 400, 12           # letters: nobody opens apps for that long, it is a story. Seconds after his last word until nobody asks for the rest of it any more


def cut(text, over=False):
    """Where one part ends and the next begins: each finished part and where the words behind it start, and where the last one starts, which may still grow.
    over: he is done, so the verb of the next part needs nothing behind it."""
    out, at, more = [], 0, r"" if over else r"[^\W_][\w']*\W+\w"
    if tongue.code == "en":
        one = [m.span() for rule in (reflex.TITLES, reflex.PAIR) for m in rule.finditer(text)]
        at = split.LEAD.match(text).end()
        for m in JOINT.finditer(text, at):
            a, b = m.span()
            if marks := m["marks"]:
                # Without "and" or "then", only the last punctuation followed
                # by space can introduce a verb. Scan the whole run just once.
                if not marks[-1].isspace() or marks.isspace():
                    continue
                a += len(marks.rstrip().rstrip(",.;"))
            b = SOFTLY.match(text, b).end()
            verb = split.VERBS.match(text, b) and not split.NOUNS.match(text, b) and re.compile(more).match(text, b)
            then = "then" in m[0].casefold() and re.compile(r"[\w']+\W+\w").match(text, b)
            if a > at and (verb or then) and not any(x < a < y for x, y in one):
                out.append((text[at:a], b))
                at = b
        return out, at
    w, (said, where) = tongue.known(tongue.code), tongue.flat(text)
    for m in re.finditer(r"(?<= )\S", said):
        b = m.start()
        front = w.join.sub(" ", said[:b]).rstrip() if (joined := re.search(rf"(?: |^)(?:{w.join.pattern}) $", said[:b])) else said[:b - 1]
        a = where[joined.start() - 1] + 1 if joined and joined.start() else where[b - 2] + 1
        if not (joined and front or re.match(r"\s*[,.;]", text[where[b - 2] + 1:])) or a <= at:
            continue
        kind = w.opens.match(said, b)
        verb = kind.end() if kind else b
        if (w.orders.match(said, verb) or w.asking.match(said, verb)) and re.compile(more).match(said, verb):
            out.append((text[at:a], where[b]))
            at = where[b]
    return out, at


def thing(part):
    """What a part opens or goes to, or how it scrolls, in plain words. Nothing for a part that is anything else."""
    said = reflex.plain(tongue.en(part.strip(" ,.;!")))
    kind = next((kind for rule, kind, _ in reflex.FIXED if rule.fullmatch(said)), None)
    if kind:
        return said if kind in ("scroll", "next tab") else ""
    m = OPENS.fullmatch(said)
    return m[1] if m else ""


def fits(part):
    """May this begin early, as far as the words can tell?"""
    name = "" if re.search(r"[,.;!]\s", part.strip(" ,.;!")) else thing(part)      # with a mark inside there is more in it than a name
    return bool(name) and len(name.split()) < 5 and not NEVER.search(name) and not reflex.JOINED.search(name) and name not in reflex.THINGS


def stops(text):
    """Is one of the things he said a stop, and is it the last one?"""
    return _stop_checks(text)[:2]


def _stop_checks(text):
    """Also tell doubt whether any words remained between the connectors."""
    joint = r"and|then" if tongue.code == "en" else tongue.known(tongue.code).join.pattern
    checked, last = {}, False         # only this transcript: the next may be in a different language
    for part in re.split(rf"[,.;!]+\s+|\b(?:{joint})\b", text.rstrip(" .,;!"), flags=re.I):
        if not part.strip():
            continue
        if part not in checked:
            checked[part] = words.is_stop(part)
        last = checked[part]         # a repeated part can still be the last one
    return any(checked.values()), last, bool(checked)


def doubt(text):
    """Is there anything in his words so far that can change what stands in front of it: a correction, a condition, a time, a quote, a question? In doubt there is."""
    if QUOTE.search(text):
        return True
    stop, _, spoken = _stop_checks(text)
    if stop:
        return True
    if tongue.code == "en":
        if any(rule.search(text) for rule in (split.NO, split.WONDERS, UNSURE, reflex.TAKEN, reflex.ALL_LATER)):
            return True
        return spoken and words.called_off(text) is not None
    w, said = tongue.known(tongue.code), tongue.plain(text)
    return bool(w.no.search(said) or w.doubts.search(said) or w.back_out.match(said))


def behind(part, text):
    """His words without this part, if they begin with it. "Open note pad" is "open Notepad"."""
    said, want, at = words.clean(text), "".join(words.clean(part)), ""
    for n, word in enumerate(said, 1):
        at += word
        if at == want:
            rest = words.tail(text, len(said) - n) if n < len(said) else ""
            front = text[:len(text) - len(rest)].rstrip()
            if tongue.code == "en":
                joint = re.match(reflex.THEN_ON, rest, re.I)
                if not rest or joint or front[-1:] in ",.;" or split.VERBS.match(rest) and not split.NOUNS.match(rest):
                    return rest[joint.end():] if joint else rest
            else:
                w, (flat, where) = tongue.known(tongue.code), tongue.flat(rest)
                joint = w.also.match(flat + " ")
                if not rest or joint or front[-1:] in ",.;" or w.orders.match(flat):
                    return rest[where[joint.end()]:] if joint and joint.end() < len(where) else "" if joint else rest
            break
        if len(at) > len(want):
            break
    pieces, last = cut(text, True)              # "bring up Notepad" and "open Notepad" come to the same
    first, rest = pieces[0] if pieces else (text[last:], len(text))
    return text[rest:] if (name := thing(first)) and "".join(name.split()) == "".join(thing(part).split()) else None


class Part:
    """One part of what he is saying, done before he was done."""

    def __init__(self, of, text):
        self.of, self.text, self.at, self.done, self.job, self.steps, self.ran = of, text, time.perf_counter(), False, 0, [], []      # ran: its steps even if it did not work

    def ends(self, r, pilot):
        """What came of it. What did not work is not counted, so it is done with all the rest, as it always was."""
        self.done, self.ran, self.job = bool(r and r["status"] == "done" and r.get("quick")), list(r["steps"]) if r else [], getattr(getattr(pilot, "past", None), "job", 0)
        if self.done:
            self.steps, self.of.job = self.ran, self.job
            self.of.served += pilot.served
        self.of.held = self.of.held or not self.done

    @property
    def name(self):
        """What it was about, written as he said it if his words have it: "Notepad", and not "notepad"."""
        name = str(self.ran[-1].get("name") or "") if self.ran else ""
        name = name or thing(self.text)
        return m[0] if (m := re.search(re.escape(name), self.text, re.I)) else name

    def told(self):
        """What was done, for the planner and for him: "Notepad was opened"."""
        do = self.ran[-1]["do"] if self.ran else ""
        return f"{self.name} was already opened" if do in ("open", "go") else f"the tab {self.name} was already brought up" if do in ("click", "tab") else "the page was already scrolled"


class Begun:
    """What he is saying right now, and what of it is done."""

    def __init__(self, key=None):
        self.key, self.text, self.last = key, "", time.perf_counter()       # key: which of his words these are. last: when the newest one came
        self.parts, self.before, self.next = [], [], None                   # before: how the finished parts read the last time
        self.held = self.busy = self.over = False           # nothing more begins; one is being done, or about to be; it is all dealt with
        self.job, self.served = None, 0                     # its number in undo.py; see TerpPilot.served
        self.earlier, self.front = 0, ""                    # the last number in undo.py and the title of the window in front, before any of it

    def hears(self, text):
        if text == self.text:
            return self.next                    # the same transcript once more proves nothing
        self.text, self.last, self.next = text, time.perf_counter(), None
        if self.held:
            return None
        text = text if tongue.code == "en" else tongue.tidy(text)
        if len(text) > LONG:
            self.held = True
            return None
        pieces, at = cut(text)
        now, before = [words.clean(p) for p in (*(p for p, _ in pieces), text[at:])], self.before
        self.before, n = now[:-1], len(self.parts)
        if any(words.clean(p.text) != x for p, x in zip(self.parts, now)) or len(now) < n:
            self.held = True                    # what has begun reads differently now: from here on it waits for all of it
        elif not pieces:
            return None
        elif doubt(text):
            self.held = doubt(" ".join(text.split()[:-1]))          # its last word may still grow: "no" becomes "Notion"
        elif n < len(pieces):
            if not fits(pieces[n][0]):
                self.held = True
            elif before[n:n + 1] == now[n:n + 1]:
                self.next = pieces[n][0].strip(" ,.;")
        return self.next

    def begins(self):
        part, self.next, self.busy = Part(self, self.next), None, True
        self.parts.append(part)
        return part

    def about(self, goal):
        """Is this request made of the words that it began with? He may have dropped it and asked for something else."""
        said, had = set(words.clean(goal)), set(words.clean(self.text))
        return 2 * len(said & had) >= min(len(said), len(had)) > 0

    @property
    def done(self):
        return [p for p in self.parts if p.done]

    @property
    def steps(self):
        return [s for p in self.done for s in p.steps]

    def against(self, goal):
        """same: the parts his words really begin with. rest: his words without them. near: he said it, only not in front or not in those words. odd: he did not ask for it."""
        same, rest = [], goal if tongue.code == "en" else tongue.tidy(goal)
        rest = rest[split.LEAD.match(rest).end():] if tongue.code == "en" else rest
        for p in self.done:
            left = behind(p.text, rest)
            if left is None:
                break
            same.append(p)
            rest = left
        others, said, all_ = self.done[len(same):], " ".join(words.clean(goal)), " ".join(words.clean(self.text))
        later = all_.endswith(" " + said)       # only the end of what he said was passed on
        joint = r"and|then|or" if tongue.code == "en" else tongue.known(tongue.code).join.pattern
        name = lambda p: r"\W+".join(map(re.escape, thing(p.text).split()))
        meant = lambda p: later or (m := re.search(rf"\b{name(p)}(?=\W*$|\s*[,.;!]|\W+(?:{joint})\b)", goal, re.I)) and not doubt(goal[:m.start()])     # "don't open Notepad" is not asking for it
        near = [p for p in others if meant(p)]
        return same, rest if same else goal, near, [p for p in others if p not in near]

    def news(self, near, odd):
        """What the planner has to know of it, beside what is simply done."""
        said = "".join(f"\nWhile he was still talking, {p.told()}, so that part of it is done." for p in near)
        if odd:
            said += (f"\nWhile he was still talking, {' and '.join(p.told() for p in odd)}, because his first words sounded like it. He did not ask for it. Leave it as it is, close nothing because of it, and do what he did ask for."
                     + (f" The window in front before that was {self.front!r}." if self.front else ""))
        return said
