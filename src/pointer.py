"""His mouse, moved by voice: "move the mouse left", "up a little", "right 200", "to the top right corner". "Mouse left" goes on until he says stop, and
hears faster, slower, other way and down meanwhile. Then "click", "double click", "right click", "drag from here" and "drop it here". "Where is the mouse" tells
what lies under it.

Only the pointer itself is moved here, which presses nothing. A press where it stands is weighed like one on a square of the grid (digits.py) or like a drag
(strokes.py): by the control or the words that lie there, and he is asked about the same things as ever. A bare "click" counts only shortly after the mouse was
moved this way. The moment a hand moves the mouse it is his again. No model is asked for any of it.
"""
import math
import os
import re
import time

import carry
import digits
import effects
import gaming
import glide
import handover
import native
import reflex
import words
from draw import frame
from glide import Glide, Mouse, let_go, on, screen_at, screen_named, spot_in, travel, whereabouts
from pc import Declined, Trouble
from pilot import BOXES, FIRST, His, No, STRONG, Stop, Unsure, runs

WARM = 20               # seconds after a word about the mouse in which a bare "click" is about it as well
HOLDS = 120             # seconds for which "drag from here" waits for "drop it here"
STEP, LITTLE, LOT = 100, 25, 400            # points: "left", "left a little", "left a lot"
WAYS = dict(left=(-1, 0), right=(1, 0), up=(0, -1), down=(0, 1))

MOUSE = r"(?:(?:the|my) )?(?:mouse(?: pointer| cursor| arrow)?|pointer)"
MOVES = r"(?:move|nudge|push|bring|slide|shift|put|take|send|get)"
WAY = r"(?:(?:over |further |more )?(?:to the )?(?:left|right|up|down)(?:wards?)?)"
WAYS_2 = rf"{WAY}(?: and {WAY}| (?:left|right))?"
NUMBER = r"(?:\d{1,4}|(?:(?:a|and|hundred|" + "|".join(words.DIGITS) + r")\b ?)+)"
UNIT = r"(?:pixels?|points?|px|inch(?:es)?|centimet(?:er|re)s?|cm)"
MUCH = rf"(?:(?:just )?(?:a (?:little|tiny|small)?(?: ?bit)?(?: more)?|slightly|a touch|a lot(?: more)?|way|far|half (?:a|the) screen|{NUMBER} ?{UNIT}?))"
ONE = rf"(?:{MUCH} )?{WAYS_2}(?: {MUCH})?"
PATH = re.compile(rf"(?P<a>{MUCH} )?(?P<way>{WAYS_2})(?P<b> {MUCH})?")
PARTS = re.compile(rf"(?P<one>{ONE})(?: (?:and|then|and then) (?P<two>{ONE}))?")
MOVE = re.compile(rf"(?:{MOVES} )?{MOUSE} (?P<how>.+)")
GLIDE = re.compile(rf"(?:(?:keep|start|continue) (?:moving|gliding|sliding) {MOUSE}|keep {MOUSE} (?:going|moving|gliding)|glide {MOUSE}|{MOVES} {MOUSE}(?= .+ (?:until|till) )|{MOUSE})"
                   rf" (?P<way>{WAYS_2})(?: (?:until|till) i (?:say|tell you to) stop)?")
TO = re.compile(r"(?:over |back )?(?:in|into|to|at) (?P<where>.+)")
SPOT = re.compile(r"(?:the )?(?:very )?(?:(?P<mid>middle|center|centre)|(?P<v>top|bottom|upper|lower) (?P<h>left|right|middle|center|centre)(?: corner)?|(?P<side>left|right|top|bottom)(?: (?:edge|side|border))?)(?: (?:of|in|on) (?P<of>(?:the|this|my) (?:screen|window|monitor|page)))?")
SCREEN = re.compile(r"(?:the |my )?(?P<which>other|next|left|right|main|first|second|third|fourth|1st|2nd|3rd) (?:screen|monitor|display)|(?:screen|monitor|display) (?:number )?(?P<n>\w+)")
THEN = re.compile(r"(?P<first>.+?) and(?: then)? (?P<then>(?:left |right |double |middle )?click)(?: there| it)?")
CLICK = r"(?P<which>left |right |double |middle )?click"
PRESS = re.compile(rf"{CLICK}(?P<here> here| there| it| that| on it| right here| where (?:the |my )(?:mouse|pointer) is| (?:the|with the|with my) mouse)?|(?:mouse|pointer) (?P<way>(?:right |double |middle )?)click|(?:press|click) the (?P<button>left|right|middle) (?:mouse )?button")
# Not "drag this here": that begins and ends where his mouse was at these two words, see pointat.py
DRAG = re.compile(r"(?:start (?:to drag|dragging|a drag)|drag(?: (?:it|this|that)(?! (?:right )?here))?)(?P<here> (?:from )?(?:right )?here| from there| from where the (?:mouse|pointer) is)?|(?:pick|grab) (?:it|this|that)(?: up)?(?P<up> here)?")
DROP = re.compile(r"(?:drop|release|let go(?: of)?)(?: (?:it|this|that))?(?: (?:right )?(?:here|there))?")
UNDRAG = re.compile(r"(?:cancel|forget|never ?mind|stop) (?:the |that )?drag(?:ging)?|don't drop (?:it|that)")
WHERE = re.compile(rf"(?:where (?:is|are)|where's|where did|find|show me|locate) {MOUSE}(?: (?:right )?now| go| at)?|what(?: is|'s) (?:(?:right )?(?:under|below|at) {MOUSE}|{MOUSE} (?:on|over|pointing at))(?: (?:right )?now)?")
MORE = re.compile(r"(?P<little>a (?:little|tiny)?(?: ?bit)? ?(?:more|further))|(?:some )?more|further")
FAST = re.compile(r"(?:go |a (?:bit|little) |much )?(?P<how>faster|quicker|slower)")
TURN = re.compile(r"(?:go )?(?:the )?(?:other|opposite) (?:way|direction)(?: round)?|turn around|(?:go )?back|reverse")
LEADS = re.compile(r"^(?:(?:now|then|and|go|move|okay|ok) )+")


# ---- his words, without a window ----------------------------------------------
def much(text, scale=1.0):
    """How many pixels "a little" or "200" are, or nothing. scale: so that it looks the same on every monitor."""
    t = (text or "").strip().removeprefix("just ")
    if not t:
        return STEP * scale
    if "screen" in t:
        return "half"
    if re.match(r"a lot|way$|far$", t):
        return LOT * scale
    if m := re.fullmatch(rf"({NUMBER}) ?({UNIT})?", t):
        n = digits.number(m[1].strip()) if not m[1].isdigit() else int(m[1])
        unit = m[2] or ""
        if n and (unit or n >= 5):                      # "left two" is no way that anybody means
            return n * scale * (96 if unit.startswith("inch") else 37.8 if unit.startswith("c") else 1)
        if n is not None or m[2]:
            return None
    return LITTLE * scale if re.match(r"a (?:little|tiny|small|bit|touch)|slightly", t) else None


def ways(text):
    """"up and to the left": (-1, -1). Nothing for "left and right"."""
    found = [WAYS[x] for x in re.findall(r"left|right|up|down", text)]
    x, y = sum(f[0] for f in found), sum(f[1] for f in found)
    return (x, y) if abs(x) + abs(y) == len(found) and max(abs(x), abs(y), 0) == 1 else None


def path(text):
    """"left 100 and up a little": [((-1, 0), "100"), ((0, -1), "a little")], or nothing."""
    m, out = PARTS.fullmatch(text), []
    for part in filter(None, m.groups() if m else ()):
        p = PATH.fullmatch(part)
        if not p or p["a"] and p["b"] or not (way := ways(p["way"])) or much(p["a"] or p["b"]) is None:
            return None
        out.append((way, (p["a"] or p["b"] or "").strip()))
    return out


def number_of(text):
    return dict(first=1, second=2, third=3, fourth=4).get(text) or (int(n) if (n := (words.numbers(text) or [""])[0][:1]).isdigit() else None)


def place(text):
    """"the top right corner of the window": where that is, as parts of the screen or the window, or a screen. Nothing for anything else."""
    if m := SCREEN.fullmatch(text):
        n = number_of(m["n"] or m["which"])
        return dict(screen=n or m["which"]) if n or m["which"] in ("other", "next", "left", "right", "main") else None
    if not (m := SPOT.fullmatch(text)) or m["side"] and not re.search(r"\b(?:edge|side|border|top|bottom)\b", text):       # "to the left" is a way
        return None
    x = dict(left=0, right=1).get(m["h"] or m["side"], .5)
    y = dict(top=0, upper=0, bottom=1, lower=1).get(m["v"] or m["side"], .5)
    return dict(at=[None if m["side"] in ("top", "bottom") else x, None if m["side"] in ("left", "right") else y], of="window" if re.search("window|page", m["of"] or "") else "screen")


def said(t, warm=False, gliding=False, dragging=False):
    """The step these words mean, or nothing. t: his words without politeness. warm: the mouse was spoken of just now."""
    def step(act, more=False, **what):
        return dict(do="pointer", act=act, **what, **(dict(more=True) if more and not gliding else {}))        # more: he may go on. While it glides every moment counts
    if gliding:
        go = LEADS.sub("", t)
        if m := FAST.fullmatch(t):
            return step("pace", how="slower" if m["how"] == "slower" else "faster")
        if TURN.fullmatch(t):
            return step("turn")
        if re.fullmatch(WAYS_2, go) and (way := ways(go)):
            return step("glide", way=way)
        if words.is_enough(t) or re.fullmatch(r"stop (?:the |my )?(?:mouse|pointer)", t):
            return step("stop")
    if m := THEN.fullmatch(t):
        first = said(m["first"], warm, gliding, dragging)
        return dict({k: v for k, v in first.items() if k != "more"}, then=kind(m["then"])) if first and first["act"] in ("move", "place") else None
    if WHERE.fullmatch(t):
        return step("where", True)
    if (m := PRESS.fullmatch(t)) and (warm or gliding or dragging or m["way"] is not None or m["button"] or re.search(r"here|mouse|pointer", m["here"] or "")):
        return step("press", True, how=kind(m["button"] or m["way"] or m["which"] or ""))
    if dragging and UNDRAG.fullmatch(t):
        return step("undrag")
    if dragging and DROP.fullmatch(t):
        return step("drop")
    if (m := DRAG.fullmatch(t)) and (m["here"] or m["up"] or warm or gliding):
        return step("drag", True)
    if (m := GLIDE.fullmatch(t)) and (way := ways(m["way"])):
        return step("glide", t.split()[-1] != "stop", way=way)
    how = m["how"] if (m := MOVE.fullmatch(t)) else re.sub(r"^(?:(?:go|move) )?(?:it )?", "", t) if warm or gliding or dragging else ""
    if (to := TO.fullmatch(how)) and (spot := place(to["where"])) and (m or re.search(r"\b(?:corner|edge)$", t)):
        return step("place", True, **spot)
    if (steps := path(how)) and (m or all(x for _, x in steps)):         # without "the mouse" it takes the way and how far
        return step("move", True, path=steps)
    if (warm or dragging) and (m := MORE.fullmatch(t)):
        return step("more", little=bool(m["little"]))
    return None


def kind(text):
    return next((x for x in ("right", "double", "middle") if x in text), "left")


# ---- the add-on -------------------------------------------------------------------
PLAIN = dict(Button="the button", SplitButton="the button", Hyperlink="the link", Edit="the box", ComboBox="the list", CheckBox="the tick box", RadioButton="the choice", TabItem="the tab", MenuItem="the menu entry", Slider="the slider", Image="the picture", Icon="the picture")
EXACT = {"Edit", "Document"}         # where in it he clicks makes a difference


def box_of(row):
    f = row.get("frame")
    return tuple(row["at"]) if len(row.get("at") or ()) == 4 else (f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]) if f else None


def there(rows, x, y):
    """What lies at this point, the smallest first."""
    hits = [(b, i, r) for i, r in rows if (b := box_of(r)) and b[0] <= x < b[2] and b[1] <= y < b[3]]
    return [(i, r) for b, i, r in sorted(hits, key=lambda h: (h[0][2] - h[0][0]) * (h[0][3] - h[0][1]))]


def entry(window, hits):
    """In a folder window a file is the whole line, and not the column that the mouse happens to be on."""
    files = [h for h in hits if h[1]["role"] in ("ListItem", "DataItem")] if native.kind(window.at["window_id"]) == "CabinetWClass" else []
    return files[-1:] or hits


def name_of(row):
    return " ".join(str(row.get("label") or "").split())[:120]


class Pointer:
    DO = {"pointer"}
    WHOLE = True            # "right there" ends a glide, and without the "there" it would be a way to go
    PROMPT = ""             # said in a few fixed ways, and none of them needs a model

    def __init__(self, host, mouse=None):
        self.host, self.mouse, self.eye = host, mouse or Mouse(), digits.Digits(host)        # eye: weighs a press on a place as it does for the grid. It shows nothing itself
        self.spoken, self.held, self.last, self.outcome = 0.0, None, None, ""        # when the mouse was last spoken of; where a drag begins; the last move

    # ---- his words
    def quick(self, text, window):
        t = time.monotonic()
        if on() and words.is_enough(text):
            return dict(do="pointer", act="stop")
        if len(plainly := reflex.plain(text)) > 200:        # no way to move a mouse is that long
            return None
        if words.clean(text)[:1] == ["no"] and MORE.fullmatch(plainly):         # "no more" is not "more"
            return None
        return said(plainly, t - self.spoken < WARM, on(), bool(self.dragging()))

    def dragging(self):
        return self.held if self.held and time.monotonic() - self.held["since"] < HOLDS else None

    def told(self, step):
        return "Done"

    def around(self):
        return f"He is dragging {self.held['name'] or 'something'} with the mouse by voice, and it drops when he says: drop it here." if self.dragging() else ""

    # ---- what he asked for
    def serve(self, step, window):
        self.outcome, act = "", step.get("act")
        moves = act in ("glide", "pace", "turn")
        if not moves:
            let_go()
        try:
            back = getattr(self, "do_" + str(act))(step, window)
            if step.get("then"):
                self.host.terppilot.check()
                back = self.do_press(dict(how=step["then"]), window)
            return back
        except Declined as e:
            raise No(str(e))
        except PermissionError as e:
            raise No(str(e))
        except His as e:                        # the long way tells him what to do, and waits for him
            raise Unsure(str(e))
        finally:
            self.spoken = time.monotonic()
            if rests := getattr(self.host, "addons", {}).get("dwell"):
                rests.settle()                  # where a word has put the mouse, resting there is no click

    def free(self):
        """In a game the mouse is the game's."""
        gaming.keys_free()

    def flash(self):
        """A ring around it for a moment."""
        x, y = self.mouse.where()
        r = 22 * screen_at(self.host.screens(), x, y)["scale"]
        try:
            self.host.draw.touch((x - r, y - r, x + r, y + r))
        except Exception:                       # looks only
            pass

    def go(self, x, y):
        self.free()
        was = self.mouse.where()
        got = self.mouse.put(x, y)
        self.flash()
        if math.dist(got, (x, y)) > 3:
            raise Trouble("another program keeps the mouse where it is")
        return got != was

    def do_move(self, step, window):
        screens = self.host.screens()
        x, y = self.mouse.where()
        s = screen_at(screens, x, y)
        for way, far in step["path"]:
            far = much(far, s["scale"])
            by = (s["w"] / 2, s["h"] / 2) if far == "half" else (far, far)
            x, y = travel(screens, x, y, way[0] * by[0], way[1] * by[1])
        if not self.go(x, y):
            self.outcome = "The mouse is at the edge of the screen already."
            return
        self.last = step["path"][-1]
        names = [" and ".join(n for n, d in WAYS.items() if d[0] and d[0] == way[0] or d[1] and d[1] == way[1]) for way, _ in step["path"]]
        self.outcome = f"Moved the mouse {' and '.join(names)}."

    def do_more(self, step, window):
        if not self.last:
            raise Trouble("say which way, left, right, up or down")
        way, far = self.last
        return self.do_move(dict(path=[(way, "a little" if step.get("little") else far)]), window)

    def do_place(self, step, window):
        screens = self.host.screens()
        x, y = self.mouse.where()
        s = screen_named(screens, step["screen"], x, y) if "screen" in step else screen_at(screens, x, y)
        if step.get("of") == "window":
            if window is None:
                raise Trouble("no window is open in front")
            box = frame(window.at["window_id"])
            s = screen_at(screens, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
        else:
            box = s["x"], s["y"], s["x"] + s["w"], s["y"] + s["h"]
        x, y = spot_in(box, step.get("at") or (.5, .5), x, y, 10 * s["scale"])
        z = screen_at(screens, x, y)            # a window can hang over the edge
        x, y = min(max(x, z["x"]), z["x"] + z["w"] - 1), min(max(y, z["y"]), z["y"] + z["h"] - 1)
        self.go(x, y)
        self.outcome = f"The mouse is {whereabouts(screens, x, y)}."

    def do_glide(self, step, window):
        self.free()
        way = tuple(step["way"])
        if on():
            glide.now.way = way                       # only another way: it does not stand still for that
        else:
            Glide(self.mouse, self.host.screens(), way, lambda why: self.host.push(t="note", text=why))
        if getattr(self.host.terppilot, "halted", False):       # "stop" just as it began
            let_go()
        self.last, self.outcome = (way, ""), "The mouse is moving until you say stop."

    def do_pace(self, step, window):
        if not on():
            raise Trouble("the mouse is not moving")
        glide.now.change(step.get("how"))
        self.outcome = step.get("how", "").capitalize() + "."

    def do_turn(self, step, window):
        if not on():
            raise Trouble("the mouse is not moving")
        glide.now.way = way = -glide.now.way[0], -glide.now.way[1]
        self.last, self.outcome = (way, ""), "The other way."

    def do_stop(self, step, window):
        self.outcome = "The mouse stands still."

    # ---- what lies under it
    def under(self, window):
        """The window the mouse is over, and where. Another one than the one in front is found among the open ones, so that nothing goes to the wrong one."""
        x, y = self.mouse.where()
        top, owner = self.mouse.over(x, y)
        here = window and window.at["window_id"]
        if not top:
            return None, x, y
        return window if here in (top, owner) and here else self.host.desktop.known(top) or owner and self.host.desktop.known(owner) or None, x, y

    def target(self, window):
        """The same for a press: that window in front, and only one that may be touched."""
        found, x, y = self.under(window)
        if found is None:
            raise Trouble("the mouse is not on a window that I can press something in")
        self.allowed(found)
        if not window or found.at["window_id"] != window.at["window_id"]:
            at = found.at["window_id"]
            found = self.host.desktop.front_of(dict(found.at, app_name=getattr(found, "app", "")))
            if at not in self.mouse.over(x, y):
                raise Trouble("another window came over that spot, so nothing was pressed")
            self.host.terppilot.window = found          # so that a question names the right place
        return found, x, y

    def rows(self, window):
        """What the window shows now, as (number, control)."""
        if hasattr(window, "tap"):
            window.steady()
            return [(r["id"], r) for r in window.body] + [(i, r) for i, r in window.rows.items() if not r.get("web")]
        window.read()
        return list(window.rows.items())

    def do_where(self, step, window):
        found, x, y = self.under(window)
        self.flash()
        place_ = f"The mouse is {whereabouts(self.host.screens(), x, y)}"
        if found is None or gaming.closed(found.at["window_id"]):
            return place_ + "."
        what = self.describe(found, x, y)
        title = " ".join(str(getattr(found, "title", "") or native_title(found)).split())[:60]
        return place_ + (f", on {what}" if what else "") + (f", in {title}" if title else "") + "."

    def describe(self, window, x, y):
        try:
            sight = self.eye.sight(digits.Shown(window, None), True)
            hits = entry(window, there([(None, r) for r in list(sight.rows.values()) + [r for r in sight.body if r["role"] == "Text"]], x, y))
            if not hits and not getattr(window, "painted", None):
                window.look()
            hits = hits or there((getattr(window, "painted", None) or {}).items(), x, y)
        except Exception as e:                  # it is closing, or a page is just coming up: where it is can be said all the same
            self.host.log("pointer", trouble=repr(e)[:200])
            return ""
        row = next((r for _, r in hits if r["role"] in PLAIN), None) or next((r for _, r in hits if name_of(r) and r["role"] not in BOXES), None)
        if not row:
            return ""
        name, role = name_of(row), PLAIN.get(row["role"])
        state = (", ticked" if row.get("selected") else ", not ticked") if row["role"] == "CheckBox" and row.get("selected") is not None else ""
        off = ", which is greyed out" if row.get("enabled") is False else ""
        return (f"{role} {name}" if role and name else f"{role.replace('the ', 'a ', 1)} without a name" if role else name) + state + off

    # ---- pressing
    def do_press(self, step, window):
        how = step.get("how") or "left"
        if (name := self.mouse.entry(*self.mouse.where())) is not None:
            return self.pick(window, name, how)
        window, x, y = self.target(window)
        self.host.terppilot.check()
        return self.left(window, x, y) if how == "left" else self.other(window, x, y, how)

    def pick(self, window, name, how):
        """An entry of a menu that is open. The menu is a window of its own that takes nothing but a real mouse, so that presses it, after the same question as ever."""
        L, at = self.host.terppilot, self.mouse.where()
        if window is None or how != "left":
            raise Trouble("a menu is open there, and it takes only a click")
        self.allowed(window)
        what = L.risk(dict(do="menu", path=[name]), window) if name else "Press a menu entry without a name"
        if what and not self.host.approve(what, ""):
            raise Declined("he did not say yes, so nothing was pressed")
        L.check()
        self.free()
        if self.mouse.where() != at or self.mouse.entry(*at) != name:
            raise Trouble("the menu closed or changed, so nothing was pressed")
        self.mouse.click()
        L.past.add("click", f"I pressed {name or 'something'} in a menu")
        self.outcome = f"Pressed {name or 'it'}."

    @staticmethod
    def allowed(window):
        if shut := gaming.closed(window.at["window_id"]):
            raise Trouble("that's a game, and I never press in one" if shut == gaming.GAME else shut)
        if handover.above(window.at.get("pid")):
            raise His("admin")

    def whole(self, window, x, y):
        """A press at a place goes to the window itself, so nothing that popped out of it may lie there."""
        if self.mouse.over(x, y)[0] != window.at["window_id"]:
            raise Trouble("something popped up over that spot, and I cannot press at a place in it. Say the words of what you want there")

    def left(self, window, x, y):
        """A click, weighed like one on a square of the grid."""
        eye = self.eye
        s = digits.Shown(window, None)
        sight = eye.sight(s, True)
        hits = [r for _, r in entry(window, there(sight.rows.items(), x, y)) if r["role"] in digits.COUNT]
        row = next((r for r in hits if r["enabled"]), None)
        if hits and hits[0] is not row:
            raise Trouble(f"{name_of(hits[0]) or 'that'} is greyed out right now")
        if row and row["role"] not in EXACT:
            back = eye.do(s, row, sight, dict(verb="click"), window)
            self.outcome = eye.outcome
            return back
        if not row and not self.words(sight, x, y):
            window.look()
            if window.painted:
                eye.painted(window, x, y)
                self.outcome = eye.outcome
                return None
        return self.spot(window, x, y, bool(row))

    @staticmethod
    def words(sight, x, y):
        """The words that lie there, the smallest thing first: also those of a plain text, which has no number."""
        return next((name_of(r) for _, r in there([(None, r) for r in sight.body], x, y) if name_of(r) and r["role"] not in BOXES), "")

    def weigh(self, S, window, x, y):
        """Before a press where no control is. Many a page makes its buttons of plain text, so the words there are weighed. Without any he is asked."""
        L, read = self.host.terppilot, lambda: self.words(self.eye.sight(digits.Shown(window, None)), x, y)
        if not hasattr(window, "tap") and any(r["role"] == "Document" for _, r in there(self.rows(window), x, y)):       # the paper of a text program
            return
        text = read()
        what = "Press that spot, which has no words on it" if not text else L.risk(dict(do="point", target=text), window) if len(text.split()) <= 8 or STRONG.match(text) or FIRST.search(text) else None
        if not what:
            return
        L.card = effects.card(what, {}, list(window.rows.values()), getattr(window, "title", ""), label=what)
        try:
            yes = S.ask(what)
        finally:
            L.card = {}
        if not yes:
            raise Declined("he did not say yes, so nothing was pressed")
        if read() != text or window.at["window_id"] not in self.mouse.over(x, y):
            raise Trouble("the window changed while you were asked, so nothing was pressed")

    def strokes(self):
        """The hand that presses at a place, with its own question first."""
        S = getattr(self.host, "addons", {}).get("strokes")
        if not S:
            raise Trouble("the part for drags and double clicks is switched off in the settings")
        S.halt = False
        return S

    @staticmethod
    def parts(window, x, y):
        """A point as strokes.py takes it: in thousandths of the window."""
        l, t, r, b = frame(window.at["window_id"])
        if r <= l or b <= t:
            raise Trouble("that window is not showing any more")
        return [1000 * (x - l) / (r - l), 1000 * (y - t) / (b - t)]

    def spot(self, window, x, y, box=False):
        """A click on exactly this place: in a text, or where no control is."""
        self.whole(window, x, y)
        S, at = self.strokes(), self.parts(window, x, y)
        try:
            box or self.weigh(S, window, x, y)
            _, _, pen = S.gate(window, at, "left")
            same = S.unchanged(window, True)
            self.host.terppilot.check()
            self.whole(window, x, y)
            pen.press(x, y)
            box or self.host.terppilot.past.add("click", "I clicked something there")
            if same():
                return "I clicked there, but nothing in the window changed."
        except digits.page.comtypes.COMError:
            raise Trouble("the window changed while I was doing that")
        self.outcome = "Clicked there."
        return None

    def other(self, window, x, y, how):
        """Double, right and middle, as strokes.py does them, with the questions it asks."""
        self.whole(window, x, y)
        S, hits = self.strokes(), entry(window, there(self.rows(window), x, y))
        if how in ("right", "middle") and any(runs(window, r) for r in [r for _, r in hits] or [None]):
            raise Trouble("in a terminal that click can paste something, and it would run. Say paste instead")
        if how == "right" and not hasattr(window, "tap"):
            return self.menu(S, window, x, y)
        id, row = next(((i, r) for i, r in hits if r["role"] in digits.COUNT), (None, None))
        if not row and how != "right":          # that one only brings up a menu
            self.weigh(S, window, x, y)
        exact = not row or row.get("seen") or row["role"] in EXACT | {"Slider"}
        go = {"do": "drag", "act": how, "at": self.parts(window, x, y) if exact else id}
        if row and how != "right" and digits.nameless(row):
            go["careful"] = f"{how.capitalize()} click a {row['role'].lower()} without a name"
        self.host.terppilot.serve(go, window)
        self.outcome = f"{how.capitalize()}-clicked {name_of(row or {})[:60] or 'there'}."

    def menu(self, S, window, x, y):
        """The right-click menu of a normal window comes up where the mouse is, so it is the mouse that presses, after the same questions."""
        try:
            S.gate(window, self.parts(window, x, y), "right")
        except digits.page.comtypes.COMError:
            raise Trouble("the window changed while I was doing that")
        self.host.terppilot.check()
        self.free()
        if math.dist(self.mouse.where(), (x, y)) > 2 or window.at["window_id"] not in self.mouse.over(x, y):
            raise Trouble("the mouse or the window moved, so nothing was pressed")
        self.mouse.click("right")
        self.outcome = "Right-clicked there."

    # ---- dragging: nothing is held down meanwhile, it is all done when he says where it goes
    def do_drag(self, step, window):
        window, x, y = self.target(window)
        self.strokes()
        name = self.lies(window, x, y)
        self.held = dict(since=time.monotonic(), hwnd=window.at["window_id"], at=(x, y), frame=frame(window.at["window_id"]), name=name)
        self.flash()
        self.outcome = f"Dragging {name[:60] or 'from there'}. Move the mouse, then say drop it here."

    def lies(self, window, x, y):
        return next((name_of(r) for _, r in entry(window, there(self.rows(window), x, y)) if name_of(r) and r["role"] not in BOXES), "")

    def do_undrag(self, step, window):
        self.held, self.outcome = None, "Nothing was dragged."

    def do_drop(self, step, window):
        held, self.held = self.dragging(), None
        if not held:
            raise Trouble("nothing is being dragged, say drag from here first")
        target, x, y = self.target(window)
        source = target if target.at["window_id"] == held["hwnd"] else self.host.desktop.known(held["hwnd"])
        if source is None:
            raise Trouble("the window you dragged from is gone")
        a, b = held["frame"], frame(held["hwnd"])
        if (a[2] - a[0], a[3] - a[1]) != (b[2] - b[0], b[3] - b[1]):
            raise Trouble("that window changed its size, so say drag from here again")
        start = held["at"][0] + b[0] - a[0], held["at"][1] + b[1] - a[1]         # it may have been moved meanwhile
        if self.lies(source, *start) != held["name"]:
            raise Trouble("something else lies there now, so nothing was dragged. Say drag from here again")
        folder = native.kind(held["hwnd"]) == "CabinetWClass"
        self.outcome = f"Dropped {held['name'][:60] or 'it'} there."
        if folder:
            return self.files(source, target, held["name"], x, y)
        if source is not target:
            raise Trouble("I can only drop that in the window it came from")
        go, L = {"do": "drag", "from": self.parts(source, *start), "to": self.parts(source, x, y)}, self.host.terppilot
        on_ = next((r for _, r in there(self.rows(source), x, y) if r["role"] in digits.COUNT), None)
        if on_ and digits.nameless(on_):
            go["careful"] = f"Drop that on a {on_['role'].lower()} without a name"
        elif not on_ and self.eye.wordless(source, x, y):
            go["careful"] = "Drop that on a spot with no words on it"
        try:
            return L.serve(go, source)
        except Stop as e:
            if "real mouse" not in str(e):
                raise
        L.check()
        return L.serve(dict(go, real=True), source)         # that asks whether his own mouse may do it

    def files(self, source, target, name, x, y):
        """Files go where Explorer would put them: into the folder he dropped them on, or the one that is showing there."""
        if not name:
            raise Trouble("there was no file at that spot")
        if native.kind(target.at["window_id"]) != "CabinetWClass":
            return self.host.terppilot.serve({"do": "drag", "file": name, "to": self.parts(target, x, y)}, target)
        shown = next((p for h, p, _ in folders() if h == target.at["window_id"]), None)
        if not shown:
            raise Trouble("I cannot tell which folder that window shows")
        on_ = [os.path.join(shown, n) for _, r in there(self.rows(target), x, y) if (n := name_of(r)) and r["role"] in ("ListItem", "DataItem", "Text")]
        to = next((p for p in on_ if os.path.isdir(p)), shown)
        return self.host.terppilot.serve({"do": "drag", "from": name, "to": to}, source)

    # ---- the end
    def busy(self):
        return on()

    def stop(self):
        let_go()
        self.held = None

    def close(self):
        let_go()


def native_title(window):
    return next((t for h, _, t in native.titles() if h == window.at["window_id"]), "")


def folders():
    return carry.seen()
