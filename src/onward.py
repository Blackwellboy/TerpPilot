"""Going on after a change without marking again: "even shorter", "no, warmer", "try again", "the first version".

These are about the text that was put there a moment ago. It is only touched when it still stands right there, letter for letter: in the same box, with the cursor
behind it, or in an edit box of Windows at the very place it was written to. Else they are told, and nothing is changed.

  remember()  after a change: what stood there, what stands there now, and how it came about
  further()   while the key goes down: could they go on with it here?
  asked()     is this said about it? Rules, and narrow ones, because everything else is typed
  step()      what has to be done now: which text, which order, or a version from before
"""
from lazy import re
import threading
import time

import asks
import native
import plainly
import tongue

AGE = 120                       # seconds. After that "shorter" is a word again
LOST = "I cannot find my text there any more"
NOTHING, NONE_SUCH, SAME = "Say what to change", "There is no such version", "That is the one that stands there"
UNDONE = LOST, NOTHING, NONE_SUCH, SAME          # nothing came of it, so perhaps it was no order at all
LEAD = r"(?:(?:no|nah|nope|hmm|okay|ok|yes|yeah|good|great|nice|now|and|but|please|actually|also|then|can you|could you|just|hey) )*"
AGAIN = re.compile(r"(?:(?:try|do|say|write|rewrite|phrase) (?:it |that |this )?(?:again|once more|one more time|differently|another way)|try (?:something else|another one|another version|once more|one more)|(?:give me |show me |make |i want |try )?(?:another|a different|a new|one more) (?:version|try|wording|take|variant)|(?:give me |show me )(?:another|a different) one|another one|something else|not like that|redo (?:it|that)|again|once more|one more time)(?: please)?")
WANT = r"(?:(?:go |take me |switch |change )?back to |(?:use|take|keep|give me|put back|bring back|i want|i prefer|i liked?(?= (?:the )?\w+ version)|restore|show me) )?"
FORMER = re.compile(rf"{WANT}(?:(?:the |my )?(?P<which>first|second|third|fourth|original|previous|earlier|old|last) (?:version|one|try|text|wording)(?: (?:back|again|please))*|(?P<own>the original|my (?:own )?(?:version|text|words|original)|what i (?:had|wrote))(?: (?:back|again|please))*|(?P<before>the (?:one|version) before(?: (?:that|this))?))")
MOOD = re.compile(r"(?:(?:even|much|way|far|a lot|so much|a little|a bit|little|somewhat|not|no|really|very|slightly) )*(?:better|easier|stronger|nicer|cleaner|smoother|funnier|catchier|colder)(?: (?:and|but) .+)?")          # said about it, and not to it: "much better"
TOO = re.compile(r"(?:(?:that|this|it)(?:'s| is| sounds)? )?(?:still |now )?(?:a bit |a little |way |much |far )?too (?P<x>long|short|formal|casual|stiff|wordy|cold|harsh|friendly|complicated|direct|pushy|vague|informal|polite|technical|dramatic|aggressive|cheesy|salesy|rude|soft|apologetic|detailed|simple|serious)(?: now| still)?")
OTHERWISE = dict(long="shorter", short="a bit longer", simple="more detailed")
OURS = re.compile(r"\b(?:typos?|spelling|grammar|punctuation|sentences?|paragraphs?|bullets?|bullet points|emojis?|greeting|sign ?off|closing|ending|wording|tone|title|headline|word for|line breaks|blank lines|quotes|thank you|commas?|exclamation marks?|words|synonyms?)\b")


class Went:
    """One text and its changes. now: what stands there, the newest last. made: every version there was, their own first. Each is (text, order, the text that order was about)."""

    def __init__(self, mark, old):
        self.now, self.dropped = [(old, "", "")], None
        self.made = [self.now[0]]
        self.put(mark, None)

    def put(self, mark, new):
        if new:
            self.now.append(new)
            if new not in self.made:
                self.made.append(new)
        self.at, box = time.time(), getattr(mark, "box", None)
        self.stands = getattr(mark, "wrote", None) or self.text
        self.window, self.hwnd, self.el, self.start = box and box.window.at["window_id"], box and box.hwnd, box and box.el, getattr(mark, "start", None)

    @property
    def text(self):
        return self.now[-1][0]


def went(s):
    past = getattr(s, "changed", None)
    if past and time.time() - past.at > AGE:
        past = s.changed = None                 # and nobody keeps their text for nothing
    return past


def over(s):
    """They have dictated something else, so there is nothing to go on with."""
    s.changed = None


def remember(s, mark, old, new, said, source):
    past = went(s)
    if getattr(getattr(s, "dictation", None), "unkept", False):          # he said "forget" while the model was still at it
        return over(s)
    if not new:                                 # only emojis were marked, and they are gone: there is nothing to go on with
        return over(s)
    if not past or past.text.strip() != old.strip():
        past = Went(mark, old)
    past.dropped = None
    past.put(mark, next((x for x in past.made if x[0] == new), None) or (new, said, source))
    s.changed = past
    fades(s)


def fades(s):
    """It goes when its time is over, also when they never say another word."""
    timer = threading.Timer(AGE + .5, went, (s,))
    timer.daemon = True
    timer.start()


def undone(s, new, old):
    """"Undo that" put the old text back, and that one stands there now."""
    past = went(s)
    if past and len(past.now) > 1 and past.text.strip() == new.strip():
        past.dropped = past.now.pop()
        past.stands, past.at = old, time.time()
        fades(s)
    else:
        over(s)


# ---- what they say --------------------------------------------------------------
SURE = re.compile(r"\b(?:version|text|original|wording|back to|differently|another way|my (?:own )?words)\b|^(?:try|redo|rewrite|phrase)\b")          # with nothing marked, "Another one." and "Keep the old one." can as well be the next sentence


def asked(said, text, marked=True):
    """"again", "former", "more" or nothing. text: what stands there. marked: is it marked? Else he may only be writing on."""
    import rewrite
    if tongue.code != "en":
        return None
    bare = rewrite.plain(said)
    said = re.sub(rf"^{LEAD}", "", bare + " ").strip()
    said = re.sub(r"(?: (?:please|now|thanks|thank you|for me|then))+$", "", said)
    if AGAIN.fullmatch(said) or FORMER.fullmatch(said):
        return None if not marked and not SURE.search(said) else "again" if AGAIN.fullmatch(said) else "former"
    if not said or len(said.split()) > 12 or MOOD.fullmatch(said) or any(rule.fullmatch(said) for rule in asks.NEVER):
        return None
    if TOO.fullmatch(said) or plainly.COUNT.fullmatch(said):
        return "more"
    IT, SHAPE = r"(?:it|this|that|them|these|the whole thing|the text)", rewrite.SHAPE
    said = re.sub(r"^(?:even|still) ", "", said)
    if rewrite.BARE.fullmatch(said) and (re.match(r"(?:in|into|as|to) ", said) or re.search(rewrite.THAN, said) or plainly.asked(said)):
        return "more"
    if re.fullmatch(rf"(?:make|keep|get|write|put|say|turn|change|translate|convert) {IT} (?:(?:even|still|sound|read|in|into|to|as|back to) )*{SHAPE}(?: .+)?|{rewrite.TEXT} {IT}|(?:a (?:bit|little|lot) |much |even |slightly |still )?(?:more|less|not so|not as|not that|not quite so) {asks.FEEL}(?: (?:and|but) .+)?|{SHAPE} but .+", said):
        return "more" if rewrite.ordered(said, f" {rewrite.plain(text)} ") else None
    return "more" if OURS.search(said) and rewrite.ordered(said, f" {rewrite.plain(text)} ") and not said.startswith(("in ", "no ", "a ", "the ")) else None


def step(s, mark, said):
    """What to do, as (the text it is about, the order, a finished text or None, the try they did not like), or a line for the bar, or nothing: an order like any other."""
    past = went(s)
    if not past or past.text.strip() != mark.text.strip() or not (kind := asked(said, past.text)):
        return None
    now = past.now[-1]
    if kind == "again" and past.dropped and past.dropped[1] and past.dropped[2].strip() == now[0].strip():          # "undo that", and then "try again": the change they took back, in other words
        now = past.dropped
    if kind == "again":
        return (now[2], now[1], None, now[0]) if now[1] and now[2] else NOTHING
    import rewrite
    bare = rewrite.plain(said)
    if kind == "former":
        m, made = FORMER.fullmatch(re.sub(r"(?: (?:please|now|thanks|thank you|for me|then))+$", "", re.sub(rf"^{LEAD}", "", bare + " ").strip())), past.made
        which = m["which"] or ("previous" if m["before"] else "original")
        if which in ("previous", "earlier", "last"):
            to = past.now[-2] if len(past.now) > 1 else None
        elif which in ("original", "old"):
            to = made[0]
        else:                                   # their own is the first one only while there is but one other
            n = ("first", "second", "third", "fourth").index(which) + (len(made) > 2)
            to = made[n] if n < len(made) else None
        return NONE_SUCH if not to else SAME if to[0] == now[0] else (now[0], said, to[0], "")
    core = re.sub(rf"^{LEAD}", "", bare + " ").strip()
    if m := TOO.fullmatch(core):
        core = OTHERWISE.get(m["x"], f"less {m['x']}")
        return now[0], core, None, ""
    if re.match(r"(?:(?:hmm|okay|ok) )*(?:no|nah|nope)\b", bare) and now[1] and now[2]:          # "no, warmer": the last change was wrong, unless they want more of the same
        known = lambda text: set(re.findall(r"\w{4,}", rewrite.plain(text))) - {"make", "more", "less", "this", "that", "even", "sound", "much", "with", "text", "please"}
        if not known(core) & known(now[1]):
            return now[2], core, None, ""
    return now[0], core or said, None, ""


# ---- where it stands -------------------------------------------------------------
def further(s, mark):
    """Nothing is marked. Are they still in the box where the last changed text was put? Then "even shorter" is said about that."""
    past, box = went(s), getattr(mark, "box", None)
    if not past or not box or not box.el or not past.window or box.window.at["window_id"] != past.window:
        return None
    if box.hwnd or past.hwnd:
        if box.hwnd != past.hwnd:
            return None
    elif not alike(box.el, past.el) and not (len(past.stands) >= 20 and mark.behind(past.stands)):          # a few letters, like "ok", end other boxes as well
        return None
    return Onward(s, past, mark)


def alike(a, b):
    import page
    try:
        return bool(page.client().CompareElements(a, b))
    except Exception:                           # the page has built its box anew: then only the text can show that it is the same
        return False


class Onward:
    """The text that was put there, as if they had marked it. It is really marked only in the moment when the new one goes over it."""

    def __init__(self, s, past, mark):
        self.s, self.past, self.mark, self.text = s, past, mark, past.text

    box = property(lambda self: self.mark.box)
    window = property(lambda self: self.mark.window)
    start = property(lambda self: getattr(self.mark, "start", None))
    wrote = property(lambda self: getattr(self.mark, "wrote", None))

    def order(self, said):
        return bool(asked(said, self.text, False))

    def there(self):
        """Does it stand there? Nothing is touched. For an edit box that is only known once it is marked."""
        return bool(self.behind()) or self.box.at_once and self.past.start is not None

    def behind(self):
        """The text, if it stands right before the cursor as words of its own: "ok" is not the end of "book"."""
        spot, first = self.mark.behind(self.past.stands), self.past.stands[:1]
        if spot and first.isalnum() and first < "\u2e80":
            more = spot.Clone()
            more.MoveEndpointByUnit(0, 0, -1)
            text = more.GetText(-1)
            if len(text) > len(spot.GetText(-1)) and text[:1].isalnum():
                return None
        return spot

    def write(self, new, d=None):
        why = self.grab()
        if why:
            return why
        why = self.mark.write(new, d)
        if why is None or why and why != "?":           # None: they pressed stop before anything was written
            self.release()
        return why

    def grab(self):
        """Mark it, and look that it is exactly this. Says why not, or nothing."""
        from rewrite import PRIVATE, stands
        mark, box, want = self.mark, self.box, self.past.stands
        self.release = lambda: None
        if box.password():
            return PRIVATE
        if not box.here(self.s):
            return "The cursor is not there any more"
        if mark.spot():
            return "Something else is marked now"
        spot = self.behind()
        if box.at_once:
            was, size = box.cursor(), box.size(want)
            if was is None or was[0] != was[1]:
                return LOST
            start = was[1] - size if spot else self.past.start
            if spot and self.past.start is not None and start != self.past.start:
                return LOST                     # a duplicate of the last edit under a different caret
            if start is None or start < 0:
                return LOST
            if not box.here(self.s) or box.password() or box.cursor() != was:
                return LOST
            self.release = lambda: box.here(self.s) and not box.password() and box.cursor() == (start, start + size) and native.send(box.hwnd, 0xB1, *was)
            native.send(box.hwnd, 0xB1, start, start + size)
        else:
            if not spot:
                return LOST
            caret = spot.Clone()
            caret.MoveEndpointByRange(0, spot, 1)
            if not box.still_marked(caret, "") or box.password():
                return LOST
            self.release = lambda: box.here(self.s) and not box.password() and box.marked(spot, want) and caret.Select()
            spot.Select()
            time.sleep(.2 if box.page else .05)
        try:
            now = mark.spot()
            if not now or stands(now) != want or not box.still_marked(spot or now, want):
                self.release()
                return LOST
            mark.region, mark.held, mark.text = now, want, want.strip()
            mark.why = "That cannot be written over" if mark.fixed() else "There is a link or a picture in it" if mark.linked(now) else ""
        except Exception:
            self.release()
            return LOST
        if mark.why:
            self.release()
        return mark.why
