"""Around a click: which of several lookalikes is meant, and is it still the right one.

Plain functions on the rows of a window, so all of it can be tested without one. pilot.py calls them from few places.
"""
import re
from collections import defaultdict

import reflex
import words

PRESSED = {"Button", "SplitButton", "CheckBox", "RadioButton"}          # what does something when it is pressed; a link only leads somewhere
PICKED = {"ListItem", "DataItem", "TreeItem"}
PLACED = re.compile(r"\b(first|last|top|bottom|upper|lower|next|previous|other|left|right(?! now| away)|middle|newest|latest|oldest|recent|nearest|closest|cheapest|biggest|largest|smallest|highest|lowest|longest|"
                    r"shortest|best|worst|all|every|each|both|any|either|whichever|second|third|fourth|fifth|\d+(?:st|nd|rd|th)|this|these|those|marked|selected|highlighted)\b", re.I)
TAME = re.compile(r"\W*(next|previous|back|close|dismiss|cancel|search|ok|okay|skip|menu|more|show more|see more|load more|refresh|got it)\b(?: page| results)?\W*$", re.I)      # pressing the other one does no harm, so nobody is asked
MANY = 60               # more of one name than this are only counted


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
    inside = lambda a, b: a[0] >= b[0] and a[1] >= b[1] and a[2] <= b[2] and a[3] <= b[3]
    for label, b in things:
        if sum(inside(a, b) for a in spots.values()) > 1:       # a panel around several of them tells nothing
            continue
        gap = lambda a: max(a[0] - b[2], b[0] - a[2], 0)
        level = [i for i, a in spots.items() if min(a[3], b[3]) - max(a[1], b[1]) > .5 * min(a[3] - a[1], b[3] - b[1])]
        if level:
            i = min(level, key=lambda i: gap(spots[i]))
            line[i].append((gap(spots[i]), b[0], label))
        else:
            under = [i for i, a in spots.items() if a[1] >= b[3] - 4 and not gap(a)]
            if under:
                i = min(under, key=lambda i: spots[i][1])
                above[i].append((spots[i][1] - b[3], b[0], label))
    return line, above


def which(window):
    """For every control that says the same as another one, what tells it apart: {id: 'beside "Order 2, 5 mats"'}, or its place among them."""
    rows, out = window.rows, {}
    groups = twins(rows)
    if not groups:
        return out
    shown = list(getattr(window, "body", None) or rows.values())
    things = [(r["label"], b) for r in shown if r.get("label") and r["role"] not in ("TitleBar", "TabItem") and not r.get("is_password") and (b := box(r))]
    for ids in groups:
        names = {}
        if len(ids) <= MANY:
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
            place = {x: n for n, x in enumerate(t[0] for t in things)}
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
        elif label and label != own:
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


NOT_THAT = re.compile(r"(?<!why )(?<!do )(?<!did )(?<!does )\b(?:not|instead of|rather than)\b.*?(?=[,.;!?]|\bbut\b|$)", re.I)
ANOTHER = re.compile(r"\b(one|ones|instead|not that|not this|wrong)\b", re.I)


def doubt(step, window, goal, more="", turned=False):
    """Is it settled which of the lookalikes he means? Nothing if it is. Else ("other", id): his words fit that one better. Or ("ask", ids): they fit all of these.
    turned: with these words he changed what he had asked for (more), so the old ones may settle it but never speak for another one."""
    goal = NOT_THAT.sub(" ", goal)
    i = step.get("id")
    row = window.rows.get(i)
    if step["do"] != "click" or not goal or not row or getattr(window, "blind", False) or row["role"] not in PRESSED | (set() if hasattr(window, "tap") else PICKED):
        return None
    ids = next((x for x in twins(window.rows) if i in x), None)
    if not ids or PLACED.search(goal) or TAME.match(row["label"]):
        return None
    names = which(window)
    about = {j: tokens(names[j].removeprefix("beside ")) if names[j].startswith("beside") else set() for j in ids}
    common = set.intersection(*about.values())
    for later, said in enumerate((goal, "" if turned and ANOTHER.search(goal) else more)):        # what he asked for first, then the talk before it and what was done so far
        said = tokens(said) - tokens(row["label"])
        fit = {j: len(hits(said, about[j] - common)) for j in ids}
        best = [j for j in ids if fit[j] == max(fit.values())]
        if fit[best[0]]:
            if turned and later and i not in best:
                break
            return None if best == [i] else ("ask", best) if i in best else ("other", best[0])
    return "ask", ids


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
