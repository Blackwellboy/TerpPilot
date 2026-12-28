"""Checklists that are used again and again. One thing after the other is read out, "done" ticks it, and once all is done the ticks go, for next time.

The built-in lists are for things that are bought or done once and then come off. Here everything stays on the list and only the ticks change.
Ticks are kept in the file, so a list that was put aside goes on where it was, also after a restart. Nothing is ever unticked without saying so.

store.py keeps the file, spoken.py understands short sentences without a model.
"""
import copy
import datetime
import re
import threading
import time
import unicodedata

from . import spoken
from .store import Store

NEAR = 20 * 60          # seconds without a word about it, after which a bare "done" is no longer about the list
OPEN = 10 * 60          # and so long an open call is kept open for it
LISTS, ITEMS, LONG = 50, 100, 80        # how many lists, how many things on one, and how many letters a thing may have
READ = 8                # more than so many are not read out in one go


def sound(data):
    """Is the file whole? One wrong entry is enough: better put aside and said than half a list taken for all of it."""
    for name, x in data["lists"].items():
        if not name.strip() or not isinstance(x["items"], list) or not all(isinstance(i, str) and i.strip() for i in x["items"]):
            return False
        if not all(isinstance(x.get(k, []), list) and all(isinstance(i, str) for i in x.get(k, [])) for k in ("ticked", "later")) or type(x.get("at", 0)) not in (int, float):
            return False
    return True


def clean(text, most=LONG):
    """One line without anything that cannot be seen. What a model or a page puts in is only ever a text."""
    text = "".join(" " if unicodedata.category(c)[0] in "CZ" else c for c in unicodedata.normalize("NFC", text if isinstance(text, str) else ""))
    text = " ".join(text.split()).strip(" ,;.")
    if len(text) > most:
        raise RuntimeError(f"that is too long for a checklist: {text[:30]}...")
    return text


def cap(text):
    return text[:1].upper() + text[1:]


def several(some):
    """"a, b and c". Of a long list the first ones, and how many more."""
    some = list(some)
    if len(some) > READ:
        some = [*some[:READ - 1], f"{len(some) - READ + 1} more"]
    return " and ".join([", ".join(some[:-1]), some[-1]] if len(some) > 1 else some)


def when(at):
    """When the last tick was made, if that was not today."""
    try:
        days = (datetime.date.fromtimestamp(time.time()) - datetime.date.fromtimestamp(at)).days
    except (ValueError, OSError, OverflowError):
        return ""
    return "" if days <= 0 else " yesterday" if days == 1 else f" {days} days ago"


class Addon:
    DO = {"checklists"}
    WHOLE = True                                # the commas say where one thing ends
    PROMPT = """
    Checklists used again and again, gone through one by one. Shopping, to-do and other lists where things come off are "list".
    {"do":"checklists","act":"make","name":"packing","items":["passport","charger"]}  items from the user; ask when there are none. Also "add", "remove"
    {"do":"checklists","act":"start","name":"packing"}  goes through it. Then "done" (with "item" for another than the one read out), "skip", "back" unticks, "left", "over" unticks all, "end"
    {"do":"checklists","act":"show","name":"packing"}  or "lists" for all, "drop" to delete one
    Tick only what they say is done. Answers are told by themselves.
    """

    def __init__(self, host):
        self.host, self.lock = host, threading.RLock()
        self.names, self.open, self.now, self.seen = frozenset(), (), "", 0.0      # what quick needs, so that it never reads a file. now: the list that is being gone through; seen: the last word about it
        self.marks, self.did, self.gone, self.past = 0, None, False, []           # each change: (number, the list, what it was, what it became, which one was open)
        self.store = Store(host, "checklists", {"about": "Checklists of TerpPilot's add-on checklists. Things can be added or taken out here by hand.", "lists": {}}, sound)
        try:
            self.load()
        except RuntimeError as e:               # held by another program: it is read again at the next request
            host.log("trouble", why=str(e))

    # ---- the file ---------------------------------------------------------------
    def load(self):
        """Read every time, so what the user changes by hand counts."""
        data, note = self.store.read()
        if note:                                # it stays in the file until the user has heard it
            data["tell the user"] = note
            self.store.write(data)
        return self.remember(data)

    def remember(self, data):
        self.names = frozenset(data["lists"])
        if self.now not in self.names:
            self.now = ""
        self.open = tuple(self.todo(data["lists"][self.now])) if self.now else ()
        return data

    def change(self, data, name, new, forget=False):
        """Puts one list in the place of what it was. None deletes it."""
        old, now = copy.deepcopy(data["lists"].get(name)), self.now
        if new is None:
            del data["lists"][name]
        else:
            data["lists"][name] = new
        self.store.write(data, forget)
        if forget:                              # what is deleted for good is not kept for an undo either
            self.past, self.gone = [p for p in self.past if p[1] != name], True
        else:
            self.marks += 1
            self.did = self.marks
            self.past = [*self.past[-30:], (self.marks, name, old, copy.deepcopy(new), now)]
        self.remember(data)

    @staticmethod
    def todo(x):
        """What is not ticked yet: first what was not put off, then what was."""
        left = [i for i in x["items"] if i not in x.get("ticked", ())]
        later = x.get("later", [])
        return [i for i in left if i not in later] + [i for i in later if i in left]

    # ---- which one is meant -------------------------------------------------------
    def which(self, data, step):
        name = spoken.title(clean(step.get("name"), 200))
        if not name and self.now:
            return self.now
        if name in data["lists"]:
            return name
        have = several(data["lists"])
        if not name:
            raise RuntimeError(f"which checklist? There is {have}" if have else "there is no checklist yet")
        raise RuntimeError(f"there is no checklist called {name[:40]}" + (f", only {have}" if have else ""))

    @staticmethod
    def item(said, items):
        """The one thing that is meant. With two that fit it asks and never guesses."""
        want = re.sub(r"^(?:the|my) ", "", spoken.flat(clean(said, 200)))
        hits = [i for i in items if spoken.flat(i) == want] or [i for i in items if re.sub(r"^(?:the|my) ", "", spoken.flat(i)) == want] or [i for i in items if want and set(want.split()) <= set(spoken.flat(i).split())]
        if len(hits) == 1:
            return hits[0]
        if hits:
            raise RuntimeError(f"which one: {' or '.join(hits[:4])}?")
        raise RuntimeError(f"{want[:40] or 'that'} is not on it")

    @staticmethod
    def things(step):
        items = step.get("items") or step.get("item") or []
        out = {}
        for i in items if isinstance(items, (list, tuple)) else [items]:
            if not isinstance(i, str):
                raise RuntimeError("the things on a checklist have to be texts")
            if i := clean(i):
                out.setdefault(spoken.flat(i) or i, i)
        return list(out.values())

    # ---- what the user asks for -----------------------------------------------------
    ACTS = "make add remove start done skip back left over end show lists drop undo".split()

    def serve(self, step, window):
        act = str(step.get("act") or "lists")
        if act not in self.ACTS:
            raise RuntimeError(f"a checklist cannot {act[:40]}")
        if act == "drop":
            return self.do_drop(step)           # it waits for the user, so not with the lock
        with self.lock:
            self.did, self.gone = None, False
            data, open_ = self.load(), self.now
            told = getattr(self, "do_" + act)(data, step)
            self.gone = self.gone or not self.did and self.now != open_        # begun or put aside: that is no change of a list, and not nothing either
            self.seen = time.monotonic()
            if note := data.get("tell the user"):
                clean_data = self.store.read()[0]
                clean_data.pop("tell the user", None)
                self.store.write(clean_data)
                told = f"{str(note)[:400]} {told}"
            return told

    def do_make(self, data, step):
        name, items = spoken.title(clean(step.get("name"), 200)), self.things(step)
        if not name or len(name) > 40:
            raise RuntimeError("a checklist needs a short name")
        if name in data["lists"]:
            raise RuntimeError(f"there is a {name} checklist already, with {several(data['lists'][name]['items'])}. Add to it, or delete it first")
        if not items:
            raise RuntimeError("what should be on it?")
        if len(items) > ITEMS or len(data["lists"]) >= LISTS:
            raise RuntimeError(f"{LISTS} checklists with {ITEMS} things each is the most")
        self.change(data, name, dict(items=items))
        return f"Made the {name} checklist, {len(items)} thing{'s' * (len(items) != 1)}: {several(items)}."

    def do_add(self, data, step):
        name = self.which(data, step)
        x, had = copy.deepcopy(data["lists"][name]), {spoken.flat(i) for i in data["lists"][name]["items"]}
        some = self.things(step)
        new = [i for i in some if spoken.flat(i) not in had]
        if not some:
            raise RuntimeError("what should be added?")
        if not new:
            return f"{several(some)} {'is' if len(some) == 1 else 'are'} on the {name} checklist already."
        if len(x["items"]) + len(new) > ITEMS:
            raise RuntimeError(f"{ITEMS} things is the most for one checklist")
        x["items"] += new
        self.change(data, name, x)
        return f"Added {several(new)} to the {name} checklist."

    def do_remove(self, data, step):
        name = self.which(data, step)
        x = copy.deepcopy(data["lists"][name])
        gone = list(dict.fromkeys(self.item(i, x["items"]) for i in self.things(step)))
        if not gone:
            raise RuntimeError("what should come off?")
        if len(gone) == len(x["items"]):
            raise RuntimeError(f"then nothing would be left. Say delete the {name} checklist if you mean that")
        for part in ("items", "ticked", "later"):
            if part in x:
                x[part] = [i for i in x[part] if i not in gone]
        self.change(data, name, x)
        return f"Took {several(gone)} off the {name} checklist, for good." + (self.finish(data, name) if x.get("ticked") and not self.todo(x) else "")

    def do_start(self, data, step):
        name = self.which(data, step)
        x = data["lists"][name]
        if x.get("ticked") and not self.todo(x):        # by hand in the file, or the last open thing came off
            self.change(data, name, dict(items=x["items"]))
            x = data["lists"][name]
        if not x["items"]:
            raise RuntimeError(f"there is nothing on the {name} checklist")
        self.now = name
        self.remember(data)
        left, n = self.todo(x), len(x["items"])
        if len(left) < n:
            return f"Going on with {name}: {n - len(left)} of {n} ticked{when(x.get('at', 0))}. Next: {left[0]}. To begin again, say start the checklist over."
        return f"{cap(name)}, {n} thing{'s' * (n != 1)}. First: {left[0]}."

    def running(self, data, step):
        """The list and a copy of it to change. Ticks need one that is being gone through, or its name."""
        if not step.get("name") and not self.now:
            raise RuntimeError("no checklist is being gone through")
        name = self.which(data, step)
        self.now = name
        return name, copy.deepcopy(data["lists"][name])

    def do_done(self, data, step):
        name, x = self.running(data, step)
        left = self.todo(x)
        if not left:
            raise RuntimeError(f"nothing is open on the {name} checklist")
        said = step.get("item") or step.get("items")
        if isinstance(said, list):
            said = said[0] if len(said) == 1 else None
            if said is None:
                raise RuntimeError("one thing at a time, so that nothing is ticked by mistake")
        if said:
            what = self.item(said, x["items"])
            if what not in left:
                return f"{cap(what)} is ticked already. Next: {left[0]}."
        else:
            what = left[0]
        x["ticked"] = [*x.get("ticked", []), what]
        x["at"] = int(time.time())
        left = [i for i in left if i != what]
        if left:
            self.change(data, name, x)
            return f"{cap(what)}, ticked. Next: {left[0]}."
        self.change(data, name, dict(items=x["items"]))
        self.now, self.open = "", ()
        return f"{cap(what)}, ticked. That was all {len(x['items'])}. The {name} checklist is ready for next time."

    def finish(self, data, name):
        """The last open thing came off the list, so the rest is all done."""
        x = data["lists"][name]
        mark, _, old, _, now = self.past.pop()
        self.change(data, name, dict(items=x["items"]))
        self.past[-1] = (self.past[-1][0], name, old, self.past[-1][3], now)          # both are one thing to take back
        self.now, self.open = "", ()
        return " Everything else is ticked, so it is ready for next time."

    def do_skip(self, data, step):
        name, x = self.running(data, step)
        left = self.todo(x)
        if not left:
            raise RuntimeError(f"nothing is open on the {name} checklist")
        what = self.item(step["item"], left) if step.get("item") else left[0]
        if len(left) == 1:
            return f"{cap(what)} is the last one open. Say done, or stop the checklist."
        x["later"] = [i for i in x.get("later", []) if i != what] + [what]
        self.change(data, name, x)
        return f"{cap(what)} comes again at the end. Next: {self.todo(x)[0]}."

    def do_back(self, data, step):
        name, x = self.running(data, step)
        ticked = [i for i in x.get("ticked", []) if i in x["items"]]
        if not ticked:
            raise RuntimeError(f"nothing is ticked on the {name} checklist")
        what = self.item(step["item"], ticked) if step.get("item") else ticked[-1]
        x["ticked"] = [i for i in ticked if i != what]
        x["later"] = [i for i in x.get("later", []) if i != what]
        self.change(data, name, x)
        return f"{cap(what)} is open again. {len(self.todo(x))} left."

    def do_left(self, data, step):
        name = self.which(data, step)
        x = data["lists"][name]
        left, n = self.todo(x), len(x["items"])
        if len(left) == n:
            return f"Nothing is ticked on the {name} checklist. {several(left)}."
        return f"{len(left)} of {n} left on the {name} checklist: {several(left)}." if left else f"Nothing is left on the {name} checklist."

    def do_over(self, data, step):
        name = self.which(data, step)
        x = data["lists"][name]
        n = len(x.get("ticked", []))
        if n or x.get("later"):
            self.change(data, name, dict(items=x["items"]))
        self.now = name
        self.remember(data)
        return f"Unticked {n}. From the start: {x['items'][0]}." if x["items"] else f"There is nothing on the {name} checklist."

    def do_end(self, data, step):
        if not self.now:
            raise RuntimeError("no checklist is being gone through")
        name, x = self.now, data["lists"][self.now]
        self.now, self.open = "", ()
        n = len(self.todo(x))
        return f"Put {name} aside with {n} open: {several(self.todo(x))}. The ticks stay."

    def do_show(self, data, step):
        if not step.get("name") and not self.now:
            return self.do_lists(data, step)
        name = self.which(data, step)
        x = data["lists"][name]
        done = len(x["items"]) - len(self.todo(x))
        return f"On the {name} checklist: {', '.join(x['items']) or 'nothing'}." + f" {done} ticked{when(x.get('at', 0))}." * bool(done)

    def do_lists(self, data, step):
        some = [f"{name} ({len(x['items'])})" for name, x in data["lists"].items()]
        return f"{len(some)} checklist{'s' * (len(some) != 1)}: {', '.join(some)}." if some else "There is no checklist yet. Say: make a checklist called packing, and what is on it."

    def do_drop(self, step):
        with self.lock:
            self.did, self.gone = None, False
            data = self.load()
            if not step.get("name"):
                raise RuntimeError("say which checklist to delete")
            name = self.which(data, step)
            was = copy.deepcopy(data["lists"][name])
        if not self.host.approve(f"Delete the {name} checklist", ", ".join(was["items"])):
            return f"The {name} checklist stays."
        with self.lock:
            data = self.load()
            if data["lists"].get(name) != was:
                raise RuntimeError(f"the {name} checklist changed while I asked, so I did not delete it")
            self.change(data, name, None, forget=True)
            if name in self.load()["lists"]:
                raise RuntimeError(f"the {name} checklist is still there")
            return f"Deleted the {name} checklist."

    def do_undo(self, data, step):
        found = next((p for p in self.past if type(step.get("mark")) is int and p[0] == step["mark"]), None)
        if not found:
            raise RuntimeError("I do not know which change to take back")
        mark, name, old, new, now = found
        if data["lists"].get(name) != new:
            raise RuntimeError(f"the {name} checklist changed since, so I left it alone")
        if old is None:
            del data["lists"][name]
        else:
            data["lists"][name] = old
        self.store.write(data)
        self.past = [p for p in self.past if p[0] != mark]
        self.now = now if now in data["lists"] else ""
        self.remember(data)
        return f"The {name} checklist is gone again." if old is None else f"The {name} checklist is as it was, {len(self.todo(old))} of {len(old['items'])} open."

    def way_back(self, step):
        """The change this one made, None when it was for good or only began or ended one, and {} when nothing changed, so that "undo that" goes to what was done before it."""
        did, gone, self.did, self.gone = self.did, self.gone, None, False
        return None if gone or step.get("act") == "undo" else dict(do="checklists", act="undo", mark=did) if did else {}

    # ---- what TerpPilot asks ------------------------------------------------------------
    def near(self, most):
        return bool(self.now) and time.monotonic() - self.seen < most

    def quick(self, text, window):
        step = spoken.quick(text, self.names, self.open if self.near(NEAR) else None)
        return dict(step, do="checklists") if step else None

    def told(self, step):
        return dict(make="Made a checklist", add="Added to the checklist", remove="Took it off the checklist", start="Started the checklist", done="Ticked it", skip="Put it off", back="Unticked it", left="Looked what is left",
                    over="Started the checklist over", end="Put the checklist aside", drop="Asked about deleting a checklist", undo="Took it back").get(step.get("act"), "Looked at the checklists")

    def around(self):
        now, left = self.now, self.open
        return f'Going through the checklist "{now}", {len(left)} open, the one read out: "{left[0]}"' if left and self.near(NEAR) else ""

    def there(self):
        """They walk through the house with it, so the call stays open for a while without a word."""
        return self.near(OPEN)
