"""The keyboard by voice, for whoever cannot use one: "press enter", "press tab three times", "press control shift T", "page down twice", and "save", "copy that",
"paste", "select all" and "undo" as the keys they stand for.

No model is asked. Every key goes through TerpPilot.act, which asks him about the same ones as ever: enter, delete, backspace, alt+f4 and whatever the window's own menu calls risky.
Several presses are one question, with their number in it. That yes holds for this very thing: once the question would be another one, or the cursor or the window is somewhere
else, no further one is pressed.
"""
import re
import time

import chords
import native
import pilot
import reflex
import undo
import words
from narrate import KINDS, short
from native import u
from pc import Trouble

# As they are said -> as the hands call them.
NAMES = {a: k for k, all_ in dict(enter="enter|return", tab="tab", escape="escape|esc", space="space|space bar|spacebar", backspace="backspace|back space", delete="delete|del|forward delete", insert="insert", home="home", end="end",
                                  pageup="page up|pageup", pagedown="page down|pagedown", up="up|up arrow|arrow up", down="down|down arrow|arrow down", left="left|left arrow|arrow left", right="right|right arrow|arrow right",
                                  plus="plus", minus="minus|dash").items() for a in all_.split("|")}
MODS = {"control": "ctrl", "ctrl": "ctrl", "shift": "shift", "alt": "alt"}
SOUNDS = dict(sea="c", see="c", tea="t", tee="t", pea="p", pee="p", bee="b", be="b", ex="x", why="y", queue="q", cue="q", are="r", you="u", oh="o", jay="j", kay="k", gee="g", ell="l", em="m", en="n", eff="f", ess="s", zee="z", zed="z", eye="i", dee="d", vee="v")
VERB = r"(?P<verb>press|hit|tap|push|strike|click)"
TIMES = r"(?: (?:(?P<n>\d{1,4}|a couple(?: of)?|a few|to|too|for|tree) times?|(?P<w>once|twice|thrice)))?"
SAID = re.compile(rf"(?:{VERB} )?(?:(?P<letter>the letter|letter)|the)? ?(?P<what>[a-z0-9]+(?: [a-z0-9]+){{0,5}}?)(?P<key> (?:key|button)s?)?{TIMES}")
COUNTS = {"once": 1, "twice": 2, "thrice": 3, "a couple": 2, "a couple of": 2, "a few": 3, "to": 2, "too": 2, "for": 4, "tree": 3}         # the last four are how two, four and three are heard
ALONE = {"escape", "esc", "backspace", "up arrow", "arrow up", "down arrow", "arrow down", "left arrow", "arrow left", "right arrow", "arrow right"}       # nobody says one of these and means something else
VAGUE = {"home", "end", "insert", "plus", "minus", "dash"}         # "hit home" is a link more often than a key
ARROWS = {"up", "down", "left", "right"}

EDITS = {act: (keys, re.compile(rule)) for act, keys, rule in (
    ("copy", "ctrl+c", r"copy(?: (?:that|this|it|(?:the|my) (?:selection|(?:selected|marked) text)|what(?:'s| is) (?:selected|marked)|what i(?:'ve| have)? (?:selected|marked)))?"),         # with nothing marked, the planner finds out what "that" is
    ("cut", "ctrl+x", r"cut (?:that|this|(?:the|my) (?:selection|(?:selected|marked) text)|what(?:'s| is) (?:selected|marked))"),
    ("paste", "ctrl+v", r"paste(?: (?:that|this|it))?(?: in)?(?: here)?"),
    ("all", "ctrl+a", r"select (?:all(?: of (?:it|this|that))?|everything)|(?:select|mark|highlight) (?:all (?:of )?the text|the whole text)"),
    ("undo", "ctrl+z", r"undo(?: (?:my (?:last )?typing|my last (?:edit|change)|in (?:the|this) (?:app|program)))?"),
    ("redo", "ctrl+y", r"redo(?: (?:my (?:last )?typing|my last (?:edit|change)|in (?:the|this) (?:app|program)))?"),
    ("save", "ctrl+s", r"save(?: (?:(?:the|this|my) (?:file|document)|my work))?"))}
BY_KEY = {keys: act for act, (keys, _) in EDITS.items()}

MOVES = re.compile(r"(?:(?:shift|ctrl|alt)\+)*(?:tab|up|down|left|right|home|end|pageup|pagedown|plus|minus)|escape|f\d+|ctrl\+(?:shift\+)?[zy]")         # these go somewhere, so the cursor may well be somewhere else after each
TEXT = re.compile(r"(?:ctrl\+)?(?:backspace|delete)|ctrl\+[xv]")           # these change a text, and the program can take that back itself
MANY, SOME = 50, 20             # presses in one go: of the keys that only move, and of all others
SOON = 30                       # seconds in which nothing else can have come after it: then "undo" is ctrl+z in that very box


class Other(Exception):
    """The next press would be something else than what he said yes to."""


def key_of(said):
    """"f 5", "page down", "t": the key itself, or nothing."""
    if m := re.fullmatch(r"f ?(\d{1,2})", said):
        return f"f{int(m[1])}" if 1 <= int(m[1]) <= 24 else None
    return NAMES.get(said) or (said if re.fullmatch(r"[a-z0-9]", said) else None)


def read(text):
    """What to press in these words, or nothing: dict(keys, times, verb, name). keys as the hands write them, name as he said it."""
    t = " ".join(words.numbers(text))
    if not (m := SAID.fullmatch(t)):
        return None
    what, times = m["what"].split(), int(m["n"]) if (m["n"] or "").isdigit() else COUNTS.get(m["n"] or m["w"], 0)
    held = []
    while what and (what[0] in MODS or held and what[0] in ("and", "plus") and len(what) > 1):
        if held and held[-1] is None and what[0] in ("and", "plus"):
            return None
        held.append(MODS.get(what.pop(0)))
    held = [x for x in held if x]
    said = " ".join(what)
    if not said or len(set(held)) != len(held):
        return None
    while not held and not times and len(what) > 1 and len(set(what)) == 1 and what[0] in NAMES:         # "tab tab tab"
        times, said, what = len(what), what[0], what[:1]
    key = key_of(said) or (SOUNDS.get(said) if held and m["verb"] else None)
    button = (m["key"] or "").startswith(" button")
    if not key or m["n"] and not times or button and not held:         # "press the enter button": that is one in the window
        return None
    letter, named, arrow = len(key) == 1, bool(m["letter"] or m["key"]), said in ARROWS
    if key.isdigit() and not held and not m["verb"]:
        return None                             # "one key": he counts keys, or talks about one
    if letter and (not held and not named or held == ["shift"]) or m["letter"] and not letter or said == "a" and m["key"] and not m["letter"] and "the a " not in t:
        return None                             # "press a" may be the beginning of anything, "press a key" is any of them, and a capital letter is written, not pressed
    if (*sorted(held), key) in chords.WINDOWS:
        return None                             # these belong to Windows. The planner has steps for what they do
    sure = bool(named or held or times or "arrow" in said)          # then it can be no button
    if not m["verb"] and not (held or m["key"] or t in ALONE or times and key not in VAGUE and not arrow):
        return None
    if m["verb"] not in ("press", "hit") and not sure and (arrow or key in VAGUE):
        return None                             # "click left" is the mouse
    keys = "+".join([x for x in ("ctrl", "alt", "shift") if x in held] + [key])
    return dict(keys=keys, times=times, verb=m["verb"], name=said, sure=sure, loose=key in VAGUE and not sure)


def say(keys):
    """A key as one says it."""
    *held, last = keys.split("+")
    last = dict(pageup="Page up", pagedown="Page down", up="Up" if held else "the up arrow", down="Down" if held else "the down arrow", left="Left" if held else "the left arrow", right="Right" if held else "the right arrow").get(last, last.capitalize())
    return " ".join([dict(ctrl="Control").get(x, x.capitalize()) for x in held] + [last])


def often(n):
    return "" if n == 1 else " twice" if n == 2 else f" {n} times"


def at(window):
    """The control with the keyboard, as far as the window says so."""
    return next((r for r in window.rows.values() if r.get("focused")), None)


class Keys:
    DO, PROMPT = {"keyboard"}, ""           # said in a few fixed ways, and the planner has a step of its own for keys

    def __init__(self, host):
        self.host, self.outcome, self.over = host, "", False

    # ---- his words --------------------------------------------------------
    def quick(self, text, window):
        t = " ".join(text.split())
        if len(t) > 70 or window is None:
            return None
        for act, (keys, rule) in EDITS.items():
            if rule.fullmatch(t):
                if act != "paste" and pilot.runs(window) or act == "save" and hasattr(window, "tap") or act == "all" and self.named(dict(name=t, keys="select all", verb="select", loose=False), window):
                    return None                 # ctrl+c ends what runs in a terminal, on a page ctrl+s saves the page itself, and a list can have a box of its own for all
                return dict(do="keyboard", act=act, **(dict(more=True) if " " not in t or act == "cut" else {}))           # "cut that" may be "cut that out"
        it = read(t)
        if not it or not it["sure"] and self.named(it, window):
            return None
        more = not it["times"] and (not it["verb"] or "+" not in it["keys"] or bool(MOVES.fullmatch(it["keys"])))         # "press tab" may go on: "three times", and "press control z" as well
        if not it["times"] and (act := BY_KEY.get(it["keys"])) and not pilot.runs(window) and (act != "save" or not hasattr(window, "tap")):
            return dict(do="keyboard", act=act, exact=True, **(dict(more=True) if more else {}))
        return dict(do="keyboard", act="press", keys=it["keys"], times=it["times"] or 1, **(dict(more=True) if more else {}))

    def named(self, it, window):
        """Is it a control he means and no key? "Press delete" is the button called Delete, if there is one. In a text box it is the key, and so is enter."""
        if not it["verb"]:
            return False
        menu = getattr((getattr(self.host, "addons", None) or {}).get("menuing"), "now", None)
        if menu and menu.kind != "rows" and menu.holds(window) and any(" ".join(words.clean(x)) in (it["name"], it["keys"]) for x in menu.names):
            return True                         # it was just read out to him: "press delete" is that entry, and not the key for what is selected
        try:
            getattr(window, "hasty", False) or getattr(window, "recent", window.read)()          # hasty: his ears ask, and cannot wait
        except pilot.Stop:                      # it cannot be read just now, so what is known of it has to do
            pass
        rows = list(window.rows.values())
        here = next((r for r in rows if r.get("focused")), None)
        if here and here["role"] in ("Edit", "ComboBox", "Document") and it["verb"] != "click" and (it["verb"] != "select" or here.get("value")):
            return False
        return it["loose"] or any(r["role"] in reflex.PRESSABLE and " ".join(words.clean(str(r.get("label") or ""))) in (it["name"], it["keys"]) for r in rows)

    # ---- the keys ---------------------------------------------------------
    def serve(self, step, window):
        self.outcome, self.over = "", False
        if window is None:
            raise Trouble("no window is open in front")
        act = step.get("act") or "press"
        try:
            return self.press(window, str(step["keys"]), int(step.get("times") or 1)) if act == "press" else self.edit(window, act, bool(step.get("exact")))
        except PermissionError as e:
            raise pilot.No(str(e))
        except pilot.His as e:                  # the long way tells him what to do, and waits for him
            raise pilot.Unsure(str(e))

    def told(self, step):
        return "Done"

    def one(self, window, keys):
        """One press, by the hands and with their questions. Gives whether the program showed anything of it, if that is known to be not so."""
        L = self.host.terppilot
        L.pressed, had, unseen = None, len(L.told), L.unseen         # he said it himself, so a second enter is no mistake of a brain
        L.act(dict(do="key", keys=keys), window)
        lost = [x for x in L.told[had:] if x.endswith(chords.UNKNOWN)]
        L.told[had:], L.unseen = [x for x in L.told[had:] if x not in lost], unseen           # written for the planner. He is told in words of his own
        return not lost

    def press(self, window, keys, n):
        """n times, as long as it is still the same thing. What it did is looked at afterwards."""
        L, most = self.host.terppilot, MANY if MOVES.fullmatch(keys) else SOME
        if n > most:
            raise Trouble(f"I press {say(keys)} {most} times at most in one go")
        page, firm = hasattr(window, "tap"), not MOVES.fullmatch(keys)
        L.check()
        if page or firm or keys.endswith("tab"):
            window.read()
        was, here, text = self.state(window), self.spot(window), self.text(window, keys)
        front, real, agreed, i, why, seen = self.front(), L.approve, [], 0, "", True

        def approve(what, chosen=(), *more):
            """One question for all of them. The hands ask again before each, and get the same yes as long as it is the same question."""
            if not L.card:                      # not about the key: Java's bridge is off there, and the like
                return real(what, chosen, *more)
            now = what, list(chosen)
            if agreed:
                if agreed[0] != now:
                    raise Other()
                return True
            if i:                               # he was not asked about the first ones, so this one has become something else
                raise Other()
            asks = what + (f", {n} times" if n > 1 else "")
            if n > 1:
                L.card = dict(L.card, what=asks, **({"head": f"{L.card['head'].rstrip('?')}, {n} times?"} if L.card.get("head") else {}))
            yes = real(asks, chosen, *more)
            agreed.extend([now] * bool(yes))
            return yes
        L.approve = approve
        busy, L.past.busy = L.past.busy, L.past.busy or text or bool(re.fullmatch(r"ctrl\+(?:shift\+)?[zy]", keys))        # what the program takes back itself is noted here, and an undo is nothing to undo
        try:
            for i in range(n):
                if i:
                    self.rest(.3 if keys.endswith("enter") else .12 if firm else .04)
                    why = self.changed(window, firm, here, front)
                    if why:
                        break
                seen = self.one(window, keys) and seen
            else:
                i = n
        except Other:
            if not i:
                raise Trouble("the window changed while I was asking you, so I pressed nothing")
            why = "it would do something else now"
        except pilot.Halt:
            L.report = f"Stopped. I had pressed {say(keys)}{often(i) or ' once'}." if i else ""
            raise
        except pilot.Stop as e:                 # the first ones are done, so he hears about them
            if not i:
                raise
            why = pilot.plain.why(e)
        finally:
            L.approve, L.past.busy = real, busy
            if text and i:
                self.note(window, keys, here)
        done = f"Pressed {say(keys)}{often(i)}"
        if why:
            return f"{done if i > 1 else done + ' once'}, then stopped: {why}."
        return self.after(window, keys, done, was, seen, page)

    def after(self, window, keys, done, was, seen, page):
        """What can be told about it."""
        L, self.outcome = self.host.terppilot, done + "."
        end = time.perf_counter() + (1.2 if keys in ("enter", "space") else .6)
        while True:
            if came := self.came(window):
                self.outcome = f"{done}. {came}"
                return None
            if not page:
                if seen and keys.endswith("tab"):
                    window.read()
                    self.outcome += self.where(window, was)
                return None if seen else f"I sent {say(keys)}, but nothing that I can see changed."
            try:
                window.read()
                if (same := self.state(window) == was) is False:
                    break
            except pilot.Stop:                  # another page is coming
                if not u.IsWindow(window.at["window_id"]):
                    continue
                return None
            if time.perf_counter() > end:
                break
            self.rest(.05)
        if L.pressed and keys in ("enter", "space") and L.pressed.complaint(window, "few"):
            return L.honest()
        self.outcome += self.where(window, was) if MOVES.fullmatch(keys) else ""
        r = at(window)
        quiet = window.blind or getattr(window, "canvas", None) or r and r["role"] in ("Edit", "ComboBox") and re.search(r"(?:up|down|left|right|home|end)$", keys)       # where the cursor stands in a text is not told
        return f"{done}, but nothing that I can see changed." if same and not quiet else None

    @staticmethod
    def came(window):
        """What came of it that ends all looking: the window closed, or waits for an answer."""
        hwnd = window.at["window_id"]
        if not u.IsWindow(hwnd):
            return "The window is closed."
        if u.IsWindowEnabled(hwnd):
            return ""
        asks = next((x for h in native.popups(hwnd) if (x := native.message(h)[0] or native.title(h))), "")
        return f"Now it asks: {short(asks, 140)}" if asks else "Now it waits for an answer."

    def where(self, window, was):
        """Where the keyboard is now, if it has moved: he may not see it."""
        r = at(window)
        if not r or (r.get("id"), r.get("label")) == was[0]:
            return ""
        name, kind = short(r.get("label") or r.get("hint") or "", 50), KINDS.get(r["role"], "part")
        kind = ("an " if kind[0] in "aeiou" else "a ") + kind
        return f" Now on {name}, {kind}." if name else f" Now on {kind} without a name."

    def state(self, window):
        """What a key can change. The first is where the keyboard is."""
        r = at(window) or {}
        return (r.get("id"), r.get("label")), r.get("value"), getattr(window, "url", ""), window.title, [(x.get("id"), x.get("label"), x.get("value"), x.get("selected"), tuple(x.get("at") or ())) for x in list(window.rows.values())[:200]]

    # ---- is it still the same ---------------------------------------------
    def spot(self, window):
        """Where enter and delete would go. The numbers of a normal window's controls move, so there the part of the window counts, and what the control is."""
        r = at(window) or {}
        if hasattr(window, "tap"):
            return r.get("id"), r.get("role"), r.get("label"), str(getattr(window, "url", "")).split("#")[0], getattr(window, "asks", "")
        return chords.focus(window.at["window_id"]), r.get("role"), r.get("label")

    def front(self):
        desk = self.host.desktop
        if callable(look := getattr(desk, "look", None)):
            look()
        return getattr(desk, "front", None)

    def changed(self, window, firm, here, front):
        """Why no further one is pressed, or nothing."""
        hwnd = window.at["window_id"]
        if not u.IsWindow(hwnd):
            return "the window is closed"
        if not u.IsWindowEnabled(hwnd):
            return "a message came up"
        if self.front() != front:
            return "another window came to the front"
        if firm:
            try:
                window.read()
            except pilot.Stop:
                return "the window changed"
            if self.spot(window) != here:
                return "the cursor is somewhere else now"
        return ""

    def rest(self, wait):
        """A moment for the program, in which "stop" is heard."""
        end = time.perf_counter() + wait
        while True:
            self.host.terppilot.check()
            if self.over:
                raise pilot.Halt()
            if (left := end - time.perf_counter()) <= 0:
                return
            time.sleep(min(left, .03))

    # ---- taking it back ---------------------------------------------------
    def text(self, window, keys):
        """Does this change a text that the program can put back itself?"""
        if not TEXT.fullmatch(keys) or pilot.runs(window):
            return False
        r = at(window)
        return r["role"] in ("Edit", "ComboBox", "Document") and not r.get("is_password") if r else not hasattr(window, "tap") and "EDIT" in native.kind(chords.focus(window.at["window_id"]) or 0).upper()

    def note(self, window, keys, here):
        """"Undo" right after it is the program's own undo, in the same box."""
        L, when = self.host.terppilot, time.time()

        def back():
            if not u.IsWindow(window.at["window_id"]):
                raise undo.Left("That window is closed.")
            window.read()
            if time.time() - when > SOON or self.spot(window) != here:
                raise undo.Left("The cursor or the text may be another one by now, so I left it. Say press control Z if you want that.")
            self.one(window, "ctrl+z")
        L.past.add("click", "Pressed Control Z to take that back.", back)

    # ---- copy, paste and the like -----------------------------------------
    def edit(self, window, act, exact=False):
        """The keys of EDITS, and whether they did what they are for. exact: he named the keys, so nothing else can be meant."""
        L, keys, hwnd, page = self.host.terppilot, EDITS[act][0], window.at["window_id"], hasattr(window, "tap")
        clip, held, name = u.GetClipboardSequenceNumber(), L.pressed, native.title(hwnd)
        box = not page and "EDIT" in native.kind(chords.focus(hwnd) or 0).upper()         # those are read afterwards, see chords.edit
        try:
            back = self.press(window, keys, 1)
        except pilot.Stop as e:
            if act == "copy" and "nothing to copy" in str(e):
                return self.nothing(held, exact)
            raise
        if act in ("copy", "cut"):
            if not self.until(lambda: u.GetClipboardSequenceNumber() != clip, .8):
                if act == "copy":
                    return self.nothing(held, exact)
                raise Trouble("nothing was cut. Select something first")
            self.outcome = "Copied." if act == "copy" else "Cut."
            return None
        if act == "save":
            new = native.title(hwnd)
            if came := self.came(window):
                self.outcome = came
            elif re.sub(r"\W", "", new) == re.sub(r"\W", "", name) and len(new) < len(name):        # the star that stands there until it is saved
                self.outcome = "Saved."
            elif back:
                return "I told it to save, but I cannot see whether it did."
            else:
                self.outcome = "Told it to save."
            return None
        if act == "all" and page:               # what is marked is no part of what a window tells by itself
            try:
                back = "" if self.host.system.selected(window) else "I told it to select everything, but I cannot see whether it did."
            except Exception:                   # without that part, or in a page that does not say
                back = "I told it to select everything, but I cannot see whether it did."
        if back:
            return re.sub("^(?:Pressed|I sent) Control V", "I pasted", back)
        if came := self.came(window):
            self.outcome = came
        elif page or box:
            self.outcome = dict(paste="Pasted.", all="Selected everything.", undo="Undone.", redo="Done again.")[act]
        else:                                   # the program was told, and nobody has seen more than that
            self.outcome = dict(paste="Told it to paste.", all="Told it to select everything.", undo="Told it to undo.", redo="Told it to redo.")[act]
        return None

    def nothing(self, held, exact):
        """"Copy that" with nothing marked can be the third line of a table: the planner finds out. "Press control C" can only be the keys."""
        if exact:
            raise Trouble("nothing was copied. Select something first")
        self.host.terppilot.pressed = held
        raise pilot.Unsure("nothing is selected, so it is not certain what he wants copied")

    def until(self, test, wait):
        end = time.perf_counter() + wait
        while not (ok := test()) and time.perf_counter() < end:
            self.rest(.03)
        return ok

    def stop(self):
        self.over = True

    def close(self):
        self.over = True
