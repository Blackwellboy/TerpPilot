"""Several controls that say the same, such as a "Delete" in every line of a list: which of them is meant, and what does it belong to?

Plain functions on the rows of a window, so all of it can be tested without one. pilot.py calls them right before a press. Nothing here can
allow anything: it holds back a press that does not fit his words, or asks him which one he means.
"""
import re
from bisect import bisect_left, bisect_right
from collections import defaultdict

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
    # the first of them would get the heading and whatever else stands over the list: nothing counts that is further up than it is with the others
    # (0 for those with nothing above them: in a plain list only the first one has something there)
    far = sorted(max((gap for gap, _, _ in above.get(i, ())), default=0) for i in ids)
    if above and len(far) > 1:
        far = max(1.3 * far[(len(far) - 1) // 2], 4) + 4
        above = defaultdict(list, {i: [x for x in some if x[0] <= far] for i, some in above.items()})
    return line, above


def which(window):
    """For every control that says the same as another one, what tells it apart: {id: 'beside "Order 2, 5 mats"'}, or its place among them."""
    rows, out = getattr(window, "rows", None) or {}, {}
    if getattr(window, "twins_told", (None,))[0] is rows:        # asked for several times between two looks
        return window.twins_told[1]
    window.twins_told = rows, out, (owns := {})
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
                near = [x for _, _, x in sorted(line[i])], [x for _, _, x in sorted(above[i])[:4]], before.get(i, []), over
                names[i] = [[x for x in some if x] for some in near]
            for k in range(4):                  # what is the same for all of them tells nothing
                common = set.intersection(*(set(names[i][k]) for i in ids))
                for i in ids:
                    names[i][k] = [x for x in names[i][k] if x not in common]
        said = {}
        for i in ids:
            line_, above_, before_, over_ = names.get(i, [[]] * 4)
            best = over_[:1] or line_[:3] + above_[:3 - len(line_[:3])] or before_[:3]          # a card has its name on top, then the price, then the button
            owns[i] = [*over_, *line_, *above_, *([] if over_ or line_ or above_ else before_)]        # all of what belongs to it, also where the name has no room for it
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
TURNED = re.compile(r"\W*(?:no|nope|wait|stop|sorry|actually|not|i meant?|i said)\b", re.I)      # what he says now takes back what he said before
ANOTHER = re.compile(r"\b(one|ones|instead|not that|not this|wrong)\b", re.I)


def doubt(step, window, goal, more="", turned=False, careful=True):
    """Is it settled which of the lookalikes he means? Nothing if it is. Else ("other", id): his words fit that one better. Or ("ask", ids): they fit all of these.
    turned: with these words he changed what he had asked for (more), so the old ones may settle it but never speak for another one.
    careful: names that only sound nearly the same, such as Amir and Amira, are asked about. Not for a press that does no harm: there the very same name is enough."""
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
    if PLACED.search(goal) or ELSEWHERE.search(goal):
        return None
    names = which(window)
    about = {j: tokens(names[j].removeprefix("beside ")) if names[j].startswith("beside") else set() for j in ids}
    more_ = {j: about[j] | tokens(" ".join(window.twins_told[2].get(j, ()))) for j in ids}
    common = set.intersection(*more_.values())
    for later, said in enumerate((goal, "" if turned and ANOTHER.search(goal) else more)):        # what he asked for first, then the talk before it and what was done so far
        said = tokens(said) - tokens(row["label"])
        fit = {j: len(hits(said, more_[j] - common)) for j in ids}
        best = [j for j in ids if fit[j] == max(fit.values())]
        full = [j for j in best if about[j] and about[j] <= said]              # he said all of its name: "pine soap" is not "pine soap refill"
        if len(best) > 1 and len(full) == 1 and not any(hits(said, about[j] - about[full[0]]) for j in best if j != full[0]):      # but "Lind" and "Lindt" sound the same
            best = full
        if not careful and len(best) > 1 and len(same := [j for j in best if said & (more_[j] - common)]) == 1:
            best = same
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


def picked(step, window):
    """One of several was chosen: what has to be known of it later on, or nothing if there is only one of that name."""
    one, row = which(window).get(step.get("id")), window.rows.get(step.get("id"))
    if not one or getattr(window, "blind", False):
        return None
    return dict(at=window.at["window_id"], what=(row["role"], row["label"]), one=one, all=every(window, row["role"], row["label"]), ids={i for i in alike(window, row["role"], row["label"])})


def alike(window, role, label):
    return [i for i, r in window.rows.items() if (r["role"], r.get("label")) == (role, label)]


def every(window, role, label):
    names = which(window)
    return sorted(names.get(i, "") for i in alike(window, role, label))


def follows(step, window, before):
    """Did this one come up because the other was pressed? "Really delete it?" has a Delete of its own, while the list still stands there with all of its own."""
    return bool(before) and hasattr(window, "tap") and before[-1]["at"] == window.at["window_id"] and step.get("id") not in before[-1]["ids"] and bool(before[-1]["ids"] & set(window.rows))


ELSEWHERE = re.compile(r"\b(?:erste[nrsm]?|zweite[nrsm]?|dritte[nrsm]?|vierte[nrsm]?|f(?:ü|ue)nfte[nrsm]?|letzte[nrsm]?|obere[nrsm]?|untere[nrsm]?|n(?:ä|ae)chste[nrsm]?|premi(?:er|ère)|deuxième|troisième|derni(?:er|ère)|"
                       r"primer[oa]?|segund[oa]|tercer[oa]?|últim[oa]|prim[oa]|second[oa]|terz[oa]|ultim[oa]|primeir[oa]|terceir[oa]|eerste|tweede|derde|laatste)\b", re.I)      # by its place too, but not counted here
NUMBER = re.compile(r"\w+")          # the 2 in "order 2" is a name, not how many


def enough(before, new, goal):
    """He asked for one, and one was pressed after his yes. "The last one" is another one now, and that is not what he meant."""
    for p in before:
        if p["at"] == new["at"] and p["what"] == new["what"] and p["one"] != new["one"] and not MANY_OF.search(NUMBER.sub(lambda m: "" if tokens(m[0]) & tokens(p["one"]) else m[0], goal)) and not tokens(goal) & (tokens(new["one"]) - {"beside"} - tokens(p["one"])):
            return f'"{short(p["what"][1], 40)}", {p["one"]}, was pressed already, and he asked for one only. Do not press another one. End with done and a check that this one is gone, or with fail'
    return None


def took(p, window):
    """Did the press take away the entry it belongs to, and only that one? A line that says "Removed: Pine soap" still has its name in it."""
    return p["one"].startswith("beside") and p["all"].count(p["one"]) == 1 and len(p["all"]) > 2 and window.at["window_id"] == p["at"] and \
        not getattr(window, "blind", False) and every(window, *p["what"]) == [x for x in p["all"] if x != p["one"]]


def moved(was, window, role, label):
    """The number that one of several has now, by what stands beside it: in an ordinary window a number is only a place in the list. None: that cannot be told any more."""
    now, a = which(window), tokens(was) - {"beside"}
    fits = [j for j in alike(window, role, label) if now.get(j, "").startswith("beside") and (now[j] == was or (b := tokens(now[j]) - {"beside"}) and (a <= b or b <= a))]
    same = [j for j in fits if now[j] == was] or fits
    return same[0] if len(same) == 1 else None


def question(window, ids):
    names, label = which(window), short(window.rows[ids[0]]["label"], 40)
    some = [names[i] for i in ids[:4]]
    if not all(x.startswith("beside") for x in some):
        return f'There are {len(ids)} called "{label}" here and I can\'t tell which one you mean. Which one?'
    some = [x.removeprefix("beside ") for x in some]
    return f'Which "{label}" do you mean: the one beside {", ".join(some[:-1])} or {some[-1]}{f", or one of {len(ids) - 4} more" if len(ids) > 4 else ""}?'
