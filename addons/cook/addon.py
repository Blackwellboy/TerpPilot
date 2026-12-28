"""Cooks along: reads one step of a recipe at a time, says how much of something goes in, and works the amounts out for another number of people.

It reads a recipe and never makes one up. What it could not read, did not change or had to round is part of what it says. Timers are TerpPilot's own: an add-on cannot
set one, so a step says how long it takes, and "set a timer for ten minutes" goes where it always goes.

    recipe.py    finds ingredients and steps in the lines of a window or a text
    amounts.py   multiplies what a line says
    store.py     keeps the file: the recipe that is being cooked, and the saved ones
"""
import copy
import re
import time
from fractions import Fraction as F

from . import recipe
from .amounts import WORDS, scaled, told, value
from .store import Store

AWAY = 3 * 3600                                 # seconds after the last word about it until "next step" is not surely about the recipe any more
OPEN = 20 * 60                                  # as long a call stays open between two steps: the hands are in the dough
MOST = 200                                      # saved recipes
PIECES = 4000                                   # texts of a window that are looked at
SKIP = {"TabItem", "TitleBar", "MenuBar", "MenuItem", "ScrollBar", "Thumb", "Slider", "ProgressBar", "Image", "Icon", "StatusBar", "Button", "ComboBox"}
N = rf"(?:\d{{1,2}}|{'|'.join(WORDS)})"
WHAT = r"(?P<what>(?!(?:time|times|long|money|people|minutes|hours|steps|calories|protein|of)\b)[a-z][a-z' ]{1,40}?)"
SAYS = [(re.compile(p), act) for p, act in (
    (r"(?:go to |read |read me |what's |what is |on to |give me |tell me )?(?:the )?next step", "next"),
    (r"(?:go )?back (?:a|one) step|(?:go to |read |read me |what was )?(?:the )?previous step|(?:go )?one step back", "back"),
    (r"(?:repeat|read|say|read me|tell me) (?:the|that|this) step(?: again| once more)?|(?:what|which) step (?:am i|are we) (?:on|at)", "again"),
    (rf"(?:go to |go back to |read |read me |what's |what is )step (?P<n>{N})", "go"),
    (r"(?:what are|read|read me|tell me|list) (?:all )?the ingredients(?: again)?|what ingredients do (?:i|we) need", "goods"),
    (rf"how (?:much|many) {WHAT}(?P<end> (?:do (?:i|we) need|do (?:i|we) (?:add|use|put in)|does it (?:need|take|say)|goes in|go in|goes into it))?", "amount"),
    (rf"(?:(?:make|scale|change|do|cook) (?:it|this|the recipe)(?: up| down)? (?:for|to)|(?:and )?for) (?P<people>{N}) (?:people|persons|servings|portions)", "scale"),
    (r"(?P<times>double|halve|triple) the recipe", "scale"),
    (r"(?:i'm |i am |we're |we are )?(?:done|finished) (?:cooking|with the recipe)|(?:close|stop|end) the recipe|stop cooking", "close"))]


def number(text):
    return int(text) if text.isdecimal() else WORDS[text]


def whole(x, says):
    """What a model wrote as a number, or an error for the user."""
    try:
        n = F(str(x).replace(",", ".")) if not isinstance(x, bool) else F(0)
    except (ValueError, ZeroDivisionError):
        n = F(0)
    if not F(1, 20) <= n <= 100:
        raise RuntimeError(says)
    return n


def tidy(name):
    text = recipe.clean(str(name or "")[:200]).casefold()
    return re.sub(r"^(?:my|the|our) (?=\S)|(?<=\S) recipe$", "", text)


def many(n, what):
    return f"{n} {what}{'s' * (n != 1)}"


def sound(data):
    return all(fits(x) for x in data["recipes"].values()) and (data["now"] is None or fits(data["now"]["recipe"]) and type(data["now"]["at"]) is int and 0 <= data["now"]["at"] <= len(data["now"]["recipe"]["steps"]) and (value(data["now"]["by"]) or 0) > 0)


def fits(r):
    """Has a recipe in the file the shape it should have? People may write there by hand."""
    texts = lambda x: isinstance(x, list) and x and all(isinstance(y, str) and y.strip() for y in x)
    return bool(texts(r["goods"]) and texts(r["steps"]) and isinstance(r["title"], str) and isinstance(r["what"], str) and all(type(r[k]) is int and r[k] >= 0 for k in ("serves", "to")))


class Addon:
    DO = {"cook"}
    PROMPT = """
    Goes through a recipe step by step. It searches none. A video is "follow", a step's timer is "timer".
    {"do":"cook","act":"open"}  the one in the window. "name":"pancakes": a saved one. "text": one they typed, every line as written
    {"do":"cook","act":"next"}  or back, again, goods (the ingredients), close, list (saved ones), "go" with "n":3
    {"do":"cook","act":"amount","what":"flour"}
    {"do":"cook","act":"scale","people":6}  it does the sums. Or "times":2, "makes":24 pieces. "serves":4 only if the user says what the recipe does not
    {"do":"cook","act":"save","name":"pancakes"}  the one that is open here: open it first. Also "drop"
    The answer is told by itself: done, no expect.
    """

    def __init__(self, host):
        self.host, self.used, self.goods, self.running = host, None, [], False
        self.past, self.marks, self.did = [], 0, None           # for "undo that": what the last steps changed
        self.store = Store(host, "recipes", {"about": "Recipes kept by TerpPilot's add-on cook. now is the one that is being cooked.", "now": None, "recipes": {}}, sound)

    # ---- the file -------------------------------------------------------------
    def keep(self, data, was, forget=False):
        self.store.write(data, forget=forget)
        self.marks += 1
        self.did = self.marks
        self.past = [*self.past[-19:], dict(mark=self.marks, was=was, now=copy.deepcopy(data))]

    def serve(self, step, window):
        act = str(step.get("act") or "open")
        if act not in ("open", "next", "back", "again", "go", "goods", "amount", "scale", "save", "drop", "list", "close", "undo"):
            raise RuntimeError(f"cook cannot {act[:40]}")
        self.did = None
        data, note = self.store.read()
        if note:                                # put in place again, so it is said once
            self.store.write(data)
        was = copy.deepcopy(data)
        if act not in ("open", "drop", "list", "undo") and not data["now"]:
            raise RuntimeError(f"no recipe is open. {note}".strip() + " Open one and say cook this, or name a saved one")
        said = getattr(self, f"do_{act}")(step, data, was, window)
        self.used = time.monotonic()
        self.goods = data["now"]["recipe"]["goods"] if data["now"] else []
        self.running = bool(data["now"]) and act != "list" and data["now"]["at"] < len(data["now"]["recipe"]["steps"])
        return f"{note} {said}".strip()

    # ---- opening --------------------------------------------------------------
    @staticmethod
    def lines(window):
        """The window from top to bottom. A page has all of it in .body, and in .text everything twice."""
        rows = list(getattr(window, "body", None) or [])
        if not rows:
            rows = [r for r in (getattr(window, "rows", None) or {}).values() if r.get("value") and r.get("role") in ("Edit", "Document")]
            rows += [str(x) for x in getattr(window, "labels", None) or []]
        out = []
        for r in rows[:PIECES]:
            if isinstance(r, str):
                out += r.splitlines()
            elif r.get("role") not in SKIP and not r.get("is_password") and not r.get("win"):
                box = r.get("role") in ("Edit", "Document") and r.get("value")
                out += str((r["value"] if box else r.get("label")) or "").splitlines()
        return out

    def do_open(self, step, data, was, window):
        if step.get("text"):
            got = recipe.read(str(step["text"])[:60000].splitlines())
        elif step.get("name"):
            got = copy.deepcopy(data["recipes"][self.known(step["name"], data)])
        elif window is None:
            raise RuntimeError("there is no window in front. Open the recipe, or name a saved one")
        else:
            got = recipe.read(self.lines(window), str(getattr(window, "title", "") or ""))
        data["now"] = dict(recipe=got, at=0, by="1")
        self.keep(data, was)
        count = sum(not x.endswith(":") for x in got["goods"])
        for_ = self.meant(got)
        return " ".join([f"I have {got['title'] or 'the recipe'}" + (f", {for_}" if for_ else "") + f": {many(count, 'ingredient')} and {many(len(got['steps']), 'step')}."]
                        + ["The numbers of the steps have a gap, so look whether one is missing."] * got["gap"]
                        + ["Say read the ingredients, or next step to begin."])

    @staticmethod
    def meant(r):
        """For how many it is, as the recipe says it."""
        if not r["serves"]:
            return ""
        n = f"{r['serves']}" + f" to {r['to']}" * bool(r["to"])
        return f"for {n}" if r["what"] == "people" else f"which makes {n} {r['what']}"

    @staticmethod
    def known(name, data):
        name = tidy(name)
        near = [name] if name in data["recipes"] else [x for x in data["recipes"] if recipe.content(name) and recipe.content(name) <= recipe.content(x)]
        if len(near) != 1:
            raise RuntimeError(f"more than one saved recipe fits: {', '.join(near[:6])}" if near else f"no recipe is saved as {name[:40]}" + (f", only {', '.join(list(data['recipes'])[:8])}" if data["recipes"] else ""))
        return near[0]

    # ---- the steps ------------------------------------------------------------
    def step(self, data):
        now, n = data["now"], data["now"]["at"]
        steps = now["recipe"]["steps"]
        out = [f"Step {n} of {len(steps)}: {steps[n - 1]}"]
        if F(now["by"]) != 1 and recipe.amounts(steps[n - 1], now["recipe"]["goods"]):
            out.append("Amounts named in this step are as the recipe has them, not changed.")
        if long := recipe.times(steps[n - 1]):
            out.append(f"For a timer, say set a timer for {self.length(long[0][0])}." if len(long) == 1 else f"It names {len(long)} times: {', '.join(x[1] for x in long[:4])}.")
        if n == len(steps):
            out.append("That is the last step.")
        return " ".join(out)

    @staticmethod
    def length(seconds):
        hours, minutes, rest = seconds // 3600, seconds % 3600 // 60, seconds % 60
        return " and ".join(many(n, what) for n, what in ((hours, "hour"), (minutes, "minute"), (rest, "second")) if n)

    def move(self, n, data, was):
        steps = data["now"]["recipe"]["steps"]
        if not 1 <= n <= len(steps):
            raise RuntimeError(f"the recipe has {many(len(steps), 'step')}")
        if data["now"]["at"] != n:
            data["now"]["at"] = n
            self.keep(data, was)
        return self.step(data)

    def do_next(self, step, data, was, window):
        if data["now"]["at"] >= len(data["now"]["recipe"]["steps"]):
            return "That was the last step already. Say read that step again if you need it."
        return self.move(data["now"]["at"] + 1, data, was)

    def do_back(self, step, data, was, window):
        if data["now"]["at"] < 2:
            return "There is no step before this one."
        return self.move(data["now"]["at"] - 1, data, was)

    def do_again(self, step, data, was, window):
        return self.step(data) if data["now"]["at"] else "We have not begun. Say next step for the first one."

    def do_go(self, step, data, was, window):
        n = whole(step.get("n"), "say which step, such as step 3")
        if n.denominator != 1:
            raise RuntimeError("say which step, such as step 3")
        return self.move(int(n), data, was)

    # ---- the amounts ----------------------------------------------------------
    def told_goods(self, some, now):
        """Lines of the recipe for as many as it is cooked for, and what in them is still as written."""
        out = []
        for line in some:
            text, left = scaled(line, F(now["by"]))
            out.append(text + {"all": " (as written, I could not work it out)", "rest": " (only the first amount is changed)"}.get(left, ""))
        return out

    def head(self, now):
        r, by = now["recipe"], F(now["by"])
        if by == 1:
            return "As written" + (f", {self.meant(r)}" if self.meant(r) else "")
        if not r["serves"]:
            return f"For {told(by)} times the recipe"
        n = told(r["serves"] * by)
        return f"For {n}" if r["what"] == "people" else f"For {n} {r['what']}"

    def do_goods(self, step, data, was, window):
        now = data["now"]
        return "\n".join([f"{self.head(now)}:", *self.told_goods(now["recipe"]["goods"], now)])

    def do_amount(self, step, data, was, window):
        now, what = data["now"], recipe.clean(str(step.get("what") or ""))[:60]
        if not what:
            raise RuntimeError("say of what")
        hits = recipe.wanted(what, now["recipe"]["goods"])
        if not hits:
            raise RuntimeError(f"I see no {what} in the ingredients. A step may still name it")
        return f"{self.head(now)}: {'; '.join(self.told_goods(hits, now))}."

    def do_scale(self, step, data, was, window):
        now = data["now"]
        r = now["recipe"]
        if step.get("times") is not None:
            by = whole(step["times"], "say how many times the recipe, up to 100")
        elif step.get("makes") is not None and r["serves"] and r["what"] != "people":
            by = whole(step["makes"], f"say how many {r['what']}, up to 100") / r["serves"]
        elif step.get("people") is not None:
            people = whole(step["people"], "say for how many people, up to 100")
            if step.get("serves") is not None:  # only when the recipe does not say it
                serves = whole(step["serves"], "say for how many the recipe is, up to 100")
                if serves.denominator != 1:
                    raise RuntimeError("say for how many the recipe is, as a whole number")
                if r["serves"] and r["what"] == "people" and r["serves"] != serves:
                    raise RuntimeError(f"the recipe says it is {self.meant(r)}, not for {serves}. To go by something else, say how many times the recipe you want")
                r.update(serves=int(serves), to=0, what="people")
            if not r["serves"] or r["what"] != "people":
                raise RuntimeError((f"the recipe says {self.meant(r).removeprefix('which ')} and not for how many people" if r["serves"] else "the recipe does not say for how many people it is") + ". Tell me for how many it is, or say double the recipe")
            by = people / r["serves"]
        else:
            raise RuntimeError("say for how many people, or how many times the recipe")
        now["by"] = str(by)
        self.keep(data, was)
        if by == 1:
            return "The amounts are as the recipe has them."
        left = [line for line in r["goods"] if scaled(line, by)[1] == "all"]
        out = [f"{self.head(now)}, that is {told(by)} times the recipe. The amounts of the ingredients are worked out."]
        if r["to"]:
            out.append(f"It says {self.meant(r)}, and I counted from {r['serves']}.")
        if left:
            out.append(f"I could not work out {many(len(left), 'line')}: {'; '.join(left[:3])}" + "; and more" * (len(left) > 3) + ".")
        return " ".join(out + ["Times, temperatures and the size of the pan are not changed."])

    # ---- keeping --------------------------------------------------------------
    def do_save(self, step, data, was, window):
        name = tidy(step.get("name") or data["now"]["recipe"]["title"])
        if not re.search(r"\w", name):
            raise RuntimeError("it needs a name to keep it under")
        if len(name) > 60:
            raise RuntimeError("that name is too long. Say a short one")
        new = copy.deepcopy(data["now"]["recipe"])
        old = data["recipes"].get(name)
        if old == new:
            return f"It is saved as {name} already."
        if old is None and len(data["recipes"]) >= MOST:
            raise RuntimeError(f"{MOST} recipes are saved, and that is as many as I keep")
        if old and not self.host.approve(f"Replace the saved recipe {name}", f"{many(len(old['goods']), 'line')} of ingredients and {many(len(old['steps']), 'step')}"):
            return "Left as it was."
        self.same(was)
        data["recipes"][name] = new
        self.keep(data, was)
        return f"Saved {new['title'] or 'the recipe'} as {name}, with the amounts as the recipe has them."

    def do_drop(self, step, data, was, window):
        name = self.known(step.get("name"), data)
        if not self.host.approve(f"Delete the saved recipe {name}", many(len(data["recipes"][name]["steps"]), "step")):
            return f"{name} is still saved."
        self.same(was)
        del data["recipes"][name]
        self.keep(data, was, forget=True)
        return f"Deleted {name}."

    def same(self, was):
        """A question takes time. What was changed in the file meanwhile is not written over."""
        if self.store.read()[0] != was:
            raise RuntimeError("the file with your recipes was changed in the meantime, so I left it as it is")

    def do_list(self, step, data, was, window):
        names = sorted(data["recipes"])
        return f"{many(len(names), 'saved recipe')}: {', '.join(names[:30])}" + f", and {len(names) - 30} more" * (len(names) > 30) + "." if names else "No recipe is saved yet."

    def do_close(self, step, data, was, window):
        data["now"] = None
        self.keep(data, was)
        return "The recipe is closed. Timers that you set go on."

    def do_undo(self, step, data, was, window):
        last = self.past[-1] if self.past else None
        if not last or step.get("mark") not in (None, last["mark"]) or data != last["now"]:
            raise RuntimeError("something else was changed there since, so I left it" if last else "there is nothing about the recipe to take back since I started")
        self.store.write(last["was"])
        self.past.pop()
        data.clear()
        data.update(copy.deepcopy(last["was"]))
        at = data["now"] and data["now"]["at"]
        return "Took that back." + (f" We are at step {at}." if at else "")

    # ---- for TerpPilot --------------------------------------------------------
    def on(self):
        return bool(self.goods) and self.used is not None and time.monotonic() - self.used < AWAY

    def there(self):
        """Between two steps nobody speaks for a while, and the hands are not free for a key. So the call stays open until the last step, twenty minutes at most."""
        return self.on() and self.running and time.monotonic() - self.used < OPEN

    def way_back(self, step):
        """The change this one made. {} when it made none, so that "undo that" goes to what was done before it."""
        return dict(do="cook", act="undo", mark=self.did) if self.did else None if step.get("act") == "undo" else {}

    def quick(self, text, window):
        """Only while a recipe is open and was spoken of. "Next step" without one belongs to a guide or a video."""
        if len(text) > 80 or not self.on():
            return None
        for pattern, act in SAYS:
            if m := pattern.fullmatch(text):
                got = {k: v for k, v in m.groupdict().items() if v}
                if act == "go":
                    return dict(do="cook", act=act, n=number(got["n"]), more=True)
                if act == "scale":
                    return dict(do="cook", act=act, people=number(got["people"])) if "people" in got else dict(do="cook", act=act, times=dict(double=2, triple=3, halve=.5)[got["times"]])
                if act == "amount":
                    if not recipe.wanted(got["what"], self.goods):
                        return None
                    return dict(do="cook", act=act, what=got["what"], **({} if "end" in got else {"more": True}))
                return dict(do="cook", act=act)
        return None

    def around(self):
        """Numbers only: what a page wrote does not go into every request."""
        return "A recipe is open in cook. \"Next\", \"how much of something\" and \"for six people\" are about it." if self.on() else ""

    def told(self, step):
        return dict(open="Read the recipe", next="Next step", back="One step back", again="Read the step again", go="Went to a step", goods="The ingredients", amount="Looked up the amount", scale="Worked out the amounts", save="Your saved recipes",
                    drop="Your saved recipes", list="Your saved recipes", close="Closed the recipe", undo="Took that back").get(step.get("act"), "The recipe")
