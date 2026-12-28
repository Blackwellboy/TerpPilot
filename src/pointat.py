"""What he points at while he speaks: "copy this", "delete these three", "put this there" mean what his mouse was on while the word was said, not where it is when the answer comes.

Where the mouse goes is only looked at during a call, kept for half a minute in memory, and never written down or sent. What is under it is only asked while he talks.
Simple sentences about it need no model. When two things fit equally well, he is asked which; when nothing is certain, the brain gets the sentence, and hears what the mouse was on.
"""
import bisect
import collections
import ctypes as c
import difflib
import math
import os
import re
import threading
import time
from types import SimpleNamespace as Bag

import carry
import door
import gaming
import native
import page
import reflex
import scene
import tongue
import undermouse
import undo
from ears import POINTS
from native import u, w
from pc import Trouble

KEEP = 30.0                             # seconds of the mouse's way
STILL, THAT = 10.0, 4.0                 # a mouse that has not moved for so long only lies there. "That" is as often what was just spoken of, so there the hand has to be livelier
SLOW = 400.0                            # pixels a second: faster than that it is on its way somewhere
NEAR = 26                               # so far beside a thing, at 100 %, still means it
PAUSE = 2.0                             # seconds without a word: what was said before that was another sentence
RESTS, STAYS = .6, .2                   # so long on the last of several things means that his hand is done, and so long on one that he means it and does not only pass over it
LATE, GONE = 4.0, 15.0                  # seconds after his last word in which his words are done without asking a model, and in which they still mean that place at all
ROOT, PARAGRAPH, UNITS = 2, 4, dict(word=2, line=3)
u.WindowFromPoint.restype, u.GetAncestor.restype = w.HWND, w.HWND
u.WindowFromPoint.argtypes, u.GetAncestor.argtypes = [w.POINT], [w.HWND, w.UINT]
FOLDERS, DESK = {"CabinetWClass"}, {"Progman", "WorkerW"}
SPACE = {"Group", "Pane", "Window", "Custom", "Document", "Table", "List", "Tree", "ScrollBar", "TitleBar", "Header", ""}      # where nothing certain is pointed at
MORE = {50025: "Custom", 50030: "Document", 50032: "Window", 50033: "Pane", 50036: "Table", 50008: "List", 50023: "Tree", 50014: "ScrollBar", 50037: "TitleBar", 50034: "Header", 50035: "HeaderItem"}
PRESS = {"Button", "Hyperlink", "CheckBox", "RadioButton", "MenuItem", "TabItem", "SplitButton", "ListItem", "TreeItem", "ComboBox", "Edit", "Slider", "DataItem", "HeaderItem"}
ROWS = {"ListItem", "DataItem", "TreeItem"}
CALLED = dict(Button="button", SplitButton="button", Hyperlink="link", Image="picture", Edit="box", ComboBox="box", CheckBox="box to tick", ListItem="entry", DataItem="entry", TreeItem="entry", TabItem="tab", MenuItem="menu entry", Text="text")
WORDS = set("word sentence paragraph line text heading headline title number link".split())         # a part of what is written: the Delete near it is for all of it, as Discard is for the whole mail
PUSH = {"Button", "SplitButton", "MenuItem"}
DELETE, SHUTTING = "delete|remove|trash|erase|discard|löschen|entfernen|eliminar|borrar|supprimer|excluir|remover|elimina|verwijderen", "schlie(?:ß|ss)en|fermer|cerrar|fechar|chiudi"
DELETES = re.compile(rf"(?i)\b(?:{DELETE})\b|^\W*bin(?: (?:this|it|item|entry|message|post))?\W*$|\bto (?:the )?(?:recycle |recycling )?bin\b")        # "Ich bin morgen nicht da" deletes nothing
DROPS = re.compile(rf"(?i)\W*(?:{DELETE}|bin)(?:\W+(?:this|the|it|item|entry|message|post|comment|from|my|your|cart|basket|list))*\W*")         # all of a link: "Remove old wallpaper" is what he wants gone
SHUTS, CROSS = re.compile(r"(?i)\W*(?:x\W+)?(?:close|dismiss|got it|no thanks|not now|hide)\b.{0,20}|\W*[x×✕✖]\W*"), re.compile(r"(?i)\W*x\W*")
SHUT = re.compile(r"(?i)\b(?:close|dismiss|got it|no thanks|not now|hide)\b")          # anywhere in the name of a button: "Click to close"
SHUTTAB = re.compile(rf"(?i)\b(?:close|{SHUTTING})\b")
LEAVE = re.compile(rf"(?i)\W*(?:cancel|abbrechen|annuler|cancelar|annulla|{SHUTTING})(?:\W*\(.{{1,12}}\))?\W*")         # the way out of a box that has no Close. Whole: "Cerrar sesión" signs him out
SITES = re.compile(r"(?i)(?!.*\b(?:continue|log ?in|sign ?(?:in|up)|connect)\b).{0,40}\b(?:facebook|messenger|whatsapp|linkedin|reddit|telegram|pinterest|bluesky|mastodon)\b.{0,40}|(?:share (?:by|via|with|on) )?(?:e-?mail|threads)|copy (?:the )?link")       # with these beside it, X is the site

# ---- his words ------------------------------------------------------------------
COUNTS = dict(zip("two three four five six seven eight nine ten".split(), range(2, 11)), both=2, couple=2)
NOUNS = dict(link={"Hyperlink"}, button={"Button", "SplitButton"}, picture={"Image"}, image={"Image"}, photo={"Image"}, file=ROWS, folder=ROWS, row=ROWS, line=set(), entry=set(), item=set(), card=set(), message=set(), email=set(), mail=set(), text=set(), paragraph=set(), sentence=set(), heading=set(),
             headline=set(), title=set(), word=set(), number=set(), price=set(), name=set(), address=set(), box={"Edit", "ComboBox"}, field={"Edit", "ComboBox"}, thing=set(), one=set(), guy=set(), drawing=set(), arrow=set(), circle=set())
NOUN = rf"(?:{'|'.join(NOUNS)})s?"
SIDE = r"(?:just |right |directly )?(?:(?P<side>on the left(?: side)? of|on the right(?: side)? of|to the left of|to the right of|left of|right of|next to|beside|above|over|on top of|below|under|underneath|beneath) )(?:this|that|it)(?: one)?"
ONE = rf"(?:this|that)(?: {NOUN})?(?: (?:right |over )?(?:here|there))?"
MANY = rf"(?:(?:both(?: of)?|all(?: of)?|all) )?(?:these|those)(?: (?P<n>\d|{'|'.join(COUNTS)}))?(?: {NOUN})?(?: (?:right |over )?(?:here|there))?|(?P<both>both) (?:of )?(?:these|those)"
WHAT = rf"(?P<what>the (?:{NOUN}) {SIDE}|{MANY}|{ONE})"
PLACE = rf"(?:(?:in|into|on|onto|to|over|right|down|up) )*(?P<to>here|there|(?:this|that)(?: (?:{NOUN}|list|column|window|side|place|spot))?)"
SAYS = {act: re.compile(rule) for act, rule in dict(
    copy=rf"(?:copy|grab) {WHAT}(?: for me)?", open=rf"(?:open|click|click on|press|tap|hit|select|choose|pick|go to) (?:on )?{WHAT}(?: up| for me)?", close=rf"(?:close|dismiss) {WHAT}",
    delete=rf"(?:delete|remove|trash|erase|get rid of|throw away|bin) {WHAT}(?: for me)?", put=rf"(?:put|move|drag|drop|place|bring) {WHAT} {PLACE}",
    bigger=rf"(?:make|draw) {WHAT} (?:a (?:bit|little) |much )?(?:bigger|larger)", smaller=rf"(?:make|draw) {WHAT} (?:a (?:bit|little) |much )?smaller").items()}
POLITE = re.compile(r"^(?:(?:ok|okay|so|and|now|then|please|hey|terp|just|alright|well|um|uh|can you|could you|would you|will you|go ahead and) )+(?=\S)")
# "This week" and "I think that ..." point at nothing.
TIMES = set("week month year morning afternoon evening night time way weekend monday tuesday wednesday thursday friday saturday sunday summer winter spring autumn pc computer app website site page tab window screen".split())
AFTER_THAT = NOUNS.keys() | {"ones", "here", "there", "to", "in", "into", "on", "onto", "over", "is", "for", "and", "with", "up", "down", "bigger", "smaller", "mean", "means", "say", "says", "do", "does"}


def bare(text):
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*", text.casefold().replace("\u2019", "'"))


def pointers(said):
    """Which of these words point at something: [(first, last, word)]. "This one here" is one place."""
    out = []
    for i, x in enumerate(said):
        after, before = said[i + 1] if i + 1 < len(said) else "", said[i - 1] if i else ""
        if x in ("this", "these", "those"):
            ok = after not in TIMES
        elif x == "that":
            ok = after not in TIMES and (not after or after in AFTER_THAT or after.rstrip("s") in NOUNS) and before not in ("so", "after", "before", "sure", "think", "know", "hope", "said")
        elif x in ("here", "there"):
            ok = after not in ("is", "are", "was", "were", "will", "you", "we") and before not in ("is", "are", "be", "hey", "hi", "from", "out", "almost")
        elif x == "it":
            ok = before in ("to", "beside", "above", "below", "under", "of") and any(y in ("next", "one", "left", "right") for y in said[max(0, i - 6):i])
        else:
            ok = tongue.has("points", x)
        if not ok:
            continue
        near = out and i - out[-1][1] <= 3 and x in ("here", "there") and not ({"put", "move", "drag", "drop", "place", "bring"} & set(said[:i])) and all(y in ("one", "right", "over", "thing") or y in NOUNS for y in said[out[-1][1] + 1:i])
        if near:
            out[-1] = (out[-1][0], i, out[-1][2])
        else:
            out.append((i, i, x))
    return out


def command(text):
    """What a simple sentence asks for, or nothing: act, noun, how many, which side of it, and the words that point."""
    whole = bare(text)
    front = POLITE.match(" ".join(whole) + " ")
    first = len(front[0].split()) if front else 0
    said = whole[first:]
    while said and said[-1] in ("please", "now", "thanks"):
        said.pop()
    for act, rule in SAYS.items():
        m = rule.fullmatch(" ".join(said))
        if not m:
            continue
        got, what = m.groupdict(), m["what"].split()
        if any(x in TIMES for x in what):
            return None
        at = lambda name: first + len(m.string[:m.start(name)].split())
        many = {"these", "those"} & set(what)
        n = got.get("n") and (COUNTS.get(got["n"]) or int(got["n"])) or 2 * (what[0] == "both") or 0
        noun = next((x for y in what for x in (y, y[:-1]) if x in NOUNS and x not in ("one", "thing", "guy")), "")
        begin = at("what") + (len(what) - 1 - next(i for i, x in enumerate(reversed(what)) if x in ("this", "that", "it")) if got.get("side") else 0)
        ref = begin, at("what") + len(what) - 1
        return Bag(act=act, verb=said[0], noun=noun, many=bool(many), n=n, side=got.get("side") or "", what=ref, to=(at("to"), at("to") + len(m["to"].split()) - 1) if got.get("to") else None, said=whole)
    return None


def beneath(text):
    """Is this about the words under his mouse, said with just those words? ("copy" or "read", which part of them), or nothing."""
    said = " ".join(bare(text))
    front = POLITE.match(said + " ")
    said = (said[len(front[0]):] if front else said).split()
    while said and said[-1] in ("please", "thanks"):
        said.pop()
    return undermouse.asks(said)


# ---- when each word was said -------------------------------------------------------
def matched(said, heard):
    """The time of each word of his request, from what these ears heard. The voice service may have written some of it another way."""
    names, m = [(bare(x[0]) or [""])[0] for x in heard], len(said)
    start = len(names) - m
    while m > 1 and start > 0 and names[start - 1] in ("um", "uh") and heard[start][1] - heard[start - 1][2] <= PAUSE:
        start -= 1
    if 1 < m and start > 0 and heard[start][1] - heard[start - 1][2] > PAUSE and all(heard[i][1] - heard[i - 1][2] <= PAUSE for i in range(1 - m, 0)):
        alike = {"that": "this", "those": "these", "there": "here", "remove": "delete"}
        if all(alike.get(x, x) == alike.get(y, y) for x, y in zip(names[-m:], said)):
            names[-m:] = said                 # "delete this" again, heard as "delete that": the old exact match must not win

    def same(first, end):
        """[(which word he said, which one was heard)], from the end, because the last time he said it counts."""
        blocks = difflib.SequenceMatcher(None, names[first:end][::-1], said[::-1], False).get_matching_blocks()
        return [(m - 1 - b - i, end - 1 - a - i) for a, b, size in blocks for i in range(size)]
    if not (every := same(0, len(names))):
        return {}
    first = end = max(k for _, k in every)      # the last word that fits is in this sentence. One before it may fit better, but not for this one
    while first and heard[first][1] - heard[first - 1][2] <= PAUSE:
        first -= 1
    while end + 1 < len(names) and heard[end + 1][1] - heard[end][2] <= PAUSE:
        end += 1
    return {i: heard[k][1:3] for i, k in same(first, end + 1)}


def when(times, first, last):
    """From when to when he said these words of the request. A word that was heard as another one lies between its neighbours."""
    got = [times[i] for i in range(first, last + 1) if i in times]
    if got:
        a, b = got[0][0], got[-1][1]
        if first not in times and first - 1 in times and 0 < a - times[first - 1][1] < 1.5:
            a = times[first - 1][1]
        if last not in times and last + 1 in times and 0 < times[last + 1][0] - b < 1.5:
            b = times[last + 1][0]
        return a, b
    if first - 1 in times and last + 1 in times and times[last + 1][0] - times[first - 1][1] < 1.5:
        return times[first - 1][1], times[last + 1][0]
    if first - 1 in times and max(times) == first - 1:
        return times[first - 1][1], times[first - 1][1] + .3
    return None


# ---- the way of the mouse -------------------------------------------------------------
def speed(path, at):
    """Pixels a second around this moment. path: [(time, x, y)]"""
    near = path[bisect.bisect(path, (at - .06,)):bisect.bisect(path, (at + .06,))]
    if len(near) < 2 or near[-1][0] <= near[0][0]:
        return 0.0
    return sum(math.dist(a[1:3], b[1:3]) for a, b in zip(near, near[1:])) / (near[-1][0] - near[0][0])


def hurry(path, a, b):
    """Was he on the way to it while he said it? Then it is where he arrives and not where he came from."""
    # Speed looks both ways. Do not discount a settled destination because
    # the hand left it after the word, or arrived just as the word began.
    path = path[:bisect.bisect(path, (b + .001,))]
    a = max(a, b - .15)
    steps = max(1, int((b - a) / .03))
    return sum(speed(path, a + (b - a) * i / steps) for i in range(steps + 1)) / (steps + 1) > SLOW * .75


def idle(word, rest, other=False):
    """Did the mouse only lie there when he said it? rest: how long it had not moved. other: it is on another window than the one he works in, so it has to be known that he moved it."""
    return other and rest is None or (rest or 0) > (THAT if word.split()[0] == "that" else STILL)


def there(path, at):
    """Where the mouse was at that moment."""
    n = bisect.bisect(path, (at + .001,))
    return path[max(0, n - 1)][1:3]


def still(spot, x, y):
    """Is what was found at that spot also what is under this place? On a busy PC a look can take a second, and by then he was elsewhere."""
    leaf = spot[3].leaf
    return math.dist(spot[1:3], (x, y)) <= 12 or bool(leaf and leaf.role not in SPACE | ROWS and away(leaf.at, x, y) <= 3)


def weigh(spots, path, said, until, on=lambda spot, x, y: True):
    """How much each place counts for a word that was said from said[0] to said[1]: most while it was said, less before and after, and next to nothing while the mouse hurried on.
    spots: (time, ...) in order, each lasts until the next. until: when the last one ended. The last number is what no spot can answer for."""
    a, b = said
    late, out, lost = hurry(path, a, b), [], 0.0
    for n, s in enumerate(spots):
        t, end, total = s[0], spots[n + 1][0] if n + 1 < len(spots) else until, 0.0
        t, end = max(t, a - .9), min(end, b + 1.0)
        while t < end:
            dt = min(.03, end - t)
            mid = t + dt / 2
            off = max(0.0, a - .15 - mid, mid - b - .15)
            n = dt * math.exp(-off / .35) * (.25 if late and mid < b else 1) / (1 + (speed(path, mid) / SLOW) ** 2)
            if on(s, *there(path, mid)):
                total += n
            else:
                lost += n
            t += dt
        out.append(total)
    return out + [lost]


def loop(path, said):
    """The way around something, while he said a word, if the mouse came back to about where it began."""
    way = [p[1:3] for p in path if said[0] - 1.6 <= p[0] <= said[1] + 1.0]
    if len(way) < 8:
        return None
    best = None
    for i in range(0, len(way), 2):
        for j in range(len(way) - 1, i + 6, -1):
            xs, ys = [p[0] for p in way[i:j + 1]], [p[1] for p in way[i:j + 1]]
            size = min(max(xs) - min(xs), max(ys) - min(ys))
            if size > 40 and math.dist(way[i], way[j]) < .35 * max(max(xs) - min(xs), max(ys) - min(ys)):
                area = abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(way[i:j + 1], way[i + 1:j + 1] + way[i:i + 1]))) / 2
                if area > .4 * (max(xs) - min(xs)) * (max(ys) - min(ys)) and (best is None or area > best[0]):        # a zigzag encloses nothing
                    best = area, way[i:j + 1]
    return best and best[1]


def inside(way, x, y):
    odd = False
    for (ax, ay), (bx, by) in zip(way, way[1:] + way[:1]):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            odd = not odd
    return odd


def mouse():
    p = w.POINT()
    return (p.x, p.y) if u.GetPhysicalCursorPos(c.byref(p)) else None


class Trail:
    """The last half minute of the mouse, what it was on while he talked, and when he said which word. A call begins it, and with the call it is gone."""

    def __init__(self, on, talks, look, where=mouse):
        self.on, self.talks, self.look, self.where, self.thread, self.lock = on, talks, look, where, None, threading.Lock()
        self.forget()

    def forget(self):
        self.path, self.spots, self.words = collections.deque(maxlen=1200), collections.deque(maxlen=500), collections.deque(maxlen=160)

    def begin(self):
        with self.lock:
            if not (self.thread and self.thread.is_alive()):
                self.thread = threading.Thread(target=self.run, daemon=True)
                self.thread.start()

    def heard(self, said):
        """[(word, from, to)] from the ears."""
        old = time.perf_counter() - KEEP
        self.words = collections.deque((x for x in [*self.words, *said] if x[2] >= old), maxlen=self.words.maxlen)          # a new one each time: the watch below may be looking at the old one

    def run(self):
        last, asked, spoke, at = None, 0.0, -9.0, None
        while self.on():
            now, here = time.perf_counter(), self.where()
            if here:
                if last is None or math.dist(here, last) > 2:
                    last = here
                    at = now
                self.path.append((now, *here))
                while self.path[0][0] < now - KEEP:
                    self.path.popleft()
                if self.talks():
                    spoke = now
                words = self.words
                late = words and now - words[-1][2] < 1.6         # his hand may still arrive. After any other sentence nothing is looked up, so that it is not slowed down
                if now - spoke < (1 if late else .1) and (now - asked > .25 or self.spots and here != self.spots[-1][1:3] and now - asked > .055 or not self.spots):       # what is under it can move as well, when the page scrolls
                    fresh = now - asked > 1
                    asked = now
                    try:
                        under = self.look(*here)
                    except Exception:           # a window or a drawing that goes at this moment. The next look is as good, and the way goes on
                        under = Bag(top=None, leaf=None, ours=[])
                    self.spots.append((max(at, now - 2) if fresh else now, *here, under))
                    while self.spots[0][0] < now - KEEP:
                        self.spots.popleft()
            time.sleep(.03)
        self.forget()

    def moved(self, before):
        """How long the mouse had not moved at this moment. None: nobody knows, the call is that young."""
        way = [p for p in list(self.path) if p[0] <= before]
        for p, q in zip(reversed(way[:-1]), reversed(way)):
            if math.dist(p[1:], q[1:]) > 3:
                return before - q[0]
        return before - way[0][0] if way and before - way[0][0] > STILL else None

    def settle(self, check=lambda: None):
        """He ends with "there" and is still on the way: a moment for him to arrive."""
        end = time.perf_counter() + .5
        while time.perf_counter() < end and self.path and speed(list(self.path), time.perf_counter() - .05) > SLOW * .4:
            check()
            time.sleep(.03)


# ---- what is there ---------------------------------------------------------------------
def element(e):
    """One control as Windows describes it at this moment. e was fetched with page.client().wanted."""
    get, r, kind = e.GetCachedPropertyValue, e.CachedBoundingRectangle, e.CachedControlType
    secret = bool(get(page.PASSWORD))
    return Bag(el=e, key=tuple(get(page.RUNTIME) or ()), role=page.ROLES.get(kind) or MORE.get(kind, ""), name=(e.CachedName or "").strip(), at=(r.left, r.top, r.right, r.bottom),
               value="" if secret else page.clean(get(page.VALUE)), secret=secret, can=bool(get(page.CANINVOKE) or get(page.CANSELECT)))


def fresh(thing):
    """The same control as it is now, or nothing if it is gone."""
    try:
        now = element(thing.el.BuildUpdatedCache(page.client().wanted))
    except (page.comtypes.COMError, ValueError, AttributeError):
        return None
    # A recycled control can still answer BuildUpdatedCache, even under
    # the same runtime id. Follow movement, not a replacement action.
    if (now.key, now.role, now.name, now.secret) != (thing.key, thing.role, thing.name, thing.secret):
        return None
    return now if now.at[2] > now.at[0] and now.at[3] > now.at[1] else None


def above(thing, most=14):
    """The control, then the box it is in, and so on outwards, up to the page or the window."""
    walk, wanted = page.client().ControlViewWalker, page.client().wanted
    while thing and most:
        yield thing
        most -= 1
        try:
            e = walk.GetParentElementBuildCache(thing.el, wanted)
            thing = element(e) if e else None
        except (page.comtypes.COMError, ValueError):
            return
        if thing and thing.role in ("Document", "Window"):
            return


def big(box):
    return max(0, box[2] - box[0]) * max(0, box[3] - box[1])


def holds(out, box, slack=2):
    return out[0] - slack <= box[0] and out[1] - slack <= box[1] and box[2] <= out[2] + slack and box[3] <= out[3] + slack


def away(box, x, y):
    return math.hypot(max(box[0] - x, 0, x - box[2]), max(box[1] - y, 0, y - box[3]))


def box_of(row):
    f = row.get("frame")
    return tuple(row["at"]) if len(row.get("at") or ()) == 4 else (f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]) if f else (0, 0, 0, 0)


def short(text, most=60):
    text = " ".join(str(text or "").split())
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0] + " ..."


class Sure(dict):
    """A step from his own words and his own hand. One that a model wrote is never this."""


class Pointat:
    DO, PROMPT, WHOLE = {"pointed"}, "", True

    def __init__(self, host, where=mouse):
        self.host = host
        self.trail = Trail(lambda: host.live and not self.over, self.talks, self.under, where)
        self.over, self.read, self.question, self.todo, self.turn = False, None, None, None, None      # turn: the thread that carries out his request

    # ---- while he talks ----------------------------------------------------------------
    def began(self):
        """A call is open."""
        self.trail.begin()

    def talks(self):
        ears = getattr(self.host.s, "ears", None)
        if ears and getattr(ears, "when", self.trail.heard) != self.trail.heard:         # new ears, after he chose others
            ears.when = self.trail.heard
        return bool(ears and ears.talking)

    def stop(self):
        self.question = None

    def close(self):
        self.over = True

    def around(self):
        return ""

    def told(self, step):
        return "did what you pointed at"

    def under(self, x, y):
        """What is at this place on the screen. Nothing of a window he keeps private, and nothing of our own."""
        out, pid = Bag(top=None, leaf=None, ours=self.drawn(x, y)), w.DWORD()
        top = u.GetAncestor(w.HWND(u.WindowFromPoint(w.POINT(x, y)) or 0), ROOT)
        u.GetWindowThreadProcessId(w.HWND(top or 0), c.byref(pid))
        if top and self.host.desktop.allowed(pid.value) and not gaming.closed(top):
            try:
                out.leaf, out.top = element(page.client().ElementFromPointBuildCache(w.POINT(x, y), page.client().wanted)), top
            except (page.comtypes.COMError, ValueError):
                pass
        return out

    def drawn(self, x, y):
        """Which of our own drawings are there, the last one first."""
        draw, out = self.host.addons.get("draw"), []
        for m in list(getattr(draw, "made", None) or ()):
            s = next((s for s in draw.map if s["id"] == m["screen"]), None)
            if s and m.get("show", True) and m["k"] != "board" and away(self.bounds(m, s), x, y) < 6 * s["scale"]:
                out.insert(0, m["id"])
        return out

    @staticmethod
    def bounds(m, s):
        a, b, x, y = scene.box_of_all(m["parts"])
        return a + m["dx"] + s["x"], b + m["dy"] + s["y"], x + m["dx"] + s["x"], y + m["dy"] + s["y"]

    # ---- his sentence -------------------------------------------------------------------
    def ready(self, said, first, last):
        """When he said these words, if his ears here heard them and the mouse was watched then. Otherwise nothing."""
        times = matched(said, list(self.trail.words))
        span = when(times, first, last) if 2 * len(times) >= len(said) else None        # else it is another sentence, one he typed for example
        return span if span and self.trail.spots and self.trail.spots[0][0] < span[1] + .9 else None

    def home(self, text, window):
        """The window this sentence is about: another one than that in front, if all he pointed at is there."""
        self.turn = door.me()
        if not (self.question or POINTS.search(text) or tongue.has("points", text)) or getattr(self.host.terppilot, "guest", None):
            return window
        try:
            if beneath(text) and (at := self.aim(text)):
                return (top := self.under(*at).top) and self.win(top, window) or window
            if self.question and (plan := self.answer(text)):
                return self.win(plan.what[0].top, window) or window
            if not command(text):               # "turn that up": which window is all there is to know now, and that needs nothing read. The rest is looked up if the brain gets it
                said, _, spans = self.places(text)
                here = {self.over_window(s) for s, *_ in spans} if spans and time.perf_counter() - spans[-1][0][1] < GONE and not any(idle(said[a], self.trail.moved(s[1] + .9), True) for s, a, _ in spans) else {None}
                return len(here) == 1 and (top := here.pop()) and self.win(top, window) or window
            got = self.look(text, window)
            tops = {t.top for r in got.refs for t in r.things[:1]} if got and got.late < GONE and all(r.things and not idle(r.word, r.rest, True) for r in got.refs) else set()        # a mouse left lying on the other screen means nothing
            return len(tops) == 1 and self.win(tops.pop(), window) or window
        except Exception as e:                  # then it is a sentence like any other
            self.host.log("note", text=f"pointat: {e!r}"[:200])
            return window

    def win(self, top, window):
        """That window, read."""
        if window is not None and window.at["window_id"] == top:
            return window
        if self.read and top in self.read.wins:
            return self.read.wins[top]
        try:
            made = self.host.desktop.known(top)
        except Exception:
            made = None
        if self.read:
            self.read.wins[top] = made
        return made

    def aim(self, text):
        """The place that "under my mouse" means: where it was as he said that, or where it is, if he typed it or was still on his way. However long it has been lying there: he says himself that it counts."""
        said, now = bare(text), self.trail.where()
        k = next((i for i, x in enumerate(said) if x in ("mouse", "pointer", "cursor", "pointing", "hovering")), 0)
        span = self.ready(said, k, k)
        if not span or time.perf_counter() - span[1] > LATE:
            return now
        path = list(self.trail.path)
        if hurry(path, *span):
            self.trail.settle(self.host.terppilot.check)
            return self.trail.where() or now
        return there(path, sum(span) / 2)

    def over_window(self, span):
        """The window the mouse was over for most of a word, or nothing."""
        spots, score = list(self.trail.spots), collections.Counter()
        for s, n in zip(spots, weigh(spots, list(self.trail.path), span, max(time.perf_counter(), spots[-1][0]))):
            score[s[3].top] += n
        top, most = score.most_common(1)[0]
        return top if most > .6 * sum(score.values()) else None

    def places(self, text):
        """His words, what they ask for if they are simple, and [(when, first, last)] for those that point. None instead of that if one of them was not heard here."""
        said, cmd = bare(text), command(text)
        spans = [(self.ready(said, a, b), a, b) for a, b, *_ in ([cmd.what] + [cmd.to] * bool(cmd.to) if cmd else pointers(said))]
        return said, cmd, spans if spans and None not in [s for s, *_ in spans] else None

    def look(self, text, window):
        """What he pointed at with each such word of the sentence. Asked for several times for one sentence, and found once."""
        heard = self.trail.words[-1][1] if self.trail.words else 0
        if self.read and self.read.text == (text, heard):
            return self.read
        self.read, (said, cmd, spans) = None, self.places(text)
        if not spans:
            return None
        if time.perf_counter() - spans[-1][0][1] < 1 and hurry(list(self.trail.path), *spans[-1][0]):
            self.trail.settle(self.host.terppilot.check)
        self.read = Bag(text=(text, heard), used=False, cmd=cmd, refs=[], wins={}, rows={}, late=time.perf_counter() - max(s[1] for s, *_ in spans))
        for n, (span, first, last) in enumerate(spans):
            act = "to" if n and cmd else cmd.act if cmd else ""
            self.read.refs.append(Bag(word=" ".join(said[first:last + 1]), span=span, rest=self.trail.moved(span[1] + .9), **vars(self.found(span, act, cmd, window, self.read.refs[0].spots if act == "to" else ()))))
        return self.read

    def found(self, span, act, cmd, window, but=()):
        """The things that count for one word, the surest first, with how much each counts for. but: places that count for nothing, because what is put somewhere came from there."""
        path, spots = list(self.trail.path), list(self.trail.spots)
        until = max(time.perf_counter(), spots[-1][0])
        score, things, seen, gave, on = collections.Counter(), {}, {}, collections.defaultdict(list), (0, None)
        *each, none = weigh(spots, path, span, until, still)
        for s, n in zip(spots, each):
            if n <= .01 or s in but:
                continue
            leaf = s[3].leaf
            on = max(on, (n, leaf and s), key=lambda q: q[0])
            same = (s[3].top, leaf and leaf.key, tuple(s[3].ours), None if leaf and leaf.role not in SPACE and leaf.role not in ROWS else s[1:3])
            if same not in seen:
                seen[same] = self.meant(s, act, cmd, window)
            for t in seen[same]:
                score[t.key] += n / len(seen[same]) ** .5
                gave[t.key].append(s)
                if n > things.get(t.key, (0,))[0]:
                    things[t.key] = n, t
            none += 0 if seen[same] else n
        order = [(things[k][1], n) for k, n in score.most_common()]
        return Bag(things=[t for t, _ in order], weight=[n for _, n in order], none=none, spots=gave[order[0][0].key] if order else [], on=on[1])

    def meant(self, spot, act, cmd, window):
        """Which thing he can mean at one place: one, several that are equally near, or none."""
        t, x, y, under = spot
        noun = cmd.noun if cmd and act != "to" else ""
        out = []
        if under.ours and act in ("delete", "close", "put", "bigger", "smaller", "") and noun not in ("link", "button", "file", "folder"):
            m = next((m for m in self.host.addons["draw"].made if m["id"] == under.ours[0]), None)
            if m:
                s = next(s for s in self.host.addons["draw"].map if s["id"] == m["screen"])
                out.append(Bag(key=("ours", m["id"]), ours=m, label=short(m["words"]) or "my drawing", role="Drawing", at=self.bounds(m, s), top=under.top or 0, id=None, el=None, point=(x, y), secret=False, line=""))
        leaf = under.leaf and fresh(under.leaf)
        if leaf and act not in ("bigger", "smaller") and not (out and act == "put"):
            was = under.leaf.at
            x, y = x + leaf.at[0] - was[0], y + leaf.at[1] - was[1]             # the page was scrolled since: the place moved along with what is there
            desk = native.kind(under.top) in DESK
            it = None if desk else self.win(under.top, window)
            if desk or it is not None:
                fits = self.desk(leaf, act) if desk else self.fits(leaf, it, x, y, act, noun)
                for f in fits:
                    f.top, f.point = under.top, (x, y)
                out += fits
        if act == "to" and not out and not under.leaf:   # a vanished control isn't a blank place
            out.append(Bag(key=("place",), ours=None, label="", role="Place", at=(x, y, x, y), top=under.top, id=None, el=None, point=(x, y), secret=False, line=""))
        return out

    # ---- one place on the screen --------------------------------------------------------
    def rows(self, it, force=False):
        """The controls of a window with their numbers, its plain words as well, as of now."""
        if not force and self.read and id(it) in self.read.rows:
            return self.read.rows[id(it)]
        (it.read if force else getattr(it, "recent", it.read))()
        rows = [r for r in it.body] + [t for t in it.tabs] if hasattr(it, "tap") else [dict(r, id=i) for i, r in it.rows.items()]
        if self.read:
            self.read.rows[id(it)] = rows
        return rows

    def number(self, thing, it):
        """The number this window gives the control, or nothing."""
        rows = self.rows(it)
        if hasattr(it, "tap"):
            n = it.known_page.number(thing.key)
            return n if n in it.rows else None
        hits = [r["id"] for r in rows if (r.get("label") or "") == thing.name and all(abs(a - b) < 4 for a, b in zip(box_of(r), thing.at))]
        return hits[0] if len(hits) == 1 else None

    def thing(self, one, it, role=None, id=None, **more):
        return Bag(**{**dict(key=one.key, ours=None, label=one.name or short(one.value), role=role or one.role, at=one.at, id=self.number(one, it) if id is None and it is not None else id, el=one, secret=one.secret, line=""), **more})

    def row(self, r, line=""):
        """The same for a row of the window."""
        el = element(r["el"]) if r.get("el") else None
        return Bag(key=el.key if el else ("row", r["id"]), ours=None, label=r.get("label") or "", role=r["role"], at=box_of(r), id=r["id"], el=el, secret=bool(r.get("is_password")), line=line)

    def fits(self, leaf, it, x, y, act, noun):
        want, up = NOUNS.get(noun) or set(), list(above(leaf))
        if native.kind(it.at["window_id"]) in FOLDERS and act in ("copy", "open", "delete", "put", "to"):
            entry = next((a for a in up if a.role in ROWS), None)
            paths = self.files(it, entry.name if entry else None, act == "to") if not entry or entry.role != "TreeItem" else []        # what is in the folder tree is not in the list beside it
            if len(paths) == 1:
                return [self.thing(entry or leaf, it, "File", label=os.path.basename(paths[0]) or paths[0], path=paths[0])]
            if act != "open" or entry:
                return [t] if act == "open" and (t := self.thing(entry, it)).id is not None else []        # a drive, a folder in Home: Explorer opens it by itself
        if act == "delete":
            return [] if noun in WORDS else self.beside(up, it, DELETES)
        if act == "close":
            tab = next((a for a in up if a.role == "TabItem"), None)
            if tab:                             # only a browser closes its own tabs by their number. Elsewhere a click on one just goes there
                one = self.thing(tab, it)
                row = it.rows.get(one.id)
                if row and not row.get("web") and row in list(getattr(it, "tabs", ())):
                    return [one]
                inner = [r for r in self.rows(it) if r["role"] in PUSH and (SHUTS.fullmatch(r.get("label") or "") or SHUTTAB.search(r.get("label") or "")) and holds(tab.at, box_of(r)) and r["id"] in it.rows]
                return [self.row(inner[0], short(one.label))] if len(inner) == 1 else []
            shut = self.beside(up, it, SHUTS)
            return [] if shut is None else shut or [Bag(key=("window", it.at["window_id"]), ours=None, label=it.title or it.app, role="Window", at=frame(it), id=None, el=None, secret=False, line="")]
        if act == "open":
            hits = [a for a in up if (a.role in want if want else a.role in PRESS and (a.can or a.role in ("Button", "Hyperlink", "Edit", "ComboBox", "CheckBox")))]
            for a in hits[:3]:
                if (n := self.number(a, it)) is not None:
                    return [self.thing(a, it, id=n)]
            return self.near(it, x, y, lambda r: r["role"] in (want or PRESS - {"DataItem"})) if up[0].role in SPACE else []
        if act == "to":
            box = next((a for a in up[:3] if a.role in ("Edit", "ComboBox")), None)
            return [self.thing(box or next((a for a in up if a.name and a.role in SPACE | ROWS and big(a.at) < .4 * big(frame(it))), leaf), it)]
        if noun in ("row", "line", "entry", "item", "card", "message", "email", "mail") and act == "copy":
            one = next((a for a in up if a.role in ROWS and a.name), None)
            return [self.thing(one, it)] if one else []
        if want:
            one = next((a for a in up if a.role in want), None)
            return [self.thing(one, it)] if one else self.near(it, x, y, lambda r: r["role"] in want)
        if leaf.role not in SPACE and not (leaf.role in ROWS and hasattr(it, "tap")) and (leaf.name or leaf.value or leaf.role in ("Edit", "Image")):
            return [self.thing(leaf, it)]
        return self.near(it, x, y, lambda r: r["role"] not in ("Group",) and r["role"] not in SPACE)

    def near(self, it, x, y, ok):
        """Beside things and on none: the nearest, and all that are as near."""
        reach = NEAR * (u.GetDpiForWindow(w.HWND(it.at["window_id"])) or 96) / 96
        rows = sorted(((away(box_of(r), x, y), big(box_of(r)), n) for n, r in enumerate(self.rows(it)) if big(box_of(r)) and (r.get("label") or r.get("value")) and ok(r)), key=lambda q: q[:2])
        inner = [q for q in rows if q[0] == 0][:1]
        rows = inner or [q for q in rows if q[0] <= reach and q[0] <= rows[0][0] * 1.6 + 3]
        return [self.row(self.rows(it)[n]) for _, _, n in rows[:3]]

    def beside(self, up, it, rule):
        """The Delete of the line he points at: the only one in the smallest box around it that has any. None: an X is there, but not one that closes."""
        name, rows, near, most = up[0].name, self.rows(it), [], .3 * big(frame(it))
        for a in up:
            if big(a.at) > most:
                break
            near.append(a)
        held = lambda r: any(holds(a.at, box_of(r)) for a in near)
        share = rule is SHUTS and any(r["role"] in PRESS and SITES.fullmatch(r.get("label") or "") and held(r) for r in rows)

        def does(role, name):
            if rule is DELETES:                 # an entry is the thing itself, whatever its name says
                return role in PUSH and rule.search(name) or role == "Hyperlink" and DROPS.fullmatch(name)
            return rule.fullmatch(name) and (not CROSS.fullmatch(name) or role in ("Button", "SplitButton") and not share)
        says = does(up[0].role, name) or rule is SHUTS and up[0].role == "Button" and SHUT.search(name)        # "Inbox" and "Share on X" end in an x and close nothing
        if up[0].role in PRESS and says and (n := self.number(up[0], it)) is not None:
            return [self.thing(up[0], it, id=n, line=self.line(it, n))]
        ways = [r for r in rows if r["role"] in PUSH | {"Hyperlink"} and len(r.get("label") or "") < 60 and r["id"] in it.rows]
        those, out = [r for r in ways if does(r["role"], r.get("label") or "")], [r for r in ways if rule is SHUTS and LEAVE.fullmatch(r.get("label") or "")]
        for n, a in enumerate(near if those or out else ()):
            hits = [r for r in those if holds(a.at, box_of(r))]
            hits = [r for r in hits if rule is SHUTS or r["role"] != "Hyperlink"] or hits
            if not hits and not any(b.role in ROWS for b in near[:n + 1]) and not any(r["role"] in ("Edit", "ComboBox") and r.get("value") and holds(a.at, box_of(r)) for r in rows):      # not the Cancel of an order in a list, and not over something he has filled in
                hits = [r for r in out if holds(a.at, box_of(r))]
            if hits:
                return [self.row(hits[0], self.line(it, hits[0]["id"]) or short(up[0].name))] if len(hits) == 1 else []
        return None if rule is SHUTS and any(CROSS.fullmatch(r.get("label") or "") and held(r) for r in ways) else []

    def line(self, it, n):
        """The words that say whose button that is."""
        try:
            return short(it.whose(n, True).split("\n")[0] if hasattr(it, "whose") else "")
        except Exception:
            return ""

    def files(self, it, name, folder=False):
        """The file an entry of a folder window stands for, in the tab he sees: one behind it can have another of that name. folder: a place for one; without an entry that is the folder that is open."""
        if not name and not folder:
            return []
        here, real = carry.shows(it.at["window_id"], name)
        return self.among([here], name, folder) if here else [p for p in real if os.path.isdir(p) == folder]        # a folder or a drive in Home and the like is only a place

    def desk(self, leaf, act):
        """An icon on his desktop. That is no window that can be read, so only files and folders are known there."""
        if act not in ("copy", "open", "delete", "put", "to", ""):
            return []
        entry = next((a for a in above(leaf) if a.role in ROWS), None)
        paths = self.among(carry.desk(), entry.name if entry else None, act == "to")
        return [self.thing(entry or leaf, None, "File", label=os.path.basename(paths[0]) or paths[0], path=paths[0])] if len(paths) == 1 else []

    @staticmethod
    def among(here, name, folder):
        """What an entry of this name is in these folders. With hidden endings two can look the same: then it is none."""
        if not name:
            return here[:1] if folder else []
        try:
            hits = [os.path.join(p, n) for p in here for n in os.listdir(p) if name.casefold() in (n.casefold(), os.path.splitext(n)[0].casefold())]
        except OSError:
            return []
        return [p for p in hits if not folder or os.path.isdir(p)] or (here[:1] if folder and hits else [])

    # ---- what comes of it ---------------------------------------------------------------
    def quick(self, text, window):
        hasty = getattr(window, "hasty", False) or self.turn is not door.me()       # what listens only wants to know whether these words are for here: nothing is outlined, asked or used up for that
        if getattr(self.host.terppilot, "guest", None):        # another program has no hand on his mouse, and does not answer for him
            return None
        if self.question:
            if (plan := self.answer(text)) or not hasty:
                self.question = self.question if hasty else None
            if plan:
                if hasty:
                    return Sure(do="pointed")
                if self.read:
                    self.read.rows, self.read.wins = {}, {}         # that was how it looked when he was asked
                try:
                    plan.what, plan.to = [self.now(t, window) for t in plan.what], plan.to and self.now(plan.to, window)
                except Trouble:
                    if plan.what[0].el:
                        return self.changed()
                    raise
                return self.go(plan, window)
        if ask := beneath(text):
            if ask[0] == "copy" and "system" not in self.host.addons:
                return None                     # he switched that part off
            if not hasty:
                self.todo = Bag(act="beneath", read=ask[0] == "read", unit=ask[1], at=self.aim(text))
            return Sure(do="pointed", act=ask[0])
        if not POINTS.search(text) or not (cmd := command(text)):
            return None
        if hasty:                               # he has just said it: only whether this will do, and nothing is asked of any window
            spans = [self.ready(cmd.said, *at) for at in (cmd.what, cmd.to) if at]
            return Sure(do="pointed") if None not in spans and not idle(cmd.said[cmd.what[0]], self.trail.moved(spans[-1][1] + .9)) else None
        if cmd.act == "copy" and not cmd.noun and window is not None and self.marked(window):
            return None                         # what he marked is what he means, wherever the mouse came to lie
        got = self.look(text, window)
        plan = self.plan(cmd, got, window.at["window_id"] if window is not None else None)       # none in front: he looks at his desktop
        if not plan and got and not got.used and got.late <= LATE and cmd.act in ("open", "put") and not cmd.many:
            for ref in got.refs:
                if ref.on and not idle(ref.word, ref.rest) and not fresh(ref.on[3].leaf):
                    return self.changed()
        return self.go(plan, window) if plan else None

    def changed(self):
        """Ask again rather than pass a stale target to another way of pressing it."""
        if self.read:
            self.read.used = True
        self.todo = Bag(act="changed")
        return Sure(do="pointed", act="changed")

    def now(self, t, window):
        """The same thing as it is by the time he has answered. Meanwhile it can have moved, and in many windows its number is another one's then."""
        it = None if t.ours else self.win(t.top, window)
        if t.ours or not t.el and t.id is None and it:          # our own drawing, or all of a window
            return t
        if not t.el:                            # a row of a normal window has only its number, so it is looked for: the only one of its name, or as many as before and one in its place
            same = self.twins(t, it) if it else []
            hits = same if len(same) == 1 else [r for r in same if all(abs(a - b) < 4 for a, b in zip(box_of(r), t.at))]
            if len(same) != t.twins or len(hits) != 1:
                raise Trouble(f"{t.label[:60]!r} is gone meanwhile")
            here, id = Bag(at=box_of(hits[0])), hits[0]["id"]
        elif not (here := fresh(t.el)) or it is None and (t.id is not None or t.role != "File") or t.id is not None and (id := self.number(Bag(key=t.key, name=here.name, at=here.at), it)) is None:
            raise Trouble(f"{t.label[:60]!r} is gone meanwhile")
        dx, dy = here.at[0] - t.at[0], here.at[1] - t.at[1]
        return Bag(**{**vars(t), "at": here.at, "point": (t.point[0] + dx, t.point[1] + dy), "id": None if t.id is None else id})

    def twins(self, t, it):
        """The rows of a window with the role and the name of this one."""
        return [r for r in self.rows(it) if (r["role"], r.get("label") or "") == (t.role, t.label)]

    def marked(self, window):
        """Is there a selection in this window?"""
        system = self.host.addons.get("system")
        try:
            return bool(system and system.selected(window).strip())
        except Exception:                       # a box that is not read, for example: then the usual way says so
            return False

    def go(self, plan, window):
        """A press on something harmless goes the way of every short command, with all that is checked there. The rest is done in serve()."""
        one, it = plan.what[0], self.win(plan.what[0].top, window)
        if self.read:
            self.read.used = True               # typed once more, the same words do not mean the same place
        if plan.act in ("open", "close") and len(plan.what) == 1 and one.id is not None and it is window and not (plan.verb == "open" and (one.role == "File" or self.twice(one, it))):       # a click only marks a file
            row = it.rows.get(one.id)
            if row:
                tab = one.role == "TabItem" and not row.get("web") and row in getattr(it, "tabs", ())
                expected = row["role"], row.get("label")
                if not one.el:
                    one.twins = len(self.twins(one, it))
                self.show(one, 0 if tab and plan.act == "open" else .3)
                # The outline gives time for another row to take this number.
                # Re-resolve against a new reading, before the ordinary click
                # path takes its first snapshot of the intended target.
                self.rows(it, force=True)
                try:
                    one = self.now(one, it)
                except Trouble:
                    return self.changed()
                row = it.rows.get(one.id)
                if not row or (row["role"], row.get("label")) != expected:
                    return self.changed()
                if tab:
                    if row.get("web") or row not in getattr(it, "tabs", ()):
                        return self.changed()
                    return reflex.Reflex("tab" if plan.act == "open" else "close tab", row, row["label"])
                return reflex.Reflex("click", dict(row, id=one.id), row.get("label") or one.label)
            return self.changed()               # never pass a missing row number to serve()
        if plan.act == "close" and one.role == "TabItem":
            return None
        self.todo = plan
        return Sure(do="pointed", act=plan.act)

    @staticmethod
    def twice(one, it):
        """Does it take a double click? An entry of a list in a normal program does, but not one in the folder tree of File Explorer."""
        return one.role in ROWS and not hasattr(it, "tap") and not (one.role == "TreeItem" and native.kind(it.at["window_id"]) in FOLDERS)

    def show(self, thing, wait=0.0):
        """Outline what was understood, and leave him a moment to say stop before anything happens to it."""
        L = self.host.terppilot
        L.touch(dict(at=thing.at))
        end = time.perf_counter() + wait
        while time.perf_counter() < end:
            L.check()
            time.sleep(.02)

    def sure(self, ref):
        """What one word means: one thing, several that it can be just as well, or none."""
        if not ref.things or ref.weight[0] < .04 or ref.none > .6 * ref.weight[0]:
            return []
        return [t for t, n in zip(ref.things, ref.weight) if n > .45 * ref.weight[0]][:3]

    def plan(self, cmd, got, front):
        if not got or got.used or got.late > LATE or any(idle(r.word, r.rest, any(t.top != front and not t.ours for t in r.things[:1])) for r in got.refs):
            return None
        more = dict(act=cmd.act, verb=cmd.verb, noun=cmd.noun, many=cmd.many, to=None)
        if cmd.many:
            these = self.several(cmd, got) if cmd.act in ("delete", "copy") else []
            return plan if these and self.can(plan := Bag(what=these, **more)) else None
        what = self.sure(got.refs[0])
        if cmd.side:
            beside = self.beyond(what[0], cmd.side) if len(what) == 1 else []
            if cmd.act in ("delete", "close") and any(t.role != "TabItem" and t.label != what[0].label for t in beside):
                return None                     # the button below Delete can be Archive
            what = beside
        if not what or cmd.act == "copy" and len(what) == 1 and not self.text(what[0], cmd.noun) or any(t.role == "Window" and (getattr(it := self.win(t.top, None), "tabs", ()) or str(getattr(it, "app", "")).casefold() in reflex.BROWSERS) for t in what):       # "close this" on a page can be its tab and all of the browser. By its name as well: the window in front is not read here, and a full screen video hides the tabs
            return None
        if cmd.to:
            to = self.sure(got.refs[1])
            if len(to) != 1 or to[0].key == what[0].key:
                return None
            more["to"] = to[0]
        plan = Bag(what=what, **more)
        return plan if self.can(plan) else None

    def can(self, plan):
        """Is there a way to do this without a model?"""
        one, to, file = plan.what[0], plan.to, plan.what[0].role == "File"
        need = "system" if plan.act == "copy" or file and plan.act != "put" else None if one.ours else "strokes" if plan.act == "put" or plan.act == "open" and one.role in ROWS else "bulk" if plan.act == "delete" and plan.many else None
        if need and need not in self.host.addons:
            return False                        # he switched that part off
        if file and plan.act == "open" and plan.verb != "open" and one.id is None:
            return False                        # "select this" does not open it, and there is nothing to click
        if plan.act == "put":
            return bool(one.ours or one.role == "File" and to.role == "File" and to.path != one.path or one.role != "File" != to.role and (to.role == "Edit" and to.id is not None or to.top == one.top))
        return True

    def several(self, cmd, got):
        """The things he pointed at one after the other, or drew a line around, while he spoke of several."""
        first, ref, L = min(x[1] for x in matched(cmd.said, list(self.trail.words)).values()), got.refs[0], self.host.terppilot
        end = time.perf_counter() + (1.2 if time.perf_counter() - ref.span[1] < 1.5 else 0)
        while True:
            path, spots, stops, order, now = list(self.trail.path), list(self.trail.spots), [], {}, time.perf_counter()
            for s, n in zip(spots, spots[1:] + [(now,)]):
                key = None if speed(path, s[0] + .02) > SLOW else (s[3].top, s[3].leaf and s[3].leaf.key, tuple(s[3].ours))
                if stops and stops[-1][0] == key:
                    stops[-1][3] = n[0]
                else:
                    stops.append([key, s, s[0], n[0]])
            for key, s, came, went in stops:
                if key and went > ref.span[0]:          # what it was on before "these" is none of them. One he came to as he began to speak is, or one where he stays for a while after that word
                    # A return trip cannot turn two flybys into one deliberate stop.
                    stayed = went - (came if came >= first - .4 else ref.span[0] + .15)
                    if stayed >= STAYS:
                        order.setdefault(key, s)
            things, done = {}, bool(stops and stops[-1][0]) and now - stops[-1][2] >= RESTS
            for s in order.values():
                for t in self.meant(s, cmd.act, cmd, None)[:1]:
                    things.setdefault(t.key, t)
            if cmd.n and len(things) >= cmd.n and done or time.perf_counter() > end:
                break
            L.check()                           # his words are done sooner than his hand
            time.sleep(.05)
        round_ = loop(path, (first, max(ref.span[1], spots[-1][0])))
        if round_ and len(things) != cmd.n:
            top = collections.Counter(s[3].top for s in spots if s[0] >= first - .4).most_common(1)[0][0]
            it = self.win(top, None)
            for r in self.rows(it) if it else ():
                a, b, x, y = box_of(r)
                if r.get("el") and len(things) < 40 and inside(round_, (a + x) / 2, (b + y) / 2):
                    for t in self.fits(element(r["el"]), it, (a + x) / 2, (b + y) / 2, cmd.act, cmd.noun)[:1]:
                        t.top, t.point = top, ((a + x) / 2, (b + y) / 2)
                        things.setdefault(t.key, t)
        out = list(things.values())
        if cmd.n and len(out) == cmd.n and not done:
            return []                           # still on its way: one more may come, and then the first was none of them
        kinds = {"ours" if t.ours else t.role if t.role == "File" else cmd.act == "delete" and t.top for t in out}       # one Delete works in one window, and a file is not deleted like a line
        return out if len(kinds) == 1 and (len(out) == cmd.n or not cmd.n and len(out) > 1) else []

    def beyond(self, one, side):
        """"The one below this": the nearest of the same kind on that side. "Next to" can be on more than one."""
        it = self.win(one.top, None)
        if it is None or one.ours:
            return []
        a, b, x, y = one.at
        out = []
        for r in self.rows(it):
            p, q, s, t = at = box_of(r)
            if r["role"] != one.role or one.role in ("Button", "SplitButton") and r.get("label") != one.label and one.line or holds(at, one.at) or not big(at):
                continue
            level, stands = min(y, t) - max(b, q) > .5 * min(y - b, t - q), min(x, s) - max(a, p) > .3 * min(x - a, s - p)
            way = "left" if level and s <= a + 4 else "right" if level and p >= x - 4 else "above" if stands and t <= b + 4 else "below" if stands and q >= y - 4 else ""
            want = "left" if "left" in side else "right" if "right" in side else "above" if side in ("above", "over", "on top of") else "below" if side in ("below", "under", "underneath", "beneath") else way
            if way and way == want:
                out.append((max(p - x, a - s, q - y, b - t), r))
        out.sort(key=lambda z: z[0])
        fits = []
        for far, r in out[:4]:
            if far <= out[0][0] * 1.6 + 12:
                fits.append(self.row(r, self.line(it, r["id"]) if one.line else ""))
                fits[-1].top, fits[-1].point = one.top, ((box_of(r)[0] + box_of(r)[2]) / 2, (box_of(r)[1] + box_of(r)[3]) / 2)
        return fits[:3]

    # ---- which one? -------------------------------------------------------------------------
    @staticmethod
    def kind(t):
        """What one calls such a thing."""
        if t.role == "Text" and t.el:
            try:
                return "heading" if 80051 <= (t.el.el.GetCurrentPropertyValue(30173) or 0) <= 80059 else "text"
            except (page.comtypes.COMError, ValueError):
                pass
        return CALLED.get(t.role, t.role.lower() or "thing")

    def ask(self, plan, window):
        """The question which of two or three he means. His answer picks one, and only the next thing he says is an answer."""
        kinds, names = [self.kind(t) for t in plan.what], [short(t.line or t.label, 50) for t in plan.what]
        if len(set(kinds)) < len(kinds) and len(set(names)) < len(names):
            raise Trouble("two things there have the same name, so I left them alone")
        for t in plan.what + [plan.to] * bool(plan.to):         # for now(), once he has answered
            t.twins = len(self.twins(t, it)) if not t.el and t.id is not None and (it := self.win(t.top, window)) else 0
        says = [f"the {k}" for k in kinds] if len(set(kinds)) == len(kinds) else [f'"{n}"' for n in names]
        self.question = Bag(plan=plan, until=time.perf_counter() + 30, says=[set(bare(f"{k} {n}")) for k, n in zip(kinds, names)])
        text = ", ".join(says[:-1]) + " or " + says[-1] + "?"
        return text[:1].upper() + text[1:]

    def answer(self, text):
        said = set(bare(text)) - {"the", "a", "one", "i", "mean", "meant", "please", "that's", "it's", "no", "this", "that"}
        q = self.question
        if not said or time.perf_counter() > q.until:
            return None
        place = {"first": 0, "second": 1, "third": 2, "last": len(q.says) - 1, **({"former": 0, "latter": 1} if len(q.says) == 2 else {})}
        hits = [place[x] for x in said if x in place] if len(said) == 1 and said & place.keys() else [n for n, s in enumerate(q.says) if said <= s]
        return Bag(**{**vars(q.plan), "what": [q.plan.what[hits[0]]]}) if len(hits) == 1 and hits[0] < len(q.says) else None

    # ---- doing it ---------------------------------------------------------------------------
    def text(self, t, noun=""):
        """What "copy this" takes of a thing. A picture has none."""
        if t.secret:
            raise Trouble("that is a password box, so I do not read it")
        if t.role == "File":
            return t.path
        if t.ours:
            return t.ours["words"]
        el = t.el and t.el.el
        if t.role in ("Edit", "ComboBox"):
            return t.el.value or page.written(el) if t.el else ""
        if noun == "link" or t.role == "Image":
            return t.el.value if t.el and t.role == "Hyperlink" else ""
        try:                                    # a bold word in the middle is a thing of its own to Windows, and he means all of it
            U = page.U
            up = next((a for a in above(t.el, 30) if a.role == "Document"), None) if t.role == "Text" or noun in UNITS else None
            text = up and up.el.GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern)
            if text:
                part = text.RangeFromPoint(w.POINT(*map(int, t.point))) if noun in UNITS else text.RangeFromChild(el)
                part.ExpandToEnclosingUnit(UNITS.get(noun, PARAGRAPH))
                got = page.clean(part.GetText(20000))
                if got and (noun in UNITS or t.label.casefold() in got.casefold()):
                    return got
        except (page.comtypes.COMError, ValueError, AttributeError):
            pass
        return t.label

    def serve(self, step, window):
        plan, self.todo = self.todo, None
        if not isinstance(step, Sure) or not plan:
            raise Trouble("only his own words and his own mouse do this")
        if plan.act == "changed":
            return "That control changed. Could you point again?"
        if plan.act == "beneath":
            return self.beneath(plan)
        L, one = self.host.terppilot, plan.what[0]
        if len(plan.what) > 1 and not plan.many:
            return self.ask(plan, window)
        it = self.win(one.top, window) or window
        name = f'"{short(one.line or one.label or one.role)}"'
        if plan.act == "copy":
            return self.copy(plan, one, it)
        if plan.act in ("bigger", "smaller") or one.ours:
            return self.redraw(plan, one)
        if plan.act == "put":
            return self.put(plan, one, it, name)
        if one.role == "File":
            self.show(one, .3)
            system = self.host.system
            system.found = [t.path for t in plan.what]
            return system.do_file(dict(n=list(range(1, len(plan.what) + 1)), how=plan.act), it) or f"{dict(open='Opened', delete='Deleted')[plan.act]} {name if len(plan.what) == 1 else f'{len(plan.what)} files'}."
        if plan.act == "close":
            self.show(one, .3)
            if one.role == "Window":
                L.serve(dict(do="pc", act="close"), it)
            else:
                L.act(dict(do="click", id=one.id), it)
            return f"Closed {name}." if one.role != "Window" else None
        if plan.act == "open":
            self.show(one, .3)
            if self.twice(one, it):
                self.host.owner("drag").serve(dict(do="drag", act="double", at=one.id), it)
            else:
                L.act(dict(do="click", id=one.id), it)
            return f"Opened {name}."
        return self.delete(plan, one, it, name)

    def allowed(self, top):
        """Not one of our own windows."""
        pid = w.DWORD()
        u.GetWindowThreadProcessId(w.HWND(top), c.byref(pid))
        return self.host.desktop.allowed(pid.value)

    def beneath(self, plan):
        """The words under his mouse, copied or read out."""
        if not plan.at:
            raise Trouble("I cannot tell where your mouse is")
        got, file = undermouse.words(self, *map(int, plan.at), plan.unit)
        if file and not plan.read:
            return self.copy(Bag(what=[file], noun=""), file, None)
        got = got or file.label
        if plan.read and not self.host.live:        # typed, and no voice is there: it stands in the bar, and in no log
            self.host.private()
            return got
        if plan.read:
            self.host.quote(got, secret=True)
            return "Read out what is under your mouse."
        self.host.system.copied(got)
        return f"Copied {undermouse.brief(got)}."

    def copy(self, plan, one, it):
        got = [self.text(t, plan.noun) for t in plan.what]
        self.show(one)
        if one.role == "File":
            self.host.system.clip.files(got)
        elif not all(x.strip() for x in got):
            raise Trouble("there are no words in that to copy")
        else:
            self.host.system.copied("\n".join(got))
        return f"Copied {short(got[0]) if len(got) == 1 and one.role != 'File' else one.label if len(got) == 1 else f'{len(got)} of them'}."

    def delete(self, plan, one, it, name):
        """Through the Delete of that line, so what always needs his yes needs it here."""
        if len(plan.what) > 1:
            return self.host.owner("each").serve(dict(do="each", id=[t.id for t in plan.what]), it)
        self.show(one)
        L, was = self.host.terppilot, it.text
        L.act(dict(do="click", id=one.id), it)
        end = time.perf_counter() + 1.5
        while time.perf_counter() < end and it.read().text == was:
            L.check()
            time.sleep(.05)
        return f"I pressed {one.label} for {name}" + (", and it is gone." if one.line and one.line not in " ".join(it.text.split()) else ", but nothing changed yet." if it.text == was else ". Something else came up, so have a look.")

    def put(self, plan, one, it, name):
        to, L = plan.to, self.host.terppilot
        if one.role != "File" and to.role != "Edit":
            for t in (one, to):
                if not t.el and t.id is not None:
                    t.twins = len(self.twins(t, it))
        self.show(one, .3)
        self.show(to, .25)
        where = f'"{short(to.label)}"' if to.label else "there"
        if one.role == "File":
            self.host.owner("drag").filed([one.path], to.path, True)
            return f"{name} is in {where} now."
        if to.role == "Edit":
            text, there = self.text(one), self.win(to.top, it)
            if not text.strip():
                raise Trouble("there are no words in that to put anywhere")
            there.read()
            if self.read:
                self.read.rows.pop(id(there), None)       # while the outline was up, another box may have taken its number
            to = self.now(to, there)
            L.act(dict(do="set", id=to.id, value=text, **(dict(add=True) if (there.rows.get(to.id) or {}).get("value") else {})), there)
            return f"Put {short(text)} into {where}."
        # The two outlines leave time for the list to move. Resolve both
        # controls again before turning the points into a stroke.
        if it.at["window_id"] != one.top or to.top != one.top:
            raise Trouble("the window changed before I could drag that")
        self.rows(it, force=True)
        one, to = self.now(one, it), self.now(to, it)
        L.check()
        r = w.RECT()
        c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(one.top), 9, c.byref(r), 16)
        on = lambda p, a, b: min(max(p, a + min(6, (b - a) / 3)), b - min(6, (b - a) / 3))        # beside it still means it, but it has to be taken where it is

        def part(t):
            x0, y0, x1, y1 = t.at
            return [1000 * (on(t.point[0], x0, x1) - r.left) / (r.right - r.left), 1000 * (on(t.point[1], y0, y1) - r.top) / (r.bottom - r.top)]
        self.host.owner("drag").serve({"do": "drag", "from": part(one), "to": part(to)}, it)
        there = self.lies(one, to, it)
        L.check()
        if there:
            return f"I dragged {name} to {where}."
        return f"I tried to drag {name}, but I can't confirm it reached {where}."

    def lies(self, one, to, it):
        """Is it where he wanted it? A page often makes it anew when it is dropped, so it is looked for by name."""
        end, name, mid = time.perf_counter() + .8, one.label or one.line, lambda at: ((at[0] + at[2]) / 2, (at[1] + at[3]) / 2)
        if not name:
            return False
        while True:
            rows = self.rows(it, force=True)
            # A point is still a point. A named target must still be there,
            # and its old coordinates are no evidence once it has moved.
            try:
                box = self.now(to, it)
            except Trouble:
                return False
            rows = [r for r in rows if r["role"] == one.role and (r.get("label") or "") == name]
            if len(rows) == 1:
                at = mid(box_of(rows[0]))
                if math.dist(mid(one.at), at) > 3 and away(box.at, *at) < (30 if box.role == "Place" else 8):
                    return True
            if time.perf_counter() > end:
                return False
            self.host.terppilot.check()
            time.sleep(.05)

    def redraw(self, plan, one):
        """Our own drawings: gone, somewhere else, or of another size."""
        draw = self.host.addons["draw"]
        with draw.lock:
            return self.change_drawing(draw, plan, one)

    def change_drawing(self, draw, plan, one):
        m, all_, gone = one.ours, [t.ours for t in plan.what], plan.act in ("delete", "close")
        screens = {s["id"]: s for s in draw.screens()}
        if any(x["screen"] not in screens or not any(x is item for item in draw.made) for x in all_):
            raise Trouble("that drawing is gone already")
        # Keep both the original dimensions and the live screen object that follows a monitor through a renumbering.
        olds = [(dict(x), dict(screens[x["screen"]]), screens[x["screen"]]) for x in all_]

        def show(x, old):
            if old is not None and x["screen"] != old:
                self.host.push(t="draw", op="gone", screen=old, ids=[x["id"]])
            if x["screen"] != old:
                self.host.shell("show-overlay", screen=x["screen"])
            draw.shows(x)

        def again():
            with draw.lock:
                draw.screens()
                if not gone and any(not any(x is item for item in draw.made) for x in all_):
                    raise undo.Gone("That drawing is gone already.")
                for x, (was, before, now) in zip(all_, olds):
                    old = None if gone else x["screen"]
                    x.clear()
                    x.update(was)
                    draw.fit([x], before, now)
                    if gone:
                        draw.made.append(x)
                    show(x, old)
                if gone:
                    draw.tell()
        if gone:
            draw.drop(all_)
        else:
            x0, y0, x1, y1 = scene.box_of_all(m["parts"])
            k = dict(bigger=1.3, smaller=1 / 1.3).get(plan.act, 1)
            old = m["screen"]
            if plan.act == "put":
                src = screens[old]
                to = draw.over([plan.to.point * 2])
                if not to:
                    raise Trouble("that place is not on a screen any more")
                # Mouse positions are on the desktop, drawings start at the corner of their own screen.
                dx, dy = (plan.to.point[i] - one.point[i] + src[a] - to[a] for i, a in enumerate(("x", "y")))
                m["screen"] = to["id"]
            else:
                dx, dy = (x0 + x1) / 2 * (1 - k), (y0 + y1) / 2 * (1 - k)
            m.update(parts=[scene.moved(p, k, dx, dy) for p in m["parts"]], glue=None if plan.act == "put" else m["glue"])
            show(m, old)
        undo.note(self.host, "drawing", "Put my drawing back as it was.", again)
        return ("Took it away." if len(all_) == 1 else f"Took {len(all_)} of them away.") if gone else dict(put="Moved it.", bigger="It is bigger now.", smaller="It is smaller now.")[plan.act]

    # ---- for the brain ------------------------------------------------------------------------
    def tell(self, goal, window):
        """What his mouse was on with each word that points, as lines for the brain. None: it was not watched while he said this."""
        got = self.look(goal, window)
        if not got or got.late > GONE:
            return None
        out = []
        for ref in got.refs:
            some = self.sure(ref) or ref.things[:1]
            named = bool(some and some[0].role != "Place")
            some = some if named else self.lost(ref, window)
            if not some:
                out.append(f'When he said "{ref.word}" his mouse was on nothing that has a name.')
                continue
            it = self.win(some[0].top, window)
            says = " or just as well on ".join(self.name(t, self.win(t.top, window), window is not None and t.top == window.at["window_id"]) for t in some)
            kind = native.kind(some[0].top)
            there = "" if window is not None and some[0].top == window.at["window_id"] else " on his desktop" if kind in DESK else "" if it is None else f" in another window, {short(it.title or it.app)!r}"
            out.append(f'When he said "{ref.word}" his mouse was on {says}{there}.' + (" Which file on the disk that is, is not certain: another one can have the same name." if not named and kind in FOLDERS | DESK and some[0].role in ("ListItem", "DataItem") else "") + (" Ask which one, if it matters." if len(some) > 1 else "") +
                       (f" It had not moved for {ref.rest:.0f} s, so he may mean something else." if idle(ref.word, ref.rest) else " It may have been lying there since before he called, so he may mean the window in front." if there and ref.rest is None else ""))
            if len(some) == 1 and not idle(ref.word, ref.rest):
                self.host.terppilot.touch(dict(at=some[0].at))
        return out

    def lost(self, ref, window):
        """What his mouse was on all the same, when that is nothing his words can be done with here: then the brain at least hears its name."""
        leaf = ref.on and fresh(ref.on[3].leaf)
        if not leaf:
            return []
        one = next((a for a in above(leaf, 6) if a.name and a.role in ROWS | {"TabItem"}), leaf) if leaf.role in SPACE | {"Text", "Edit", "Image"} else leaf
        if one.role in SPACE or not (one.name or one.value):
            return []
        return [Bag(**{**vars(self.thing(one, self.win(ref.on[3].top, window))), "top": ref.on[3].top, "point": ref.on[1:3]})]

    def name(self, t, it, here):
        """here: is it in the window the brain works in? A number of another one would press something else there."""
        id = t.id if here and t.id is not None and it is not None and t.id in it.rows else None
        return ("" if id is None else f"[{id}] ") + f'{self.kind(t) if t.role == "Text" else t.role} "{short(t.label or (t.el.value if t.el else ""), 160)}"' + (f' of "{t.line}"' if t.line else "")


def frame(it):
    r = w.RECT()
    u.GetWindowRect(w.HWND(it.at["window_id"]), c.byref(r))
    return r.left, r.top, r.right, r.bottom
