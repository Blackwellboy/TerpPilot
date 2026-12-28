"""Keeps the score of a game. This is the example for a conversation that goes on over many short sentences:

- while a game is on, quick() knows the sentences that come again and again, so none of them waits for a model. While none is on it knows nothing at all
- each change is told back with the new score, because that is how somebody at the table notices a wrong one. "Take that point back" and "no, that was Alex" put it right
- what is not clear is asked, and nothing is counted until then. The answer is only a name, and quick() knows it as long as the question is open
- the game is one small file, so a restart does not lose it. After some hours it sleeps, and only "go on with that game" wakes it
"""
import json
import re
import threading
import time
import unicodedata

from . import names

FRESH = 4 * 3600        # so long after its last word a game is still on, also after a restart. Later it sleeps: nobody wants last week's game to take their sentences
LEFT = 20 * 60          # so long after its last word a call stays open for it, see there()
JUST = 120              # so long "undo" alone can only mean the last point, and "no, that was Alex" too
ASKED = 60              # so long a name alone is the answer to a question
MOST, BACK, BIG = 12, 50, 1_000_000             # players, changes that can be taken back, points

# ---- what is said -------------------------------------------------------------
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
SMALL = {w: n for n, w in enumerate(ONES)} | {f"{t} {ONES[k]}" if k else t: 10 * n + k for n, t in enumerate(TENS, 2) for k in range(10)}
NUMBERS = SMALL | {f"{h} hundred{a}{w}": 100 * k + n for h, k in [("a", 1), *((ONES[k], k) for k in range(1, 10))] for w, n in [("", 0), *list(SMALL.items())[1:]] for a in ([" ", " and "] if w else [""])}        # all of them, so nothing is worked out wrongly: "five six" is not in it
N = rf"(?:another )?(?P<n>\d{{1,6}}|(?:a )?(?:{'|'.join([*ONES, *TENS, 'hundred'])})(?: (?:and )?(?:{'|'.join([*ONES, *TENS, 'hundred'])}))*)(?: more)?"
WHO = r"(?P<who>[^\W_][\w']*(?: [\w']+){0,2}?)"
SOME = rf"(?:(?:a|another|one more|the) point|{N}(?: points?)?)"
FRONT = re.compile(r"^(?:(?:hey|ok|okay|alright|right|and|now|so|then|please|terp ?pilot|terp|oh|yes|yeah|well|um|uh|just) )+")
ORDER = re.compile(r"^(?:can|could|would|will) you (?:please )?")
END = re.compile(r"(?: (?:please|now|too|as well|again|thanks|thank you|terp))+$")
AGAINST = re.compile(r"^(?:(?:no|nope|wait|sorry|oops|actually) )+")
IS = r"(?:'s| is)"
OWN = rf"(?:{WHO}'s|(?P<own>my|our|their))"
RULES = [(act, more, re.compile(p)) for act, more, *some in (          # more: words of the step besides who and n
    ("add", {}, rf"(?:give |add )?(?:point|{SOME}) (?:for|to|goes to|go to) {WHO}", rf"give {WHO} {SOME}", rf"{WHO} (?:gets?|got|scores?|scored|makes?|made|plus) {SOME}", rf"{WHO} (?:scores|scored)"),
    ("add", dict(minus=True), rf"minus (?:a point|{N}(?: points?)?) (?:for|from) {WHO}", rf"(?:take |deduct |subtract |remove )?{SOME} (?:off|off for|away from) {WHO}", rf"(?:take|deduct|subtract|remove) {SOME} from {WHO}",
     rf"{WHO} (?:loses?|lost|minus) {SOME}"),
    ("set", {}, rf"(?:set|put) {WHO} (?:to|at) {N}(?: points?)?", rf"{WHO} should (?:have|be at|be on) {N}(?: points?)?"),
    ("show", {}, rf"(?:what{IS} |tell me |say |read (?:out )?)the scores?", rf"who{IS} (?:winning|leading|ahead|in the lead)", rf"what{IS} {OWN} score", rf"how many (?:points )?(?:does|do) {WHO} have"),
    ("sort", {}, r"(?:sort|rank) (?:them|us|the (?:scores?|players))"),
    ("turn", {}, r"whose (?:turn|go)(?: is it)?", rf"who{IS} (?:next|up|turn is it)", rf"(?:it{IS} )?{OWN} (?:turn|go)", rf"{WHO} (?:starts|begins|goes first|goes next|is next|is up)"),
    ("next", {}, r"next (?:player|turn)"),
    ("rules", {}, *(rf"{to}(?:(?: and)?(?: (?:you have to )?win)? by (?P<by>\d|{'|'.join(ONES[1:10])}))?" for to in
                    (rf"(?:the )?first (?:one )?to {N}(?: points?)?(?: wins)?", rf"(?:we |we're |we are )?play(?:ing)? (?:up )?to {N}(?: points?)?"))),
    ("rules", dict(low=True), r"(?:the )?lowest (?:score |one )?wins"), ("rules", dict(low=False), r"(?:the )?highest (?:score |one )?wins"),
    ("again", {}, r"(?:a )?new game (?:with the )?same players|rematch"),
    ("end", {}, r"stop (?:keeping|counting) (?:the )?(?:score|points)")) for p in some]
UNDO = re.compile(r"undo (?:the|that) (?:last )?(?:points?|score)|take (?:that|the|the last|that last) points? back|take back (?:that|the|the last|that last) points?|undo (?:the|that) new game")
# These are said about anything. TerpPilot's own undo has "undo" and "undo that" first, for as long as something stands on its list, and takes back what was done last,
# here or elsewhere, see way_back. So what is told here always names the words that surely mean the game: "take that point back", "undo the new game"
BARE = re.compile(r"undo(?: (?:that|it|the last one))?|take (?:that|it) back|scratch that")
INSTEAD = [re.compile(p) for p in (rf"(?:(?:that|it) was |(?:that|it){IS} |i (?:meant|said) )(?:for )?{WHO}", rf"for {WHO}", rf"{WHO} not \w+")]
SURELY = re.compile(rf"(?:(?:that|it) was |i (?:meant|said) )(?:for )?{WHO}")            # without a "no" in front only this, and only with a name exactly as it is: "it's time" is not about Tim, nor "it's done" about Don
ANSWER = re.compile(rf"(?:(?:it was|that was|it{IS}|i (?:said|meant)) )?(?:for |to )?(?:the (?P<nth>first|second|third|last)(?: one)?|{WHO})")
ENDS = re.compile(rf"(?:\d|\b(?:{'|'.join([*ONES, *TENS, 'hundred'])}|scored?s?))$")
NTH = dict(first=0, second=1, third=2, last=-1)


def number(text):
    return int(text) if text.isdecimal() else NUMBERS.get(text)


def spoken(n):
    return f"minus {-n}" if n < 0 else str(n)


def many(n):
    return "a point" if n == 1 else f"{n} points"


def listed(some, last="and"):
    return some[0] if len(some) == 1 else ", ".join(some[:-1]) + f" {last} {some[-1]}"


def whole(x, what, low, high):
    """A number of the planner's. It may write "11" or 11.0, and half points are nothing this can add up."""
    try:
        n = float(x)
    except (TypeError, ValueError):
        raise RuntimeError(f"I need {what} as a number") from None
    if n != n or not low <= n <= high or n != int(n):
        raise RuntimeError(f"{what} has to be a whole number from {low} to {high}")
    return int(n)


# ---- one game: {scores: {name: points}, to, by, low, turn, on} ---------------
def ranked(g):
    return sorted(g["scores"], key=lambda p: g["scores"][p], reverse=not g["low"])


def winner(g):
    """Who has won, or "". With "lowest wins" the game ends in the same way, when somebody gets there."""
    if not g["to"] or max(g["scores"].values()) < g["to"]:
        return ""
    first, *rest = ranked(g)
    return first if not rest or abs(g["scores"][first] - g["scores"][rest[0]]) >= g["by"] else ""


def line(g):
    return ", ".join(f"{p} {spoken(n)}" for p, n in g["scores"].items())


def rules(g):
    said = [f"first to {g['to']} wins" + (f", by {g['by']}" if g["by"] > 1 else "")] if g["to"] and not g["low"] else [f"it ends at {g['to']}"] if g["to"] else []
    said += ["the lowest score wins"] if g["low"] else []
    return f" {listed(said).capitalize()}." if said else ""


def sound(g):
    """Is this a game as it was written down? A file can be damaged, or somebody has been in it."""
    is_int = lambda x: isinstance(x, int) and not isinstance(x, bool) and abs(x) <= BIG
    return (isinstance(g, dict) and isinstance(g.get("scores"), dict) and 0 < len(g["scores"]) <= MOST and all(names.clean(p) == p and is_int(n) for p, n in g["scores"].items())
            and is_int(g.get("to")) and is_int(g.get("by")) and isinstance(g.get("low"), bool) and isinstance(g.get("on"), bool) and (g.get("turn") == "" or g.get("turn") in g["scores"]))


class Addon:
    DO, WHOLE = {"score"}, True         # the words as they were said: without its marks "-5 for Sam" is five for Sam, and 2.5 is 2 5
    PROMPT = """
    You keep the score of a game that people play, at a table for one, when the user asks for it:
    {"do":"score","act":"start","players":["Sam","Alex"],"to":11,"by":2}     "to", "by" and "low":true (the lowest wins) only when the user says so. The user is "me"
    {"do":"score","act":"add","who":"Sam","n":5}     n below zero takes points off. One step for each player
    {"do":"score","act":"set","who":"Sam","n":12}
    {"do":"score","act":"show"}     what the score is, also of the last game
    "act" is also undo (the last change), instead (the last points were for "who"), sort, turn (whose it is, or with "who" it is theirs), next, rules (to, by, low), again (new game, same players), join and leave (who), rename (who, to), resume (go on with an old game), end.
    Hand in a name as it was heard, never the nearest player: score asks when it is not clear. It tells the result itself, so end with done. It only adds up: say that it cannot count down as in darts from 501, nor tell who serves. Not for a sports result, a video game or numbers in a window.
    """

    def __init__(self, host):
        self.host, self.lock = host, threading.RLock()
        self.file = host.data / "game.json"
        self.g, self.before, self.at, self.lost = None, [], 0.0, False         # before: what can be taken back, as {what, was, add}; at: its last word, by the clock on the wall; lost: there was a game and it cannot be read
        self.heard = self.changed = float("-inf")       # the last word and the last change since the program started
        self.undone = False                             # the last change took something back, so "that was Alex" is not about the points before it
        self.open = None                                # the question that waits for a name: {step, names, since, n}
        self.marks, self.did, self.old = 0, None, None  # old: the game before the last step. each change has a number; did: the one that the last step made
        self.load()

    # ---- the file -------------------------------------------------------------
    def load(self):
        try:
            d = json.loads(self.file.read_text("utf-8"))
            if not sound(d["now"]) or not isinstance(d["at"], (int, float)):
                raise ValueError
            self.g, self.at = d["now"], float(d["at"])
            self.before = [dict(b, mark=0) for b in d["before"][-BACK:] if isinstance(b.get("what"), str) and sound(b["was"]) and (b.get("add") is None or b["add"][0] in b["was"]["scores"] and isinstance(b["add"][1], int))]
        except FileNotFoundError:
            pass
        except (OSError, ValueError, LookupError, TypeError, AttributeError, RecursionError):
            self.lost = self.g is None          # only the way back is damaged: then the score itself still counts

    def save(self):
        """Written beside it and then put in its place, so a program that is cut off leaves the old one whole. Gives what to add when it did not work."""
        try:
            new = self.file.with_suffix(".new")
            new.write_text(json.dumps(dict(now=self.g, before=self.before, at=self.at), ensure_ascii=False), "utf-8")
            new.replace(self.file)
            return ""
        except OSError:
            return " I could not write that down, so it is gone when I am closed."

    # ---- is there a game --------------------------------------------------------
    def fresh(self):
        return self.g is not None and abs(time.time() - self.at) < FRESH

    def on(self):
        return self.fresh() and self.g["on"]

    def there(self):
        """There is somebody here who talks to it now and then, for as long as they play. Without this a call ends after three minutes without a word,
        and most games have longer pauses than that: the point after it would be said to nobody.
        It has a price: the microphone stays open in a room full of people. So only from a word about the game on, for twenty minutes, and not
        when it is won or ended, or when a game was only found again at the start. The user is told so when a game begins."""
        return self.on() and not winner(self.g) and time.monotonic() - self.heard < LEFT

    # No stop() and no busy(): "stop" is said to what happens on the PC, and must not end a game that was played for an hour. "Stop keeping score" ends it.

    def none(self):
        """Why nothing was counted."""
        if self.g is None:
            return "the last game cannot be read any more, and none is on" if self.lost else "no game is on. Say who plays, and I keep the score"
        return f"no game is on, so I counted nothing. The last one was {line(self.g)}. Say \"go on with that game\", or who plays now"

    # ---- one sentence -----------------------------------------------------------
    def quick(self, text, window):
        if not self.on() or len(text) > 200:               # somebody who dictates a letter: no score takes so many words, and this is asked again with each new one
            return None
        said = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", unicodedata.normalize("NFC", text).casefold().replace("\u2019", "'"))
        said = re.sub(r"(?<![\w.])([-\u2212\u2013+]) ?(?=\d)", lambda m: " plus " if m[1] == "+" else " minus ", said)
        said = " ".join(re.sub(r"[^\w'.?]|\.(?!\d)|(?<!\d)\.", " ", said).split())
        asks, said = "?" in said, " ".join(said.replace("?", " ").split())
        said = END.sub("", FRONT.sub("", said))
        polite = ORDER.sub("", said)
        asks, said = asks and polite == said, polite            # "can you give Sam a point?" asks for it, "Sam got 5?" does not
        no = AGAINST.sub("", said)
        opened, before = self.open, self.before             # another thread may be counting just now
        if opened and time.monotonic() - opened["since"] < ASKED and (m := ANSWER.fullmatch(no)):
            if m["nth"]:
                n = NTH[m["nth"]]
                if n < len(opened["names"]):
                    return dict(do="score", act="answer", who=opened["names"][n])
            elif any(names.who(m["who"], self.g["scores"])):
                return dict(do="score", act="answer", who=m["who"])
        just = time.monotonic() - self.changed < JUST
        if before and (UNDO.fullmatch(no) or just and BARE.fullmatch(no)):
            return dict(do="score", act="undo")
        if just and before and before[-1].get("add") and not self.undone and not asks and (m := next(filter(None, (p.fullmatch(no) for p in (INSTEAD if no != said else [SURELY]))), None)):
            sure, near = names.who(m["who"], self.g["scores"])
            return dict(do="score", act="instead", who=m["who"]) if (sure or near if no != said else sure and names.flat(m["who"]) in (names.flat(sure), *names.MINE)) else None
        if no != said:
            return None                 # "No, a point for Sam" can take the last one back or not. That is for the planner
        for act, more, rule in RULES:
            if (m := rule.fullmatch(said)) and (step := self.step(act, dict(more), m.groupdict(), asks, said)):
                return step
        return None

    def step(self, act, step, got, asks, said):
        """The step for a rule that fits, or None: the number is none, nobody has a name like that, or it was only a question."""
        n, who = got.get("n"), got.get("who") or got.get("own")
        if asks and act not in ("show", "turn", "sort"):
            return None
        if who:
            sure, near = names.who(who, self.g["scores"])
            if who == "you" or not sure and not near:
                return None             # "a point for trying", and "you" is not the user when the user says it
            step["who"] = sure or who
        if n:
            if (n := number(n)) is None:
                return None
        minus = step.pop("minus", False)
        if act == "add":
            if n == 0:
                return None
            step["n"] = (n or 1) * (-1 if minus else 1)
        elif act == "set":
            step["n"] = n
        elif act == "rules" and n is not None:
            step |= dict(to=n) | (dict(by=number(got["by"])) if got.get("by") else {})
        # "more" keeps the listening side waiting for a moment: "Alex gets twenty" may go on with "five", and "first to eleven" with "by two"
        longer = who and said.endswith(who) and any(names.flat(p).startswith(names.flat(who) + " ") for p in self.g["scores"])           # "Mary", and Mary Ann plays
        return dict(step, do="score", act=act) | (dict(more=True) if longer or act == "rules" and not got.get("by") or act in ("add", "set") and ENDS.search(said) else {})

    # ---- doing it -----------------------------------------------------------------
    def serve(self, step, window):
        act = str(step.get("act") or "show").casefold()
        with self.lock:
            asked, self.open, self.did, self.old = self.open, None, None, self.g              # whatever comes now, an old question is over
            if act == "undo" and not step.get("mark") and asked and time.monotonic() - asked["since"] < ASKED:           # it is meant for what was just said, and not for the point before it
                return f"That was not counted, so there is nothing to take back. {self.after()}"
            if act == "answer":
                if not asked:
                    raise RuntimeError("I had asked nothing")
                step, act = dict(asked["step"], who=step.get("who"), tries=asked["n"]), asked["step"]["act"]
            do = getattr(self, f"do_{act}", None)
            if do is None or not re.fullmatch("[a-z]+", act):
                raise RuntimeError(f"score cannot {act[:20]}")
            if not self.on() and act not in ("start", "again", "resume", "show", "sort", "undo"):
                raise RuntimeError(self.none())
            told = do(dict(step, act=act))
            if self.on():
                self.heard, self.at = time.monotonic(), time.time()
            return told

    def change(self, what, add=None, **new):
        """The one place where a game becomes another one. what: how it is told when it is taken back. add: (who, n) when these were points."""
        if self.g:
            self.marks = self.did = self.marks + 1
            self.before = [*self.before[-BACK + 1:], dict(mark=self.did, what=what, was=dict(self.g, on=self.on()), add=add)]      # on: taking back a new game must not wake one that slept
        self.g = {**(self.g or {}), **new}
        return self.keep(False)

    def keep(self, undone=True):
        self.undone = undone
        self.at, self.changed, self.lost = time.time(), time.monotonic(), False
        return self.save()

    def player(self, step):
        """The player this step is about. A question instead when that is not clear, and then nothing has changed."""
        said = names.clean(step.get("who") or "") or str(step.get("who") or "")[:24]
        sure, near = names.who(said, self.g["scores"])
        if sure:
            return sure, ""
        some = near if len(near) > 1 or len(self.g["scores"]) > 4 and near else list(self.g["scores"])           # one that is only close is no answer yet: the others are named too, or "somebody else"
        if not near and said:
            raise RuntimeError(f"nobody called {names.clean(said) or 'that'} is playing, so nothing has changed. There are {listed(list(self.g['scores']))}")
        tries = step.get("tries", 0) + 1
        self.open = dict(step={k: v for k, v in step.items() if k not in ("who", "tries", "more")}, names=some, since=time.monotonic(), n=tries)
        self.heard = time.monotonic()
        return "", f"{f'I heard {said}. ' if said else ''}Nothing has changed yet. Who do you mean, {listed(some if len(some) > 1 or len(self.g['scores']) == 1 else [*some, 'somebody else'], 'or')}?" + (' You can also say "the first" or "the last".' if tries > 1 else "")

    def after(self, who="", moved=False):
        """The new score. With many players only the one that changed: nobody listens to eight numbers after each point."""
        g = self.g
        if won := winner(g):
            return f"The game goes to {won}: {line(g)}."
        return (f"{who} {spoken(g['scores'][who])}." if who and len(g["scores"]) > 3 else f"{line(g)}.") + (f" Next: {g['turn']}." if moved else "")

    def turns(self, who):
        """Who comes behind this one, in the order in which the players were named."""
        all_ = list(self.g["scores"])
        return all_[(all_.index(who) + 1) % len(all_)]

    def do_start(self, step):
        said = step.get("players")
        said = [p for p in re.split(r",|\band\b|&", said) if p.strip()] if isinstance(said, str) else said if isinstance(said, list) else []
        if not said:
            raise RuntimeError("say who is playing, such as: keep score for Sam and Alex")
        if len(said) > MOST:
            raise RuntimeError(f"{MOST} players are the most I can keep apart")
        players = []
        for p in said:
            players.append(self.newcomer(p, players))
        g = dict(scores=dict.fromkeys(players, 0), to=0, by=1, low=False, turn="", on=True) | self.ruled(step)
        had = f" The game before was {line(self.g)}, and \"undo the new game\" brings it back." if self.on() and any(self.g["scores"].values()) and not winner(self.g) else ""
        fail = self.change("the new game", **g)
        alike = next((f" {a} and {b} sound alike, so listen to what I say back." for n, a in enumerate(players) for b in players[n + 1:] if names.far(names.flat(a), names.flat(b)) < names.APART), "")
        return f"I keep the score for {listed(players)}.{rules(g)} Between points I stay on the line for up to {LEFT // 60} minutes.{alike}{had}{fail}"

    @staticmethod
    def newcomer(said, players):
        name = names.clean(said)
        if not name:
            letters = " ".join(re.findall(r"[^\W_]+", str(said)))[:30]
            raise RuntimeError(f'"{letters}" is no name I can keep a score for. Say another one')
        if twin := next((p for p in players if names.far(names.flat(p), names.flat(name)) == 0), None):
            raise RuntimeError(f"{twin} and {name} sound the same to me. Give one of them another name")
        return name

    @staticmethod
    def ruled(step):
        new = {}
        if step.get("to") is not None:
            new["to"] = whole(step["to"], "the score to win", 1, BIG)
            new["by"] = whole(step.get("by") or 1, "the lead to win", 1, 100)       # "first to 21" is a new rule, the old lead does not stay with it
        elif step.get("by") is not None:
            new["by"] = whole(step["by"], "the lead to win", 1, 100)
        if isinstance(step.get("low"), bool):
            new["low"] = step["low"]
        return new

    def do_add(self, step):
        n = whole(step.get("n", 1), "the points", -100_000, 100_000)
        self.running()
        who, ask = self.player(dict(step, n=n))
        if ask:
            return ask
        return self.points(who, n)

    def running(self):
        if won := winner(self.g):
            raise RuntimeError(f"this game is won already, by {won}: {line(self.g)}. Say \"new game, same players\", or take the last point back")

    def points(self, who, n, first=""):
        total = self.g["scores"][who] + n
        if n == 0 or abs(total) > BIG:
            raise RuntimeError("that is nothing I can add")
        # Only when somebody has said whose turn it is does it move on, and then it is told each time: in some games a player goes on after a point
        # Not in a game that is won by a lead: that is table tennis or badminton, where a point does not pass the serve on
        turn = self.turns(who) if self.g["turn"] == who and n > 0 and self.g["by"] == 1 else self.g["turn"]
        moved = turn != self.g["turn"]
        fail = self.change(f"{many(n)} for {who}" if n > 0 else f"minus {-n} for {who}", [who, n], scores={**self.g["scores"], who: total}, turn=turn)
        return first + self.after(who, moved) + fail

    def do_set(self, step):
        n = whole(step.get("n"), "the score", -BIG, BIG)
        who, ask = self.player(dict(step, n=n))
        if ask:
            return ask
        fail = self.change(f"the {spoken(n)} for {who}", scores={**self.g["scores"], who: n})
        return self.after(who) + fail

    def do_undo(self, step):
        if not self.fresh():
            raise RuntimeError(self.none())
        if not self.before:
            raise RuntimeError("there is nothing in this game to take back")
        if step.get("mark") and self.before[-1]["mark"] != step["mark"]:
            raise RuntimeError("something else was changed in the game since, so I left it")
        *self.before, last = self.before
        self.g = last["was"]
        fail = self.keep()
        return f"Took back {last['what']}. {self.after()}{fail}"

    def do_instead(self, step):
        """"No, that was Alex": the last points go to somebody else."""
        last = self.before[-1] if self.before else {}
        if not last.get("add") or self.undone:
            raise RuntimeError("the last thing were no points, so I do not know what to move")
        who, ask = self.player(step)
        if ask:
            return ask
        was, n = last["add"]
        if who == was:
            return f"{who} has them already. {self.after()}"
        if abs(last["was"]["scores"][who] + n) > BIG:               # before anything is taken away
            raise RuntimeError("that is nothing I can add")
        *self.before, last = self.before
        self.g = last["was"]
        return self.points(who, n, f"Moved from {was} to {who}. ")

    def do_show(self, step):
        if self.g is None:
            raise RuntimeError(self.none())
        if not self.on():
            return f"No game is on. The last one was {line(self.g)}." + ("" if winner(self.g) else ' Say "go on with that game" to go on.')
        if step.get("who"):
            who, ask = self.player(step)
            return ask or f"{who} {spoken(self.g['scores'][who])}."
        g, best = self.g, ranked(self.g)
        if winner(g):
            return self.after()
        ahead = [p for p in best if g["scores"][p] == g["scores"][best[0]]]
        return f"{line(g)}." + (f" In front: {ahead[0]}." if len(g["scores"]) > 2 and len(ahead) == 1 else "")

    def do_sort(self, step):
        """Best first. Only the telling is sorted: the order in which they were named is the order of the turns."""
        if self.g is None:
            raise RuntimeError(self.none())
        rows = {}
        for p in ranked(self.g):
            rows.setdefault(self.g["scores"][p], []).append(p)
        return ("" if self.on() else "No game is on. The last one: ") + ", ".join(f"{listed(some)} {spoken(n)}" for n, some in rows.items()) + "."

    def do_turn(self, step):
        g = self.g
        if step.get("who"):
            who, ask = self.player(step)
            if ask:
                return ask
            fail = self.change(f"the turn of {who}", turn=who)
            return f"Next: {who}.{fail}"
        if g["by"] > 1:
            return "I only count the points here, and who serves I do not know." + (f" You last told me {g['turn']}." if g["turn"] else "")
        if g["turn"]:
            return f"Next: {g['turn']}."
        last = self.before[-1].get("add") if self.before else None          # nobody has said it, so this is a guess and is told as one
        if last and last[1] > 0 and last[0] in g["scores"] and len(g["scores"]) > 1:
            return f"Nobody told me who began. {last[0]} had the last points, so in your order it would be {self.turns(last[0])}."
        return f"I do not know. Tell me who begins, such as: {next(iter(g['scores']))} starts."

    def do_next(self, step):
        if not self.g["turn"]:
            return self.do_turn({})
        who = self.turns(self.g["turn"])
        fail = self.change("the last turn", turn=who)
        return f"Next: {who}.{fail}"

    def do_rules(self, step):
        new = self.ruled(step)
        if not new:
            raise RuntimeError("say what wins, such as: first to 11, by two")
        fail = self.change("the new rule", **new)
        return (rules(self.g).strip() or "The highest score wins.") + (f" {self.after()}" if any(self.g["scores"].values()) else "") + fail

    def do_again(self, step):
        if self.g is None:
            raise RuntimeError(self.none())
        won = winner(self.g)
        had = f" The game before was {line(self.g)}, and \"undo the new game\" brings it back." if self.on() and not won and any(self.g["scores"].values()) else ""
        fail = self.change("the new game", scores=dict.fromkeys(self.g["scores"], 0), turn="", on=True)
        return f"New game: {listed(list(self.g['scores']))}, all at zero.{rules(self.g)}{had}{fail}"

    def do_join(self, step):
        if len(self.g["scores"]) >= MOST:
            raise RuntimeError(f"{MOST} players are the most I can keep apart")
        who = self.newcomer(step.get("who") or "", self.g["scores"])
        fail = self.change(f"{who} joining", scores={**self.g["scores"], who: 0})
        return f"{line(self.g)}.{fail}"

    def do_leave(self, step):
        who, ask = self.player(step)
        if ask:
            return ask
        if len(self.g["scores"]) == 1:
            raise RuntimeError(f"{who} is the only one who plays")
        fail = self.change(f"{who} leaving", scores={p: n for p, n in self.g["scores"].items() if p != who}, turn=self.turns(who) if self.g["turn"] == who else self.g["turn"])
        return f"Without {who}: {self.after()}{fail}"

    def do_rename(self, step):
        who, ask = self.player(step)
        if ask:
            return ask
        new = self.newcomer(step.get("to") or "", [p for p in self.g["scores"] if p != who])
        fail = self.change(f"the new name of {who}", scores={new if p == who else p: n for p, n in self.g["scores"].items()}, turn=new if self.g["turn"] == who else self.g["turn"])
        return f"{line(self.g)}.{fail}"

    def do_end(self, step):
        fail = self.change("the end of the game", on=False)
        best = [p for p in ranked(self.g) if self.g["scores"][p] == self.g["scores"][ranked(self.g)[0]]]
        return f"That was the game: {line(self.g)}." + (f" In front: {best[0]}." if len(best) == 1 and len(self.g["scores"]) > 1 else "") + fail

    def do_resume(self, step):
        if self.g is None:
            raise RuntimeError(self.none())
        woke = not self.on()
        fail = self.change("going on", on=True) if woke else ""
        return f"On with it. {self.after()}" + f" Between points I stay on the line for up to {LEFT // 60} minutes." * woke + fail

    # ---- the bar and the planner ------------------------------------------------
    def way_back(self, step):
        """For "undo that", asked right after each step: the change that this one made, and {} when it made none. None when there is a change without a way back, such as the first game."""
        return dict(do="score", act="undo", mark=self.did) if self.did else {} if self.g is self.old else None

    def told(self, step):
        act, who, n = str(step.get("act") or "show"), names.clean(step.get("who") or ""), step.get("n", 1)
        if act == "add":
            return (f"{'A point' if n == 1 else many(n)} for {who}" if n > 0 else f"Minus {-n} for {who}") if isinstance(n, int) and who else "Points"
        return dict(start="Started a game", set=f"Set {who}", undo="Took one back", instead="Moved the points", turn="Whose turn", next="Next turn", rules="What wins", again="New game", end="Ended the game", answer=who,
                    resume="Went on with the game", join="Another player", leave="One player less", rename="Another name").get(act, "Looked at the score")

    def around(self):
        """Only while a game is on. The names went through names.clean, so nothing but names can stand here."""
        return f"You keep the score of a game (step score): {line(self.g)}" if self.on() else ""
