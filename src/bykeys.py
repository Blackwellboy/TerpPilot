"""Show me how, with the keyboard: guide.py for whoever has no use for a pointer. One key or shortcut at a time, all of it in words.

It presses nothing. The guide's model only says which control is next and what to do with it; how to get there is put together here:

  window  the key the window itself names for that control: its shortcut, then its underlined letter
  guess   a shortcut the model knows. It is called a guess, never closes, deletes or sends anything, and is dropped when nothing came of it
  walk    Tab and the arrows. After each one the window says which control has the focus now, and he hears that before the next key

What could be lost if it went wrong is always walked to, so that he knows where he is before he presses. The drawing is still there
for whoever looks at it, but no line speaks of it.
"""
import re
import time

import chords
import effects
import guide
import narrate
import native
import page
import pilot

SHORTCUT, LETTER = 30006, 30007         # what the window calls the accelerator key and the access key of a control
RULES = guide.RULES + """

This user works with the keyboard alone and may not see the screen. All rules above hold, but:
- Never speak of a mouse, clicking, colours or where something is. Another part of the program turns your step into keys and tells him which control has the focus, so "act" stays click, type, choose, key, scroll or do.
- If you know a shortcut that does exactly this step in this very app, add "short":"ctrl+shift+n" to the step. He is told that it is a guess. Leave it out if you are not sure.
- Never answer with look or at: he cannot use a picture. If the control has no name here, say so with stuck.
- This is for this goal only. If the rules come again later without this part, that goal is for the mouse."""
WORDS = dict(ctrl="Control", shift="Shift", alt="Alt", win="Windows", enter="Enter", tab="Tab", escape="Escape", space="Space", backspace="Backspace", delete="Delete", insert="Insert", up="Up arrow", down="Down arrow",
             left="Left arrow", right="Right arrow", pageup="Page Up", pagedown="Page Down", home="Home", end="End", plus="Plus", minus="Minus")
LOSES = {"delete", "backspace", "f4", "w", "q", "enter"}                                   # with something held, these close, delete or send
PLAIN = {"Button", "SplitButton", "CheckBox", "RadioButton", "TabItem"}                    # Space presses these. The rest takes Enter
ROWS = {"TabItem", "ListItem", "DataItem", "TreeItem", "MenuItem", "RadioButton"}          # inside a group of these the arrows go from one to the next
BOXES = {"Edit", "Document", "Spinner"}
NOTHING = re.compile(r"nothing(?:s)? happen|(?:didnt|doesnt|wont|not) (?:work|do anything|open)")
CARE, MINE = "Careful, this can close, delete or send something.", "That key is my guess, the window does not name one."
TELLS = re.compile(r"\bpress(?:ing)? |\b(?:ctrl|control|strg|alt|shift|win|windows) ?[+-]", re.I)      # the model's own words name a key
HARMS = re.compile(r"\b(?:ctrl|control|strg|alt|shift)\b[ +-]+(?:\w+[ +-]+)?(?:delete|del|backspace|f4|w|q|enter)\b|\bpress(?:ing)? (?:the )?(?:delete|del|backspace|enter|return)\b|\bwin(?:dows)? ?[+-]", re.I)
BLIND = "This window does not tell me the names of what is in it, so I can't lead you there with the keyboard."
ROUND = "That went all the way round without getting to"


def steps(keys):
    """ "Alt, H, B" as three presses, "Ctrl+Shift+S" as one. Nothing if it cannot be read, or if it is a letter alone: that one would be typed."""
    out = []
    for x in re.split(r"\s*,\s*(?=.)|(?<![+\s])\s+(?=ctrl|strg|alt)", re.split(r"\s+(?:or|oder|ou|o)\s+", str(keys or "").strip(), flags=re.I)[0], flags=re.I):
        it = (frozenset(), "alt") if x.casefold() == "alt" else chords.read(x)
        if not it:
            return []
        out.append(it)
    held, last = out[0]
    return [] if len(last) == 1 and not held & {"ctrl", "alt", "win"} else out


def spoken(keys):
    """ "Control Shift S", or "Alt, then H, then B"."""
    say = lambda x: WORDS.get(x, x.upper())
    return ", then ".join(" ".join([*(say(k) for k in ("ctrl", "alt", "shift", "win") if k in held), say(last)]) for held, last in steps(keys) or [chords.read(keys) or (frozenset(), str(keys))])


def loses(keys):
    """Could this shortcut close, delete or send something?"""
    return any(last in LOSES and (held or last in ("delete", "backspace")) or "win" in held or {"ctrl", "alt"} <= held or (held, last) == ({"alt"}, "space") for held, last in steps(keys))


def pressed(keys, seen):
    """Has he pressed all of it within a second? An "s" in his text is no Ctrl+S. Only the keys he was just told to press are looked at. seen: when each was last down."""
    presses = [[*(17 if k == "ctrl" else 16 if k == "shift" else 18 if k == "alt" else 91 for k in held), chords.CODES.get(last) or (18 if last == "alt" else ord(last.upper()) if re.fullmatch(r"[a-z0-9]", last) else 0)]
               for held, last in steps(keys) or [chords.read(keys)]]
    for code in {x for codes in presses for x in codes if x}:
        if native.since(code, "bykeys", guide.u.GetAsyncKeyState):
            seen[code] = time.perf_counter()
    now = time.perf_counter()               # one after the other takes longer: a "b" in his text is no "Alt, H, B" either
    return all(code in seen and now - seen[code] < (1 if codes is presses[-1] else 6) for codes in presses for code in codes)


def called(r):
    """ "the Save button"."""
    kind = "box" if r.get("is_password") else narrate.KINDS.get(r["role"], "button" if r["role"] == "SplitButton" else "part")
    name = narrate.short(r.get("label") or r.get("hint") or "", 50)
    return f"the {name}" + ("" if name.casefold().endswith(kind) else f" {kind}") if name else f"a {kind} without a name"


class ByKeys(guide.Lesson):
    rules = RULES
    pictures = False

    def __init__(self, *a, **more):
        self.stood, self.passing, self.came, self.went = None, None, 0.0, []       # stood: the control he was last told he is on; went: where Tab has been in this step
        super().__init__(*a, **more)

    # ---- where he is ------------------------------------------------------
    def mark(self):
        """In a browser its own buttons and menus count as well: guide.py looks for the focus in the page only."""
        m = super().mark()
        if m["cursor"] is None:
            m["cursor"] = next((r["id"] for r in self.sight.extra if r.get("focused")), None)
        return m

    def focused(self):
        """The control that had the focus at the last look."""
        return next((r for r in [*self.sight.body, *self.sight.extra] if r["id"] == self.here["cursor"]), None)

    def spot(self):
        """The control that really has the focus, read again if it has moved on since."""
        r = self.focused()
        try:
            if r and r["el"].GetCurrentPropertyValue(page.FOCUS):
                return r
        except page.comtypes.COMError:
            pass
        self.look()
        return self.focused()

    def own(self, r, which):
        """The key that the window itself names for this control."""
        try:
            keys = r["el"].GetCurrentPropertyValue(which)
        except page.comtypes.COMError:
            return ""
        return keys if isinstance(keys, str) and steps(keys) else ""

    # ---- what to press ----------------------------------------------------
    def careful(self, s):
        """guide.py asks for the line of a step here. Where he is comes first, then one thing to press."""
        s.told, s.slow, s.round, s.f6, s.hit, s.heard = s.say, False, 0, False, 0, None
        super().careful(s)
        s.alarm = guide.WARN.get(s.warn) or (self.alarm(s.row) if s.row and (s.act == "click" or s.act == "key" and s.row["role"] not in BOXES) else "")
        s.warn = s.warn or next((k for k, x in guide.WARN.items() if x == s.alarm), None)
        self.went = [self.here["cursor"]]
        return self.line(s)

    def alarm(self, r):
        """What to warn of before this control is pressed. guide.py knows it of buttons; a link can delete as well, and what needs his yes for another reason gets a warning too."""
        name = r.get("label") or ""
        if not (r["role"] in ("Button", "SplitButton", "MenuItem") and pilot.risky(name) or r["role"] == "Hyperlink" and len(name.split()) < 4 and (effects.effect(name) or pilot.LINK_DOES.search(name))):
            return ""
        s = guide.Step({})
        s.act, s.warn, s.row, s.say = "click", None, dict(r, role="Button"), ""
        super().careful(s)
        return guide.WARN.get(s.warn, CARE)

    @staticmethod
    def told(s):
        """The step in the model's own words. A key in them is a guess like any other."""
        if not TELLS.search(s.told):
            return s.told
        return (f"{s.alarm or CARE} " if s.alarm or HARMS.search(s.told) else "") + f"{s.told} {MINE}"

    def line(self, s):
        here = self.focused()
        self.stood = self.passing = self.here["cursor"]
        s.via, s.press = "", ""
        at = (f"You are {'in' if here['role'] in BOXES else 'on'} {called(here)}. " if here else "I can't read where the focus is. ")
        if not s.row:
            if s.act == "scroll":
                return self.press(s, "pageup" if s.way == "up" else "pagedown", "walk", at + "Press {}.")
            return at + (self.guess(s, s.keys) if s.act == "key" and chords.read(s.keys) else self.told(s))
        if here and here["id"] == s.row["id"]:
            return at + self.there(s)
        return at + self.towards(s, here)

    def press(self, s, keys, way, text):
        """Notes what he is told to press, so that nothing he pressed before counts."""
        s.via, s.press, s.keyed = way, keys, {}
        pressed(keys, {})
        return text.format(spoken(keys))

    def guess(self, s, keys):
        here, care = self.focused(), s.alarm
        if not care and steps(keys) in ([(frozenset(), "enter")], [(frozenset(), "space")]):       # these press what has the focus. Enter in a box often sends what is in it
            care = CARE if not here else self.alarm(here) or (CARE if "enter" in spoken(keys).casefold() and here["role"] in BOXES and not pilot.SEARCHY.search(here.get("label") or "") else "")
        care = care or (CARE if loses(keys) or not steps(keys) else "")      # a letter or a sign alone does whatever that program likes: # deletes a mail
        return f"{care} ".lstrip() + self.press(s, keys, "guess", "Press {}. " + MINE)

    def there(self, s):
        """The control has the focus."""
        r = s.row
        if r.get("is_password"):
            return "Type your password. I do not read it."
        if s.act in ("type", "choose") and (s.act == "type" or not s.text):
            return f"Type: {s.text}" if s.text else self.told(s)
        if s.act == "choose" and s.text:
            s.heard = self.sight.value_of(r)
            return (f"It says {narrate.short(s.heard, 50)}. " if s.heard else "") + f"Press Down arrow until it says {s.text}. I tell you what it says after each one."
        if s.act == "key":
            return self.guess(s, s.keys) if chords.read(s.keys) else self.told(s)
        if r["role"] in BOXES:
            return "That is the one."
        return f"{s.alarm} ".lstrip() + self.press(s, "alt+down" if r["role"] == "ComboBox" else "space" if r["role"] in PLAIN else "enter", "on", "Press {}.")

    @staticmethod
    def beside(one, other):
        a, b = one.get("at"), other.get("at")
        return bool(a and b and abs((a[1] + a[3]) - (b[1] + b[3])) < b[3] - b[1])

    def towards(self, s, here):
        """The control is somewhere else. A key the window names, then a guess, then one key nearer."""
        r, name = s.row, called(s.row)
        menu = r["role"] == "MenuItem" and here and here["role"] == "MenuItem"           # in an open menu its shortcuts rest
        if not s.slow and not s.alarm and not menu:
            for which in (SHORTCUT, LETTER):
                if (keys := self.own(r, which)) and not loses(keys):
                    return self.press(s, keys, "window", "Press {}. " + (f"The window names that key for {name}." if which == SHORTCUT else f"That is the window's own letter for {name}."))
            if s.act == "click" and steps(s.short) and not loses(s.short):
                return self.press(s, s.short, "guess", "Try {}. " + f"I think that is for {name}, but it is my guess: the window does not name a key.")
        if s.round == 1 and not s.f6:
            s.f6 = True
            return f"{ROUND} {name}. " + self.press(s, "f6", "walk", "Press {}, that often goes to the next part of a window.")
        if s.round > 1:
            return f'{ROUND} {name}. You can say "do it for me".'
        order = [x["id"] for x in [*self.sight.body, *self.sight.extra]]
        after = not here or here["id"] not in order or r["id"] not in order or order.index(r["id"]) > order.index(here["id"])
        if here and here["role"] == r["role"] and r["role"] in ROWS:
            key = ("right" if after else "left") if self.beside(here, r) else ("down" if after else "up")
        elif r["role"] == "MenuItem" and not r.get("web"):       # the menu bar, or a menu that is open already
            key = "f10" if any(x is not r and x["role"] == "MenuItem" and self.beside(x, r) for x in self.sight.body) else "down"
        else:
            key = "tab" if after else "shift+tab"
        return self.press(s, key, "walk", f"We want {name}. Press " + "{}.")

    # ---- did he do it? ----------------------------------------------------
    def judge(self, s, touch, fresh):
        here, was = self.here, s.was
        s.tabbed = True                         # that the focus came by presses nothing
        if (here["url"], here["title"]) == (was["url"], was["title"]) and here["cursor"] != was["cursor"]:       # walking about is no step, nor is what the arrows select on the way
            state = {i: x for i, x in here["state"].items() if self.sight.rows.get(i, {}).get("role") in ROWS and i != (s.row or {}).get("id")}
            s.was = was = dict(was, cursor=here["cursor"], state={**was["state"], **state})
        if touch and touch["focus"] and not was["touch"]["focus"]:
            s.was = dict(was, touch=dict(was["touch"], focus=True))
        if touch and touch["focus"] and s.act == "click" and s.row["role"] in BOXES:
            return "sure"
        now = time.perf_counter()
        if s.via in ("on", "window", "guess") and s.press and not s.hit and pressed(s.press, s.keyed):
            s.hit = now
        if s.hit and s.act == "click" and not s.pressed and (s.via == "on" and (not touch or touch["focus"]) or s.via == "window" and now - s.hit > .5 and touch and not touch["focus"]):
            s.pressed = s.hit                   # a letter may only have brought the focus there: then it is not pressed yet
        said = super().judge(s, touch, fresh)
        if s.act == "choose" and said == "else" and touch and touch["focus"]:
            return None                         # he is on his way through the list
        if not said and s.via == "on" and s.act == "click" and s.hit and not s.pressed and now - s.hit > .5:
            s.hit, s.keyed = 0, {}              # the focus was elsewhere by then: it may have hit that instead, so the brain looks
            return "maybe"
        if not said and s.via == "guess" and s.hit and now - s.hit > 1.5:
            s.hit, s.slow = 0, True             # nothing shows that the guess did anything
            return "maybe"
        return said

    def watch(self):
        super().watch()
        s, now = self.step, time.perf_counter()
        if s and self.hidden and s.press:       # what he presses in another window is not for this step
            s.keyed, s.hit = {}, 0
            pressed(s.press, {})
        if not s or not self.open or self.hidden or self.lending is s:
            return
        here = self.here["cursor"]
        if s.act == "choose" and s.row and here == s.row["id"] == self.stood and s.last != s.heard and now - s.typed > .4:
            s.heard = s.last
            self.tell_him(f"It says {narrate.short(s.last or 'nothing', 50)}. We want {s.text}. Press Down arrow, or Up arrow if it is above.")
        if here == self.stood:
            self.passing = here
        elif here != self.passing:              # he may hold Tab down, so only where it comes to rest is told
            self.passing, self.came = here, now
            if s.via == "walk" and here is not None:
                if len(set(self.went)) > 2 and here == self.went[0]:
                    s.round, self.went = s.round + 1, []
                self.went.append(here)
        elif now - self.came > (.3 if here is not None else 1):
            s.typed = now                       # he is busy, not stuck
            self.tell_him(self.line(s))

    def tell_him(self, line):
        self.host.push(t="guide", do="hint", n=self.no, say=line, done=False)
        self.speak(line)
        self.host.log("guide", do="focus", n=self.n)

    def help(self, s):
        """Nothing has come of it. What a key did not do, walking may."""
        touch = self.touch(s)
        if touch and touch["grey"] and s.act == "click":
            return super().help(s)
        s.hinted = True
        s.slow = s.slow or s.via in ("window", "guess")
        self.tell_him(self.line(s))

    def order(self, act, text=""):
        s = self.step
        if s and act == "again":
            return self.tell_him(self.line(s))
        if s and act == "says" and s.via in ("window", "guess") and NOTHING.search(text):
            return self.help(s)
        super().order(act, text)

    # ---- what has no name -------------------------------------------------
    def ask(self, what, picture=False, urgent=False):
        if picture or self.sight.blind:
            return self.finish(BLIND, False)
        super().ask(what, picture, urgent)

    def show(self, s, row, aside=""):
        if s.at:
            return self.finish(BLIND, False)
        self.spot()
        super().show(s, self.sight.rows.get(row["id"], row) if row else row, aside)
        s.say = getattr(s, "told", s.say)       # what the step is for, and not where he was then: this is what the model is told about it later
