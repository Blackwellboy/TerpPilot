"""What each agent was told, what went along, what came back, what it asked him and who answered. He reads it on the page Agents of the panel, and "what did you tell Codex?" is
answered from here without a model.

It is the counterpart of sent.py for his own background agents (workers.py) and his other AI apps (agents.py), and hides the same things by the same rules: only in memory, kept as it was,
and what is nobody's business is taken out each time it is shown. "Forget the last ten minutes" takes it as well.
"""
import contextlib
import re
import threading
import time
from types import SimpleNamespace as Plain

import meter
import privacy
import sent

KEEP, TURNS, LINES = 40, 20, 200                # agents; jobs or messages of one; files, pages and questions of one job
ROOM, MOST = 60_000, 4_000_000                  # characters kept of one text, and of all together
TOOLS = dict(Read=("file", "file_path"), Grep=("folder", "path"), Glob=("folder", "path"), WebFetch=("page", "url"), WebSearch=("search", "query"), mcp__pc__run=("command", "command"))       # what a background agent got to see, by the tool that brought it
BEFORE = ({}, {}), ({0: ("", "", "")}, {})          # the windows of something from before a restart: none, or one that was private
mine = threading.local()                        # of this thread: the questions it put to him, and his words when they were said some time ago


# ---- writing it down: this runs while an agent is being told, so it only puts things on a list ----
class Turn:
    """One job or message, and what came of it."""

    def __init__(self, said="", short="", at=None, lost=False, windows=None):
        self.at, self.said, self.short, self.lost = at or time.time(), said, short, lost        # short: the same without what stands around it. lost: from before this program was started
        self.texts, self.went, self.asked, self.open = [], [], [], {}
        self.answer, self.over, self.why, self.tokens, self.calls = "", None, "", 0, False      # calls: it only holds what the agent asked him
        self.windows, self.more_windows = windows or sent.BOOK.windows(), []
        self.title, self.call, self.project, self.provider = "", "", "", None
        self.folders = ()

    def tell(self, text):
        self.texts.append((time.time(), text[:ROOM], len(text)))
        del self.texts[LINES:]

    def more(self):
        """He says something else in the middle of it, and may have another window in view by now."""
        self.more_windows.append(sent.BOOK.windows())        # another tab in the same window must not replace the first one

    def tool(self, id, name, given):
        """It wants to see something. That counts once it got it."""
        kind, key = TOOLS.get(name, ("", ""))
        if kind and given.get(key):
            self.open[id] = kind, str(given[key])[:1000]

    def got(self, id, bad):
        if (x := self.open.pop(id, None)) and not bad:
            self.along(*x)

    def along(self, kind, what):
        if len(self.went) < LINES and not any(x[1:] == (kind, what) for x in self.went):
            self.went.append((time.time(), kind, what))

    def end(self, answer="", why="", tokens=0):
        self.answer, self.why, self.tokens, self.over = answer[:ROOM], why, tokens, time.time()

    @property
    def shut(self):
        """An unknown window stays hidden. Firefox may have named a private window since the first look."""
        return any(sent.BOOK.veiled.get(h) is not False or sent.BOOK.shut(h) or privacy.names.hides(*x)
                   for windows in (self.windows, *self.more_windows) for h, x in windows[0].items())

    size = property(lambda self: len(self.said) + len(self.answer) + sum(len(x[1]) for x in self.texts))

    def forget(self, since):
        for name in ("texts", "went", "asked"):
            setattr(self, name, [x for x in getattr(self, name) if x[0] < since])
        if (self.over or time.time()) >= since:
            self.answer = self.why = ""


@contextlib.contextmanager
def asking():
    """Gives the questions that he was asked in here, by this thread, with his answers."""
    before, mine.asked = getattr(mine, "asked", None), (got := [])
    try:
        yield got
    finally:
        mine.asked = before


def answered(what, item, yes, how, lent=False):
    """A question is over, whichever way. lent: it is open in the agent's own window as well."""
    got = getattr(mine, "asked", None)
    if got is None:
        return
    text = f"{what}: {item}" if item else what
    if got and got[-1][3] == "later" and got[-1][1] == text:        # it had stepped back for something else, and was put again
        got.pop()
    got.append((time.time(), text, yes, how, lent))


def wish(host):
    """What he said that led to this."""
    said = getattr(mine, "said", None)
    return str((getattr(host, "said", "") if said is None else said) or "")


class Book:
    def __init__(self):
        self.lock, self.all, self.began = threading.RLock(), {}, time.time()

    def add(self, key, app, name, turn, call="", called="", part=False, provider=None, project=""):
        """key: as the panel calls it, "work/3f" or "Codex/3f". call: how he hears it. called: how he may say the app. part: one of a team."""
        with self.lock:
            turns = self.all.pop(key, {}).get("turns", [])
            turn.title, turn.call, turn.project, turn.provider = name, call or name, project, provider
            self.all[key] = dict(key=key, app=app, name=name, call=call or name, called=called, part=part, turns=[*turns, turn][-TURNS:])
            for old in list(self.all)[:-KEEP]:
                del self.all[old]
            rest = sum(t.size for x in self.all.values() for t in x["turns"]) - MOST
            for x in list(self.all.values()):                   # those that were not used for the longest time go first
                while rest > 0 and x["turns"][:-1]:
                    rest -= x["turns"].pop(0).size
        return turn

    def drop(self, key):
        with self.lock:
            self.all.pop(key, None)

    def questions(self, key, app, name, asked, **more):
        """An agent asked him something in the middle of its work. That belongs to the job it is at, if it has it from here."""
        with self.lock:
            last = (self.all.get(key) or dict(turns=[None]))["turns"][-1]
            if (not last or last.over and not last.calls or name != last.title
                    or more.get("provider") != last.provider or more.get("project", "") != last.project):
                last = self.add(key, app, name, Turn(), **more)
                last.calls, last.over = True, last.at
            elif asked:
                last.more()                     # the question may have come while another window was in view
            last.asked = [*last.asked, *asked][-LINES:]

    def forget(self, since=0):
        with self.lock:
            for x in self.all.values():
                x["turns"] = [t for t in x["turns"] if t.at < since]
                for t in x["turns"]:
                    t.forget(since)
                if x["turns"]:
                    last = x["turns"][-1]
                    x["name"], x["call"] = last.title, last.call
            self.all = {k: x for k, x in self.all.items() if x["turns"]}

    # ---- reading it
    @staticmethod
    def visible(x):
        """Apply today's private list to the chat and to each turn's original destination.
        A T3 thread can change providers without changing its panel key."""
        if not x or not x["app"]:
            return x
        app = x["app"]
        current = x["turns"][-1]
        if privacy.names.hides(app, x["name"]) or current.project and privacy.names.hides(app, current.project):
            return None
        targets = {(t.title, t.project, t.provider, t.folders) for t in x["turns"]}
        allowed = set()
        for title, project, provider, folders in targets:
            if any(privacy.names.hides(app, folder) for folder in folders):
                continue
            if title != x["name"] and privacy.names.hides(app, title):
                continue
            if project and project != current.project and privacy.names.hides(app, project):
                continue
            if provider:
                from agents import APPS
                if privacy.names.hides(APPS.get(provider, provider)):
                    continue
            allowed.add((title, project, provider, folders))
        turns = [t for t in x["turns"] if (t.title, t.project, t.provider, t.folders) in allowed]
        # A hidden provider may also have changed the title or spoken label.
        return dict(x, turns=turns, name=turns[-1].title, call=turns[-1].call) if turns else None

    def recent(self):
        with self.lock:
            rows = [dict(x, turns=x["turns"][:]) for x in reversed(self.all.values())]
        return [visible for x in rows if (visible := self.visible(x))]

    def snapshot(self, key):
        with self.lock:
            x = self.all.get(key)
            return x and dict(x, turns=x["turns"][:])

    def list(self):
        """Every agent there is something about, the one used last first."""
        cover = Cover(Turn(windows=({}, {})))
        return [dict(key=x["key"], app=x["app"], name=cover(x["name"]), n=len(x["turns"]), at=x["turns"][-1].at) for x in self.recent()]

    def view(self, key):
        visible = self.visible(self.snapshot(key))
        return dict(agent=key, turns=[shown(t) for t in reversed(visible["turns"])] if visible else [])

    def find(self, name, app=""):
        """The agent he means, the one used last if his words fit several. app: the name of the app, when that is all he said."""
        name = name.casefold()
        if T3_CHAT.search(name):
            return None
        rows = [x for x in self.recent() if not x["part"]]
        # A newer worker or thread called "Hermes" is not the standalone app.
        # For "Hermes in T3 Code" both the host and the provider must match.
        target, hosted = destination(name)
        app = target or app
        if app:
            rows = [x for x in rows if x["app"] == app]
        if hosted:
            rows = [x for x in rows if next((t.provider for t in reversed(x["turns"]) if not t.calls), None) == "hermes"]
            name = HERMES.sub("", name)
        said, sent_to, asker = set(re.findall(r"\w+", name)) - SMALL, lambda x: not all(t.calls for t in x["turns"]), None
        if not said and re.search(r"\b(?:agent|worker)\b", name):           # "what did you tell the agent?": one of his own, if there is one
            return next((x for x in rows if not x["app"]), next(filter(sent_to, rows), rows[0] if rows else None))
        for x in rows:
            title, named = set(re.findall(r"\w+", x["name"].casefold())) - SMALL, x["called"] and re.search(rf"\b(?:{x['called']})\b", name)
            rest = said - set(re.findall(r"\w+", named[0])) if named else said
            if rest <= title if named else rest and (rest == title and not PLACE.match(name) or rest <= title and re.search(r"\b(?:agent|one|chat|worker|bot|session)\b", name)):       # "what did you tell Sam" is not about a chat called "Sam's bakery", and "what did you write in the document" not about an agent called "document"
                if rest or sent_to(x):
                    return x
                asker = asker or x                      # only the app was said, and this chat has only asked him something: he means one that was sent something, if there is one
        return asker


SMALL = set("the a an my your in on at of for one ones agent agents chat chats worker session bot s".split())
PLACE = re.compile(r"(?:in|on|at|for)\b")
HERMES = re.compile(r"\bhermes(?: agent)?\b")
T3_NAME = r"(?:t ?3|(?:t|tea|tee) three)"
T3 = re.compile(rf"\b{T3_NAME}(?: ?code)?\b")
T3_CHAT = re.compile(rf"\b{T3_NAME}[ .-]?chat\b")
BOOK = Book()


def destination(name):
    """The T3 host and its provider are separate from standalone Hermes."""
    t3, hermes = T3.search(name), HERMES.search(name)
    if not (t3 or hermes):
        return "", False
    # In "the Hermes one in Codex" the last name addresses the app, even
    # when there is no Codex history yet. agents itself imports this module.
    if hermes and re.search(rf"\b(?:in|on|at) (?:the |my )?{HERMES.pattern}$", name):
        return "Hermes Agent", False
    from agents import APPS, CALLED
    for key, called in CALLED.items():
        if re.search(rf"\b(?:in|on|at) (?:the |my )?(?:{called})$", name):
            return APPS[key], key == "t3" and bool(hermes)
    return ("T3 Code" if t3 else "Hermes Agent"), bool(t3 and hermes)


# ---- what must not be seen, as on the page "Last request" ----
class Cover(sent.Cover):
    def __init__(self, t):
        calls = [Plain(text=x, windows=t.windows) for x in (*(x[1] for x in t.texts), t.answer)]
        calls.extend(Plain(text="", windows=w) for w in t.more_windows)
        super().__init__(Plain(goal=t.said), calls, sent.BOOK.veiled)
        self.shut = t.shut

    def all(self, text):
        return "\n".join(map(self, privacy.scrub(text).split("\n")))            # first as a whole: a private key has many lines


def by(yes, how, lent):
    """Who answered."""
    if how in ("voice", "click"):
        return f"You {'said' if how == 'voice' else 'clicked'} {'yes' if yes else 'no'}"
    if lent:
        return "Settled in its own window" if how == "gone" else "Not answered here, so it stayed open in its own window"
    return "You stopped it, so that was a no" if how == "stop" else "Nobody answered, so that was a no"


def shown(t):
    """One job or message, ready for the page."""
    sent.BOOK.settle()
    cover = Cover(t)
    texts, went, asked, answer, over = list(t.texts), {}, list(t.asked), t.answer, t.over
    for _, kind, what in list(t.went):
        went.setdefault(kind, []).append(cover(what))
    cut = lambda x: x if len(x) < 400 else x[:400] + "..."
    return dict(at=t.at, said="" if cover.shut else cover.all(t.said), lost=t.lost, calls=t.calls, shut=cover.shut, chars=sum(x[2] for x in texts), sent=[] if cover.shut else [dict(at=at, chars=n, text=cover.all(x)) for at, x, n in texts],
                went={} if cover.shut else went, asked=[dict(at=at, text=sent.HIDDEN if cover.shut else cut(cover.all(x)), by=by(*how)) for at, x, *how in asked],
                answer="" if cover.shut else cover.all(answer), why="" if cover.shut else cover(t.why), live=over is None, ms=None if over is None or t.calls else round(1000 * (over - t.at)), tokens=t.tokens)


# ---- when he asks, without a model ----
SO = r"(?:(?:hey|so|ok|okay|and|please|can you) )*"
END = r"(?: exactly| today| so far| just now| last| earlier| to do| all day| this (?:morning|afternoon|evening))*(?: please)?"
TOLD = re.compile(SO + r"(?P<show>(?:show me|show|open|pull up) )?(?:read me |tell me )?(?:exactly )?what (?:exactly )?(?:(?:did|have) (?:you|we|i) (?:just |last |actually |already )?(?:tell|told|ask|asked|send|sent|write|written|give|given|say|said)(?: to)? (?P<a>.+?)|"
                       r"(?:you|we|i) (?:just |last )?(?:told|asked|sent|wrote|gave|said)(?: to)? (?P<b>.+?)|(?:was|has) (?P<c>.+?) (?:been )?(?:told|asked|sent)|did (?P<d>.+?) (?:get|hear) from (?:you|me|us))" + END)
WHO = r"(?:all )?(?:of )?(?:(?:my|the|your|our) )?(?:ai |background )?(?:agents?|workers|swarm)(?: all)?"
DAY = re.compile(SO + rf"(?P<show>(?:show me|show|open|pull up) )?what (?:(?:did|have|has) )?{WHO} (?:do|did|done|been (?:doing|up to|working on)|(?:get|got|gotten) done|finish(?:ed)?|work(?:ed)? on)" + END)


def quick(text, app=lambda name: ""):
    """The step for a question about this, or nothing. app: which app he names, for one that nothing was sent to yet."""
    if len(text) > 160 or not re.match(SO + r"(?:show|open|pull up|read|tell|exactly|what)\b", text):
        return None
    if m := DAY.fullmatch(text):
        return dict(act="day", show=bool(m["show"]))
    if not (m := TOLD.fullmatch(text)):
        return None
    name = m["a"] or m["b"] or m["c"] or m["d"]
    if T3_CHAT.search(name):
        return None
    _, hosted = destination(name)
    if x := BOOK.find(name):
        step = dict(act="told", of=x["key"], show=bool(m["show"]))
        if hosted:
            step["provider"] = "hermes"
        return step
    if hosted:
        return dict(act="told", of="", name="Hermes in T3 Code")
    return dict(act="told", of="", name=f"that chat in {who}" if any(x["app"] == who for x in BOOK.recent()) else who) if (who := app(name)) else None


def clock(at):
    return time.strftime("%H:%M" if time.localtime(at)[:3] == time.localtime()[:3] else "%A %H:%M", time.localtime(at))


def brief(text, most):
    """A text as it can be said: one line, and only the beginning of a long one."""
    text = " ".join(re.sub(r"[*_`#|]+", "", re.sub(r"https?://\S+", "a link", text)).split())
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0] + "..."


def since():
    return f"since I was started at {clock(BOOK.began)}"


def answer(step, host, rows=()):
    """What he hears. rows: the chats of his other AI apps, as they were listed last."""
    if step.get("show"):
        return host.shell("open-panel", page="agents" + (f"/{step['of']}" if step.get("of") else ""))
    return day(rows) if step["act"] == "day" else told(step)


def told(step):
    snapshot = BOOK.snapshot(step.get("of"))
    x = BOOK.visible(snapshot)
    if snapshot and not x:
        return "I cannot read that private chat."
    turns = [t for t in x["turns"] if not t.calls and (not step.get("provider") or t.provider == step["provider"])] if x else []
    if not turns:
        return f"I have sent {x['call'] if x else step.get('name') or 'it'} nothing {since()}."
    t = turns[-1]
    name = t.call
    sent.BOOK.settle()
    cover = Cover(t)
    if cover.shut:
        return f"I do not read out what went to {name} at {clock(t.at)}: a private window was in view."
    text = cover.all(t.short or (t.texts[-1][1] if t.texts else t.said))
    out = [f"At {clock(t.at)} I told {name}: {brief(text, 260)}"]
    out[0] += "" if out[0][-1] in ".!?" else "."
    if len(text) > 260 or t.went or len(t.texts) > 1:
        out.append("The panel has all of it, under Agents.")
    if len(turns) > 1:
        out.append(f"Before that there {'was one more' if len(turns) == 2 else f'were {len(turns) - 1} more'}.")
    return " ".join(out)


def day(rows=()):
    midnight = time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1))
    def today(t):
        return any(q[0] >= midnight for q in t.asked) if t.calls else t.over is None or t.over >= midnight

    with BOOK.lock:
        all_ = [(dict(x, turns=x["turns"][:]), t) for x in reversed(BOOK.all.values())
                if not x["part"] and (t := [t for t in x["turns"] if today(t)])]
        used = sum(t.tokens for x in BOOK.all.values() for t in x["turns"] if t.at >= midnight)
    sent.BOOK.settle()

    def line(x, turns):
        t = turns[-1]
        visible = BOOK.visible(x)
        if not visible or t not in visible["turns"]:
            if t.calls:
                n = sum(q[0] >= midnight for q in t.asked)
                return f"{sent.HIDDEN} asked you {n} thing{'s' * (n != 1)}"
            return sent.HIDDEN
        cover = Cover(t)
        name = cover(t.call)
        if t.calls:
            n = sum(q[0] >= midnight for q in t.asked)
            return f"{name} asked you {n} thing{'s' * (n != 1)}"
        if t.over is None:
            return f"{name} is still at it"
        if t.why:
            return f"{name}: a private window was in view" if cover.shut else f"{name}: {brief(cover(t.why), 110)}"
        if x["app"] and not t.answer:                   # nobody waited for an answer, so nobody knows how far it is
            return f"I passed a message to {name}"
        first = "" if cover.shut else re.split(r"(?<=[.!?])\s", cover.all(t.answer).strip(), maxsplit=1)[0]
        return f"{name}: {brief(first, 130)}" if first else f"{name} is done"
    out = [line(*x).rstrip(".") + "." for x in all_[:4]]
    if out:
        out.insert(0, (f"Since {clock(BOOK.began)}, " if BOOK.began > midnight and not any(t.lost for _, turns in all_ for t in turns) else "Today, ") + (f"{len(all_)} agents worked for you." if len(all_) > 1 else "one agent worked for you."))
        out += [f"And {len(all_) - 4} more."] * (len(all_) > 4) + [f"My own agents used {meter.many(used)} tokens."] * bool(used)
    mine_ = {x["key"] for x, _ in all_}
    cover = Cover(Turn(windows=({}, {})))
    others = [cover(r["name"]) for r in rows if r["at"] >= midnight and r["key"] not in mine_]
    if others:
        out.append(f"{'Also used' if out else 'I gave them nothing, but you used'} in your apps today: {' and '.join(others[:2])}{f', and {len(others) - 2} more' if len(others) > 2 else ''}.")
    return " ".join(out) or f"No agent has done anything {since()}."
