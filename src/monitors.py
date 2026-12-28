"""Several screens: which one he means, and where a window or a drawing belongs on another one.

Only arithmetic, so that it can be tried with screens nobody here has (lab/monitors_test.py). A box is left, top, right, bottom in
the pixels of all screens together: the main screen begins at 0, 0, and what lies left of it or above it is below zero.
"""
import re

SIDE = dict(left="left", right="right", top="top", upper="top", above="top", bottom="bottom", lower="bottom", below="bottom", underneath="bottom")
ORDER = "first", "second", "third", "fourth", "fifth", "sixth"
COUNT = "one", "two", "three", "four", "five", "six"
SHAPE = dict(vertical="vertical", portrait="vertical", horizontal="horizontal", landscape="horizontal", ultrawide="ultrawide")
CORNER = "(?:top|upper|bottom|lower) (?:left|right)"
WHICH = "|".join([*SIDE, "middle", "center", "centre", "left hand", "right hand", "other", "next", "previous", "main", "primary", "secondary", *ORDER, *SHAPE])
COUNTED = rf"(?:number )?(?:{'|'.join(COUNT)}|[1-6])"
# "the left screen", "my second monitor", "the one above" and "monitor two"; "one" alone only where a screen can be meant
NAME = rf"(?:(?:the |my |your )?(?:{WHICH})(?: (?:screen|monitor|display)| one)|(?:the |my |your )?{CORNER} (?:screen|monitor|display)|(?:the |my |your )?(?:screen|monitor|display) (?:{COUNTED}|(?:on|to) (?:the |my )?(?:{CORNER}|left|right|top|bottom)|above|below|underneath|in the middle))"
# "The second screen from the left" is not the second one, and "on the screen on the top right corner" is a place on it.
ON = re.compile(rf"\bon(?:to)? ({NAME})\b(?! from the (?:left|right|top|bottom)\b|(?: left| right)? (?:corner|edge)\b)")
NEAR = 12           # pixels: this close to an edge, a window is on it


def word(name):
    """One word for the screen he means: left, right, top, bottom, two of them for a corner, middle, vertical, other, next, previous, over, here, or its number.
    Nothing when these words mean none, or could mean two: "the second one from the left"."""
    text = re.sub(r"\ball the way\b|\bright (?=above|below|underneath|over|here)", "", str(name or "over").casefold())
    all_, sure, weak = re.findall(r"\d+[a-z]*|[a-z]+", text), [], []
    if {"both", "all", "every", "each", "not", "or", "and"} & set(all_):
        return None
    for i, x in enumerate(all_):
        n = ORDER.index(x) + 1 if x in ORDER else 2 if x == "secondary" else int(m[1]) if (m := re.fullmatch(r"(\d+)(?:st|nd|rd|th)", x)) else 0
        if not n and (x in COUNT or x.isdecimal()) and (len(all_) == 1 or all_[i - 1] in ("screen", "monitor", "display", "number") and i):      # not in "the vertical one", "the two screens", "my 4k monitor"
            n = COUNT.index(x) + 1 if x in COUNT else int(x)
            if not 0 < n <= len(ORDER):
                return None
        if n:
            sure.append(ORDER[n - 1] if 0 < n <= len(ORDER) else None)
        elif x in SIDE or x in SHAPE:
            sure.append(SIDE.get(x) or SHAPE[x])
        elif x in ("middle", "center", "centre", "next", "previous"):
            sure.append(x if x in ("next", "previous") else "middle")
        elif x in ("main", "primary"):
            sure.append("main")
        elif x in ("other", "over"):
            weak.append(x)
        elif x in ("this", "same", "current", "here"):
            weak.append("here")
    sure = set(sure)
    if len(sure) == 2 and (high := sure & {"top", "bottom"}) and (side := sure & {"left", "right"}):
        return f"{high.pop()} {side.pop()}"
    if sure:                                                # "over to the left" is the left one
        return sure.pop() if len(sure) == 1 else None
    return next((x for x in ("other", "here", "over") if x in weak), None)


def another(name):
    """With only one screen left: do these words mean one that is not there? "My monitor" and "my ultrawide" can be that one, "the second portrait one" and "monitor 7" cannot."""
    here, words = {"main", "first", "here"}, re.findall(r"\d+[a-z]*|[a-z]+", str(name).casefold())
    alone = {None, *here, *SHAPE.values()}
    want = word(name)
    if want in here:
        return False
    if want not in alone or "another" in words or any(word(x) not in alone for x in words if not x.isdecimal()):
        return True
    # A numbered screen is distinct from a specification like "my 7 inch monitor".
    number = r"(?!0*1\b)\d+|zero|seven|eight|nine|ten|eleven|twelve"
    text = " ".join(words)
    return bool(re.fullmatch(number, text) or re.search(rf"\b(?:screen|monitor|display|number) (?:{number})\b"
                r"|\b(?!1st\b)\d+(?:st|nd|rd|th)\b|\b(?:seven|eigh|nin|ten|eleven|twelf)th\b", text))


def said(text):
    """The one screen he names in a sentence as the place for something, or nothing. "On the second one" can be anything, so without the word screen only left and right count."""
    found = {word(x) for x in ON.findall(" ".join(re.findall(r"[\w']+", str(text).casefold()))) if not x.endswith(" one") or re.search(r"\b(?:left|right|screen|monitor|display)\b", x)}
    return found.pop() if len(found) == 1 else None


def shared(a, b):
    """How much two boxes have in common, in pixels."""
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def on(boxes, box):
    """The screen that has the middle of this box, else most of it, else the nearest one: its place in the list."""
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    off = lambda b: max(b[0] - x, 0, x - b[2] + 1) ** 2 + max(b[1] - y, 0, y - b[3] + 1) ** 2
    return min(range(len(boxes)), key=lambda i: (off(boxes[i]) > 0, -shared(boxes[i], box), off(boxes[i])))


def outer(boxes, those, side):
    """Of those screens, the ones on that side, as far out as each other. Only what lies wholly beside another one is on a side: of two screens one above the other, neither is the left one."""
    k, last = side in ("top", "bottom"), side in ("right", "bottom")
    middle = lambda i: (boxes[i][k] + boxes[i][k + 2]) / 2 * (-1 if last else 1)
    out = [i for i in those if any(boxes[b][k + 2] <= boxes[i][k] + NEAR if last else boxes[i][k + 2] <= boxes[b][k] + NEAR for b in those if b != i)]
    most = min(map(middle, out), default=0)
    return sorted((i for i in out if middle(i) - most < .25 * (boxes[i][k + 2] - boxes[i][k])), key=middle)


def which(boxes, main, now, name):
    """The screen he means, as its place in the list. now: the one it is on. Raises ValueError, with words for him, when none fits."""
    want, all_ = word(name), range(len(boxes))
    if want is None:
        raise ValueError(f"I do not know which screen {str(name)!r} is; say left, right, main, second or other")
    if want in ("main", "first") or want == "over" and now != main:
        return main
    if want == "here":
        return now
    row = sorted(all_, key=lambda i: ((boxes[i][0] + boxes[i][2]) / 2, boxes[i][1]))             # from left to right
    if want in ("other", "next", "over", "previous"):       # said again and again it comes to every screen
        return row[(row.index(now) + (-1 if want == "previous" else 1)) % len(row)]
    if want in ORDER:                                       # the main one is the first, the others follow from left to right
        order = [main] + [i for i in row if i != main]
        if ORDER.index(want) >= len(order):
            raise ValueError(f"there are only {len(order)} screens")
        return order[ORDER.index(want)]
    if want in SHAPE.values():
        wide = lambda b: (b[2] - b[0]) / (b[3] - b[1])
        fit = [i for i in all_ if (wide(boxes[i]) < 1 if want == "vertical" else wide(boxes[i]) > 1 if want == "horizontal" else wide(boxes[i]) > 2)]
        if len(fit) == 1:
            return fit[0]
        raise ValueError(f"{len(fit) or 'none'} of your screens {'are' if fit else 'is'} {want}; say left, right, main or second")
    if want == "middle":
        for k in (0, 1):                                    # side by side, or one above the other
            line = sorted(all_, key=lambda i: boxes[i][k])
            if len(line) % 2 and all(boxes[a][k + 2] <= boxes[b][k] + NEAR for a, b in zip(line, line[1:])):
                return line[len(line) // 2]
        raise ValueError("there is no screen in the middle; say left, right, top or bottom")
    if " " in want:                                         # a corner: the left one of those at the top. One alone up there has to be at the left of all
        high, side = want.split()
        level = outer(boxes, all_, high)
        fit = outer(boxes, level if len(level) > 1 else all_, side)
        fit = [i for i in fit if i in level]
        if len(fit) == 1:
            return fit[0]
        raise ValueError(f"I do not know which screen is at the {want}; say left, right, main or second")
    side = outer(boxes, all_, want)
    if not side:
        raise ValueError(f"none of your screens is {dict(top='above', bottom='below').get(want, want + ' of')} another one")
    k = want in ("top", "bottom")                           # several as far out: the one it is on, else the one straight across
    if now in side:
        return now
    across = lambda i: (min(boxes[i][3 - k], boxes[now][3 - k]) - max(boxes[i][1 - k], boxes[now][1 - k]), -abs(boxes[i][k] + boxes[i][k + 2] - boxes[side[0]][k] - boxes[side[0]][k + 2]))
    best = [i for i in side if across(i) == max(map(across, side))]
    if len(best) > 1:
        raise ValueError(f"there are {len(best)} screens as far to the {want}; say main, second or third")
    return best[0]


def land(box, old, new, k=1.0, fixed=False):
    """Where a window goes on another screen. old and new: the two screens without their taskbars. k: how much larger the new one shows everything.
    What was at an edge is at that edge again, with the same share of the screen; anything else keeps its size and its place in between, and fits. fixed: its size cannot change."""
    out = [0, 0, 0, 0]
    for a, b in ((0, 2), (1, 3)):
        size, room, space, low, high = box[b] - box[a], old[b] - old[a], new[b] - new[a], box[a] - old[a], old[b] - box[b]
        at_low, at_high = abs(low) <= NEAR, abs(high) <= NEAR
        want = round(size * k) if fixed or not (at_low or at_high) or size < .24 * room else space if at_low and at_high else round(space * min(1, size / room))
        want = want if fixed else min(want, space)
        far = 0 if at_low else 1 if at_high else min(1, max(0, low / (room - size))) if room > size else .5
        out[a] = new[a] + max(0, round(far * (space - want)))
        out[b] = out[a] + want
    return tuple(out)


def inside(box, area):
    """The box, moved so that it lies in this area, and smaller only if it has to be."""
    wide, high = min(box[2] - box[0], area[2] - area[0]), min(box[3] - box[1], area[3] - area[1])
    x, y = max(area[0], min(box[0], area[2] - wide)), max(area[1], min(box[1], area[3] - high))
    return x, y, x + wide, y + high


def seen(box, boxes):
    """Can he get hold of it: is enough of its upper edge on a screen?"""
    bar = box[0], box[1], box[2], min(box[3], box[1] + 40)
    return any(min(b[2], bar[2]) - max(b[0], bar[0]) >= min(120, box[2] - box[0]) and min(b[3], bar[3]) - max(b[1], bar[1]) >= 20 for b in boxes)


def again(row, boxes, main):
    """The screen a window of a saved layout belongs on now: the one it was on, else one of that size that is not the main one, rather the one with its number, else the one with its number. The main one when its screen is not there."""
    size = lambda b: (b[2] - b[0], b[3] - b[1])
    if tuple(row["screen"]) in boxes:
        return boxes.index(tuple(row["screen"]))
    if row["main"] or row["n"] >= len(boxes) or len(boxes) < 2:        # with one screen left there is no other: a laptop that stood to the left of the main screen was number 0
        return main
    others = sorted((i for i in range(len(boxes)) if i != main), key=lambda i: i != row["n"])
    return next((i for i in others if size(boxes[i]) == size(row["screen"])), row["n"] if row["n"] != main else (others or [main])[0])          # the other one had the number that the only one left has now


def same(old, new):
    """Which screen of a new list is which of the old one: {old place: new place}. By the name Windows gives them, else by where they lie."""
    out = {}
    for i, a in enumerate(old):
        at = lambda s: (s["x"], s["y"], s["w"], s["h"])
        hit = next((j for j, b in enumerate(new) if j not in out.values() and (a["name"] == b["name"] if a.get("name") and b.get("name") else at(a) == at(b))), None)
        if hit is not None:
            out[i] = hit
    return out
