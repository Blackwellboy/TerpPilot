"""Around a click: which of several lookalikes is meant, is it still the right one, and did anything come of it.

Plain functions on the rows of a window, so all of it can be tested without one. pilot.py calls them from few places.
"""
import re
import time
from bisect import bisect_left, bisect_right
from collections import defaultdict

import native
import reflex
import words

PRESSED = {"Button", "SplitButton", "CheckBox", "RadioButton"}          # what does something when it is pressed; a link only leads somewhere
PICKED = {"ListItem", "DataItem", "TreeItem"}
PLACED = re.compile(r"\b(first|last|top|bottom|upper|lower|next|previous|other|left|right(?! now| away)|middle|newest|latest|oldest|recent|nearest|closest|cheapest|biggest|largest|smallest|highest|lowest|longest|"
                    r"shortest|best|worst|all|every|each|both|any|either|whichever|second|third|fourth|fifth|some|something|anything|random|whatever|\d+(?:st|nd|rd|th)|this|these|those|marked|selected|highlighted)\b", re.I)
TAME = re.compile(r"\W*(next|previous|back|close|dismiss|cancel|search|ok|okay|skip|menu|more|show more|see more|load more|refresh|got it|expand|collapse|details|show details|info)\b(?: page| results)?\W*$", re.I)      # pressing the other one does no harm, so nobody is asked
MANY = 300              # more of one name than this are only counted


def box(row):
    """Left, top, right, bottom on the screen, or nothing."""
    at, f = row.get("at") or (), row.get("frame")
    return tuple(at) if len(at) == 4 else (f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]) if f else None


def short(text, most=60):
    """Someone else's words inside ours: no quotes and no colons, because the question before a yes is put together with those."""
    text = " ".join(str(text).replace('"', "'").replace(": ", " ").split())
    return text if len(text) <= most else text[:most].rstrip() + "..."


def twins(rows):
    """The controls that say the same as another one: lists of ids. Links to the same address are one thing."""
    same = defaultdict(list)
    for i, r in rows.items():
        if r.get("label") and r["role"] not in ("Text", "Image", "TitleBar", "TabItem"):
            same[r["role"], r["label"]].append(i)
    return [ids for ids in same.values() if len(ids) > 1 and not (rows[ids[0]]["role"] == "Hyperlink" and len({rows[i].get("value") for i in ids}) == 1)]


def owned(ids, rows, things):
    """What stands next to each of them. Everything on the screen belongs to one: the closest on its line, else the closest below it."""
    line, above, spots = defaultdict(list), defaultdict(list), {i: box(rows[i]) for i in ids}
    if not all(spots.values()):
        return line, above
    down = sorted((a[1], i) for i, a in spots.items())
    tops, tall = [y for y, _ in down], max(a[3] - a[1] for a in spots.values())
    for label, b in things:
        gap = lambda i: max(spots[i][0] - b[2], b[0] - spots[i][2], 0)
        near = [i for _, i in down[bisect_left(tops, b[1] - tall):bisect_right(tops, b[3])]]
        if len(near) > 1 and sum(b[0] <= a[0] and b[1] <= a[1] and a[2] <= b[2] and a[3] <= b[3] for a in (spots[i] for i in near)) > 1:      # a panel around several of them tells nothing
            continue
        level = near and [i for i in near if min(spots[i][3], b[3]) - max(spots[i][1], b[1]) > .5 * min(spots[i][3] - spots[i][1], b[3] - b[1])]
        if level:
            i = min(level, key=gap)
            line[i].append((gap(i), b[0], label))
        else:
            k = bisect_left(tops, b[3] - 4)
            i = next((i for _, i in down[k:k + 30] if not gap(i)), None)
            if i is not None:
                above[i].append((spots[i][1] - b[3], b[0], label))
    return line, above


def which(window):
    """For every control that says the same as another one, what tells it apart: {id: 'beside "Order 2, 5 mats"'}, or its place among them."""
    rows, out = window.rows, {}
    if getattr(window, "apart", (None,))[0] is rows:        # asked for several times between two looks
        return window.apart[1]
    window.apart = rows, out
    groups = twins(rows)
    if not groups:
        return out
    place = {}
    shown = list(getattr(window, "body", None) or rows.values())
    things = [(r["label"], b) for r in shown if r.get("label") and r["role"] not in ("TitleBar", "TabItem") and not r.get("is_password") and (b := box(r))]
    for n, (label, _) in enumerate(things):
        place[label] = n
    for ids in groups:
        names = {}
        if len(ids) <= MANY and (rows[ids[0]]["role"] in PRESSED or len(groups) * len(things) < 60000):         # in a very full window only the buttons
            own = rows[ids[0]]["label"]
            line, above = owned(ids, rows, [t for t in things if t[0] != own])
            before = order(window, ids, own)
            for i in ids:
                up, seen = rows[i].get("parent_index"), 0
                over = []                       # the named row or panel it is in
                while up in rows and seen < 12:
                    over, up, seen = over + [rows[up].get("label") or ""], rows[up].get("parent_index"), seen + 1
                near = [x for _, _, x in sorted(line[i])], [x for _, _, x in sorted(above[i])[:2]], before.get(i, []), over
                names[i] = [[x for x in some if x] for some in near]
            for k in range(4):                  # what is the same for all of them tells nothing
                common = set.intersection(*(set(names[i][k]) for i in ids))
                for i in ids:
                    names[i][k] = [x for x in names[i][k] if x not in common]
        said = {}
        for i in ids:
            line_, above_, before_, over_ = names.get(i, [[]] * 4)
            best = over_[:1] or line_[:3] or above_[:1] or before_[:3]
            said[i] = short(", ".join(sorted(dict.fromkeys(best), key=lambda x: place.get(x, 0))))
        for n, i in enumerate(ids):
            clear = said[i] and list(said.values()).count(said[i]) == 1
            out[i] = f'beside "{said[i]}"' if clear else f"{n + 1} of {len(ids)}"
    return out


def order(window, ids, own):
    """For windows that do not say where their texts are: what was read between the one before and this one."""
    out, since, wanted = {}, [], set(ids)
    for i, label in getattr(window, "order", ()):
        if i in wanted:
            out[i], since = since[-3:], []
        elif label and label not in (own, getattr(window, "title", "")):
            since.append(label)
    return out


# ---- is it the one he means ------------------------------------------------
def tokens(text):
    """The words that can tell one thing from another. "Order two's" and "order 2" are the same."""
    out = set()
    for x in re.findall(r"[^\W_]+", re.sub(r"['\u2019]s\b", "", str(text).casefold())):
        x = str(reflex.NUMBERS.get(x, x))
        if x.isdigit() or len(x) > 1 and x not in words.SMALL:
            out.add(x[:-1] if len(x) > 3 and x.endswith("s") else x)
    return out


def hits(said, about):
    return {x for x in about if any(x == s or min(len(x), len(s)) > 3 and not (x + s).isdigit() and (x.startswith(s) or s.startswith(x)) for s in said)}


# ---- which place he means --------------------------------------------------
NTH = {w: n for n, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth".split(), 1)}
SPOT = re.compile(rf"\b(?:the|my|his|her|their) (?:very )?(?:(?P<back>second|third)[ -](?:to|from the)[ -]last|(?P<nth>{'|'.join(NTH)}|\d+(?:st|nd|rd|th)|last|top|bottom))(?: \w+)?(?= (?:from|off|out|in|on|of|please)\b|[,.;!?]|$)", re.I)
BESIDE = re.compile(r"\b(?:the )?(?:one|entry|item|row|line) (?:(?:right|just|directly) )?(?P<way>below|under|underneath|after|following|above|over|before) (?P<name>.+?)(?= (?:from|off|out|please)\b|[,.;!?]|$)", re.I)
MANY_OF = re.compile(r"\b(all|both|every|each|everything|them|rest|others|ones|two|three|four|five|six|seven|eight|nine|ten|[2-9]|\d\d+|and|then|also|twice|times|until)\b", re.I)


def down(window, ids):
    """Those lookalikes from top to bottom, or nothing if they are not in one column. In a grid or in two lists nobody can say which one is the third."""
    spots = {i: box(window.rows[i]) for i in ids}
    if not all(spots.values()):
        return []
    ids = sorted(ids, key=lambda i: spots[i][1])
    apart = all(spots[a][3] <= spots[b][1] + 2 for a, b in zip(ids, ids[1:]))
    return ids if apart and max(spots[i][0] for i in ids) < min(spots[i][2] for i in ids) else []


def placed(window, goal):
    """What he means by "the last one" or "the one below Omar", counted instead of guessed: {id: its words}, one for each kind of lookalike. Empty when it cannot be counted."""
    goal, out = NOT_THAT.sub(" ", goal), {}
    if getattr(window, "blind", False) or not (SPOT.search(goal) or BESIDE.search(goal)):
        return out
    names = which(window)
    for ids in twins(window.rows):
        if window.rows[ids[0]]["role"] not in PRESSED or len(ids) > MANY or not (ids := down(window, ids)):
            continue
        at, one, by = None, SPOT.search(goal), BESIDE.search(goal)
        if by:
            said = tokens(by["name"])
            here = [n for n, i in enumerate(ids) if said and names[i].startswith("beside") and said <= tokens(names[i].removeprefix("beside "))]
            whole = [n for n in here if tokens(names[ids[n]].removeprefix("beside ")) == said]
            here = whole if len(whole) == 1 else here
            at = here[0] + (-1 if by["way"].lower() in ("above", "over", "before") else 1) if len(here) == 1 else None
        elif one["back"]:
            at = len(ids) - NTH[one["back"].lower()]
        else:
            word = one["nth"].lower()
            at = 0 if word == "top" else len(ids) - 1 if word in ("last", "bottom") else NTH.get(word, int(re.match(r"\d*", word)[0] or 0)) - 1
        if at is not None and 0 <= at < len(ids):
            out[ids[at]] = f'"{short(window.rows[ids[at]]["label"], 40)}", {names[ids[at]]}'
    return out


NOT_THAT = re.compile(r"(?<!why )(?<!do )(?<!did )(?<!does )\b(?:not|instead of|rather than)\b.*?(?=[,.;!?]|\bbut\b|$)", re.I)
INTO = re.compile(r"(\b(?:change|set|rename)\b.*?\w.*?)\bto\b[^,.;!?]*", re.I)         # "change Ada's role to viewer": what it becomes says nothing about which one
VERBS = set("please no wait want need just get delete remove erase trash cancel send submit reply buy pay order add edit change press click tap hit push button link do go make again now thing item entry row".split())
ANOTHER = re.compile(r"\b(one|ones|instead|not that|not this|wrong)\b", re.I)


def doubt(step, window, goal, more="", turned=False):
    """Is it settled which of the lookalikes he means? Nothing if it is. Else ("other", id): his words fit that one better. Or ("ask", ids): they fit all of these.
    turned: with these words he changed what he had asked for (more), so the old ones may settle it but never speak for another one."""
    goal = INTO.sub(r"\1 ", NOT_THAT.sub(" ", goal))
    i = step.get("id")
    row = window.rows.get(i)
    if step["do"] != "click" or not goal or not row or getattr(window, "blind", False) or row["role"] not in PRESSED | (set() if hasattr(window, "tap") else PICKED):
        return None
    ids = next((x for x in twins(window.rows) if i in x), None)
    if not ids or TAME.match(row["label"]):
        return None
    counted = [j for j in placed(window, goal) if j in ids]
    if counted:
        return None if counted == [i] else ("other", counted[0])
    if PLACED.search(goal):
        return None
    names = which(window)
    about = {j: tokens(names[j].removeprefix("beside ")) if names[j].startswith("beside") else set() for j in ids}
    common = set.intersection(*about.values())
    for later, said in enumerate((goal, "" if turned and ANOTHER.search(goal) else more)):        # what he asked for first, then the talk before it and what was done so far
        said = tokens(said) - tokens(row["label"])
        fit = {j: len(hits(said, about[j] - common)) for j in ids}
        best = [j for j in ids if fit[j] == max(fit.values())]
        full = [j for j in best if about[j] and about[j] <= said]              # he said all of its name: "pine soap" is not "pine soap refill"
        if len(best) > 1 and len(full) == 1 and not any(hits(said, about[j] - about[full[0]]) for j in best if j != full[0]):      # but "Lind" and "Lindt" sound the same
            best = full
        if fit[best[0]]:
            if turned and later and i not in best:
                break
            return None if best == [i] else ("ask", best) if i in best else ("other", best[0])
    return "ask", ids


def in_full(step, window, goal):
    """Did he say the whole name of the one that was picked?"""
    name = tokens(which(window)[step["id"]].removeprefix("beside "))
    return bool(name) and which(window)[step["id"]].startswith("beside") and name <= tokens(NOT_THAT.sub(" ", goal))


def described(step, window, goal):
    """Did he say something about it that no name here fits? "The car one" may well be "Vehicle insurance", and the model can know that."""
    row = window.rows[step["id"]]
    seen = set().union(*(tokens(which(window)[j]) for j in next(x for x in twins(window.rows) if step["id"] in x)))
    left = tokens(ANOTHER.sub(" ", NOT_THAT.sub(" ", goal))) - tokens(row["label"]) - VERBS
    return bool(left - hits(seen, left))


def enough(presses, new, goal):
    """He asked for one to go, and one is gone. "The last one" is another one now, and that is not what he meant."""
    for p in presses:
        if p.worked and p.asked and new.asked and p.key[:3] == new.key[:3] and p.key[3] and p.key != new.key and not MANY_OF.search(goal) and \
                p.window.at["window_id"] == new.window.at["window_id"] and not tokens(goal) & (tokens(new.key[3] or "") - {"beside"} - tokens(p.key[3])):
            return f'"{p.name}", {p.key[3]}, was pressed already and something changed, and he asked for one only. Do not press another one. End with done and a check that this one is gone, or with fail'
    return None


def question(window, ids):
    names, label = which(window), short(window.rows[ids[0]]["label"], 40)
    some = [names[i] for i in ids[:4]]
    if not all(x.startswith("beside") for x in some):
        return f'There are {len(ids)} called "{label}" here and I can\'t tell which one you mean. Which one?'
    some = [x.removeprefix("beside ") for x in some]
    return f'Which "{label}" do you mean: the one beside {", ".join(some[:-1])} or {some[-1]}{f", or one of {len(ids) - 4} more" if len(ids) > 4 else ""}?'


def exactly(what, step, window):
    """The question before a yes says which one it is about, if there are several."""
    name = (window.rows.get(step.get("id")) or {}).get("label") if step["do"] == "click" and what else None
    if not name or not what.startswith(name) or getattr(window, "blind", False):
        return what
    one = which(window).get(step["id"])
    return f"{name}, {one}{what[len(name):]}" if one else what


# ---- is it still the right one ---------------------------------------------
FILLED = {"Edit", "ComboBox", "Slider", "Spinner", "Document"}          # some of these are named after what is in them
NOT = re.compile(r"\b(don'?t|do not|not|never|un\w{3,}|dis\w{3,}|de(?=activate|select)\w+)\b", re.I)


def names(window):
    """What every control is, apart from its number: role, name, and which one of that name."""
    one = {} if getattr(window, "blind", False) else which(window)
    return {i: (r.get("role"), r.get("label"), one.get(i)) for i, r in window.rows.items()}


def bare(text):
    return re.sub(r"\d+", "", text or "")


def follow(i, was, window):
    """The number that this control has now. In an ordinary window a number is only a place in the list, so it is found again by what it was."""
    if i not in was:
        return i
    role, label, one = was[i]
    now = names(window)
    if not label:                               # nothing to know it by but its place, and that only holds while nothing came or went
        if len(now) == len(was) and i in now and now[i][0] == role and (not now[i][1] or role in FILLED):
            return i
        raise LookupError(f"the window changed, and that {role} has no name to find it by. Look at it again")
    if now.get(i) == was[i]:
        return i
    same = [j for j, n in now.items() if n[:2] == (role, label)]
    if one:                           # one of several: only what stood beside it says which. If the others are gone, it may be the one that is left, or not
        same = [j for j in same if now[j][2] and (now[j][2] == one or (a := tokens(now[j][2]) - {"beside"}) and (b := tokens(one) - {"beside"}) and "beside" in one and "beside" in now[j][2] and (a <= b or b <= a))]
    if len(same) == 1:
        return same[0]
    here = now.get(i)
    if not same and here and here[0] == role and (role in FILLED or role not in PICKED and not one and bare(here[1]) == bare(label)):
        return i                                # "Inbox (3)" may have become "Inbox (4)"
    raise LookupError(f"{label!r} is not where it was, the window changed. Look at it again")


def misnamed(step, was):
    """The model writes the name next to the number. What is wrong if they do not belong together, or nothing."""
    said, one = " ".join(str(step.get("name") or "").split()).casefold(), was.get(step.get("id"))
    if not said or not one or not one[1]:
        return None
    label = " ".join(one[1].split()).casefold()
    flat = lambda text: re.sub(r"[\W_]+", " ", text).strip()
    if flat(said) == flat(label):
        return None
    right = [i for i, n in was.items() if n[1] and flat(n[1].casefold()) == flat(said)]
    a, b = tokens(said), tokens(label)
    near = (flat(said) in flat(label) or flat(label) in flat(said) or len(a & b) * 2 >= max(1, len(a | b))) and bool(NOT.search(said)) == bool(NOT.search(label))
    if near and not right:                      # shortened, or with a word of its own
        return None
    return f"number {step['id']} is {one[1][:80]!r}, not {str(step['name'])[:80]!r}{f', which is number {right[0]}' if len(right) == 1 else ''}"


def uncovered(row, window):
    """The control on a page, or a Stop because something that popped up lies over it. Only lists and menus are known to do that here."""
    if not row.get("web"):
        return row
    spot, a = window.point(row), row["at"]
    if not (a[0] <= spot[0] <= a[2] and a[1] <= spot[1] <= a[3]):       # it was scrolled into view, so everything else moved as well
        row = window.read().rows.get(row["id"])
    if row is None or window.covered(row, *spot):
        raise LookupError(f"something that popped up lies over {row['label'][:80]!r}. Pick from it or close it first" if row else "that control is gone")
    return row


# ---- did anything come of it -----------------------------------------------
ONCE = re.compile(r"\b(add|order|book|reserve|create|new|insert|duplicate|upload|call|start|vote|like|follow|join|donate|bid|toggle|mute|turn (?:on|off))\b", re.I)     # not asked about, and still wrong to do twice
AGAIN = re.compile(r"\b(again|anyway|retry|resend|once more|another time)\b", re.I)     # his own words for doing it a second time
SAVE = re.compile(r"(?i)^\W*save\b(?! as\b)")


def saves(step):
    """Is this the command that saves? Its keys may never arrive at a window that is not in front."""
    if step["do"] == "key":
        return re.sub(r"\s", "", str(step.get("keys"))).casefold() in ("ctrl+s", "control+s")
    return step["do"] == "menu" and bool(SAVE.search(str((step.get("path") or [""])[-1])))


PRESSES = {"click", "key", "menu", "point"}
SOON, LATE = 1.2, 3.0           # how long a press may take to show. The longer one is for what must not be done twice


class Press:
    """One press, and whether anything could be seen to come of it. What was seen counts as a change even if it was only a clock:
    a press that seems to have worked is never repeated by itself, and one that seems to have done nothing is only repeated if that does no harm."""

    def __init__(self, step, window, what, row):
        do, role, on = step["do"], (row or {}).get("role"), (row or {}).get("selected")
        self.window, self.told, self.worked = window, False, None
        self.name = short((row or {}).get("label") or (row or {}).get("hint") or step.get("keys") or " > ".join(step.get("path") or []) or step.get("target") or "that control", 80)
        self.key = do, role, self.name, which(window).get(step.get("id")) if row and not getattr(window, "blind", False) else None
        self.asked = bool(what)                 # he had to say yes to it
        self.alike = self.same(window) if self.key[3] else []
        self.once = self.asked or role in ("CheckBox", "Button", "SplitButton") and on is not None or do != "key" and bool(ONCE.search(self.name))
        self.saves = saves(step)
        self.quiet = not self.once and not self.saves and (do == "key" or role in ("Edit", "Text", "ComboBox") or bool(on) or getattr(window, "blind", False))        # nothing has to show: a cursor, an arrow key, a row that was selected already
        self.before, self.at = self.look(), time.perf_counter()

    def same(self, window):
        """What tells the lookalikes of the pressed one apart, as they are now."""
        names = which(window)
        return sorted(names.get(i) or "" for i, r in window.rows.items() if (r["role"], short(r.get("label") or "", 80)) == self.key[1:3])

    def took(self, window):
        """Did the press take away the entry it belongs to, and only that one? A line that says "Removed: Pine soap" still has its name in it."""
        one = self.key[3] or ""
        return one.startswith("beside") and self.alike.count(one) == 1 and len(self.alike) > 2 and window.at["window_id"] == self.window.at["window_id"] and \
            not getattr(window, "blind", False) and self.same(window) == [x for x in self.alike if x != one]

    def look(self):
        w = self.window
        if hasattr(w, "tap") and not getattr(w, "blind", False):
            get, some = lambda name, default: getattr(w, name, default), ("id", "label", "value", "selected", "enabled")
            inside = get("url", ""), get("title", ""), [[(k, r.get(k)) for k in some] for r in [*get("tabs", ()), *get("body", w.rows.values())]]
        else:
            inside = w.describe()
        return inside, native.around(w.at.get("pid"), w.at["window_id"])

    def seen(self, going):
        """Has anything changed since? Waits a little for it. going() raises when he says stop."""
        end = self.at + (LATE if self.once else SOON)
        while self.worked is None:
            going()
            last = time.perf_counter() >= end
            try:
                self.window.read()
                if self.look() != self.before:
                    self.worked = True
            except Exception as e:              # the window cannot be read: if it is gone, that is what came of it
                if type(e).__name__ != "Stop":
                    raise
                if not native.u.IsWindow(self.window.at["window_id"]):
                    self.worked = True
            if self.worked is None and last:
                self.worked = False
            if self.worked is None:
                time.sleep(.05)
        return self.worked

    def told_as(self):
        if self.saves:
            return f'You pressed "{self.name}" and nothing changed that can be seen, so it is not known to be saved. If there is a Save button or menu, use that. If there is none, say plainly that you could not save it'
        return (f'You pressed "{self.name}" and nothing changed that can be seen. ' +
                ("It may have worked all the same, so do not press it again. Look for a sign of it, and if there is none, say that you cannot tell" if self.once else
                 "It may have missed. If this one never shows anything, go on. Else try it once more or another way"))


def again(presses, new):
    """Why this press must not run now, or nothing. presses: those before it of which nothing came that could be seen."""
    same = [p for p in presses if p.window.at["window_id"] == new.window.at["window_id"]]
    for p in same:
        if p.once and p.key == new.key or p.asked and new.asked:        # enter did not seem to send it, so now the button: that is how a message goes out twice
            return f'"{p.name}" was pressed already and may have worked, so {"it is" if p.key == new.key else "this is"} not pressed as well. Look for a sign of it, and if there is none, end with fail and say that he should check'
    if sum(p.key == new.key for p in same) > 1:
        return f'"{new.name}" was pressed twice and nothing came of it. Try another way, or end with fail'
    return None
