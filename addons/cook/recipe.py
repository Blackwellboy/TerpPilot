"""Finds the recipe in lines of text: for how many it is, what goes in, and the steps. It takes lines as they stand and makes nothing up.

A page has much around a recipe, so two headings show where it is: "Ingredients", and "Method", "Directions" or the like. Text without headings is only taken when
its first lines begin with amounts. English headings only.
"""
import re
import unicodedata

from .amounts import MEASURED, UNITS, begin, plain

INGREDIENTS = re.compile(r"(?i)(?:the |recipe )?ingredients(?: list)?(?: \(?for .{1,40})?|(?:what )?you(?:'ll| will)? need|what you(?:'ll| will)? need|shopping list")
METHOD = re.compile(r"(?i)(?:the |cooking |recipe )?(?:method|directions?|instructions?|preparation|steps|procedure|how to (?:make|cook|prepare)(?: .{1,40})?|to make)")
AFTER = re.compile(r"(?i)(?:recipe |chef'?s |cook'?s )?(?:notes?|tips?(?: .{1,30})?|nutrition(?:al)?(?: .{1,40})?|equipment|video|reviews?|ratings?|comments?(?: \(?\d+\)?)?|leave a (?:comment|reply|review)|storage|did you (?:make|try) this.*|"
                   r"(?:you (?:may|might) also like|more|related|similar|other).{0,40}|(?:rate|print|save|share|pin)(?: (?:this )?recipe)?|jump to .*|keywords?.*|all rights reserved.*|subscribe.*|newsletter.*|advertisements?)")
SERVES = [re.compile(p, re.I) for p in (r"\b(?:serves|servings?|portions?|yields?|feeds|makes)\s*:?\s*(?:about |around )?(?P<n>\d{1,3})(?:\s*(?:-|–|to)\s*(?P<to>\d{1,3}))?(?![\d/.,]\d)(?: (?P<what>[a-z]+))?",
                                        r"(?<![\d/.,])(?P<n>\d{1,3})(?:\s*(?:-|–|to)\s*(?P<to>\d{1,3}))? (?P<what>servings?|portions?)\b", r"\bfor (?P<n>\d{1,3})(?:\s*(?:-|–|to)\s*(?P<to>\d{1,3}))? (?P<what>people|persons)\b")]
PEOPLE = {"people", "persons", "person", "servings", "serving", "portions", "portion", "adults"}
NUMBERED = re.compile(r"(?i)(?:step )?(\d{1,2})(?:[.):]+(?!\d)| ?-(?= ))\s*(?=\S)|step (\d{1,2})[.:]? +(?=\S)")
MOST, LONG = 80, 2000
CONTROLS = re.compile(r"(?i)\d(?:/\d)?x|us customary|metric|imperial|cups|grams|select all|deselect all|add to (?:shopping )?list|cook mode.*|prevent your screen.*|scale")


def clean(text):
    text = "".join(" " if unicodedata.category(c) in ("Cc", "Zs", "Zl", "Zp") else "" if unicodedata.category(c) == "Cf" else c for c in text)
    return re.sub(r"^(?:[\s•●○◦▢□☐☑✓✔*·▪‣]|[-–] )+", "", " ".join(text.split())).strip()


def heading(pattern, line):
    return bool(pattern.fullmatch(line.strip(" :#*_-").strip()))


def amount(line):
    """Does it begin with an amount? "2 eggs" and "200 g flour" do, "1. Mix" and "20 minutes" do not."""
    return bool((m := begin(plain(line))) and m["rest"].strip() and not NUMBERED.match(line))


def goods(lines):
    """The ingredients. Many sites write 2, cups and flour as three pieces, and those belong together."""
    out, begun = [], ""
    for line in lines:
        if CONTROLS.fullmatch(line) and not begun:
            continue
        begun = f"{begun} {line}".strip()
        m = begin(plain(begun))
        if m and not m["rest"].strip():
            continue
        out.append(begun)
        begun = ""
    return out + [begun] * bool(begun)


def steps(lines):
    """The steps in their order, and whether their numbers have a gap: then a part was not there to be read."""
    out, seen, new = [], [], False
    for line in lines:
        if re.fullmatch(r"(?i)(?:step )?\d{1,2}[.):]?", line):
            seen.append(int(re.search(r"\d+", line)[0]))
            new = True
            continue
        m = NUMBERED.match(line)
        if m:
            seen.append(int(m[1] or m[2]))
            line = line[m.end():]
        elif out and not new and out[-1][-1] not in ".!?:" and (line[:1].islower() or line[:1] in ",.;)"):          # a link in the middle of a sentence
            out[-1] += ("" if line[0] in ",.;)" else " ") + line
            continue
        out.append(line)
        new = False
    if len(out) == 1 and len(out[0]) > 200:     # all of it in one piece
        out = re.split(r"(?<=[a-z)][.!]) (?=[A-Z])", out[0])
    gap = bool(seen) and any(b not in (a + 1, 1) for a, b in zip([0, *seen], seen))         # "1" again: the sauce begins
    return out, gap


def servings(lines):
    for pattern in SERVES:
        for line in lines:
            if len(line) < 160 and (m := pattern.search(line)):
                what = (m["what"] or "people").casefold()
                n, to = int(m["n"]), int(m["to"] or 0)
                if n:
                    alone = what in PEOPLE or re.match(r"(?i)serves|serving|portion|feeds", m[0])
                    return dict(serves=n, to=to if to > n else 0, what="people" if alone or what in ("and", "as", "to") else what)
    return dict(serves=0, to=0, what="people")


def read(lines, top_line=None):
    """top_line: the title of the window, for a page. Its name is then the line that stands there as well, because the first one is a menu.
    {"title", "serves", "to", "what", "goods", "steps", "gap"}, or RuntimeError with what was missing."""
    lines = [x for x in map(clean, lines) if x]
    lines = [x for n, x in enumerate(lines) if not n or x != lines[n - 1]]
    tops = [n for n, x in enumerate(lines) if heading(INGREDIENTS, x)]
    best = None
    for top in tops:                            # a page has "Ingredients" in its menu as well: the one that is followed by the most amounts, up to the next heading
        way = next((n for n in range(top + 1, len(lines)) if heading(METHOD, lines[n])), None)
        inside = lines[top + 1:way if way is not None else len(lines)]
        cut = next((n for n, x in enumerate(inside) if heading(AFTER, x) or heading(INGREDIENTS, x)), len(inside))
        found = goods(inside[:cut])
        score = sum(map(amount, found))
        if way is not None and score and (best is None or score > best[0]):
            best = score, top, way, found
    if best:
        _, top, way, found = best
        rest = lines[way + 1:]
    elif tops and not any(heading(METHOD, x) for x in lines):
        raise RuntimeError("I see the ingredients, but no heading such as Method or Directions, so I do not know where the steps begin. The rest may be further down")
    else:
        way = next((n for n, x in enumerate(lines) if heading(METHOD, x)), None)
        first = next((n for n, x in enumerate(lines) if amount(x)), None)
        if first is None or first > 6 or way is not None and way < first:
            raise RuntimeError("I found no recipe there. It needs its ingredients and its steps, with headings such as Ingredients and Method")
        top, n = first, first
        while n < len(lines) and n != way and len(lines[n]) < 90 and not NUMBERED.match(lines[n]) and (amount(lines[n]) or len(lines[n].split()) < 6 and lines[n][-1] not in ".!"):
            n += 1
        found, rest = goods(lines[first:n]), lines[(way + 1 if way == n else n):]
        if sum(map(amount, found)) < 2 or way is not None and way != n:
            raise RuntimeError("I found no recipe there. It needs its ingredients and its steps, with headings such as Ingredients and Method")
    end = next((n for n, x in enumerate(rest) if heading(AFTER, x) or heading(INGREDIENTS, x)), len(rest))
    todo, gap = steps([x for x in rest[:end] if not CONTROLS.fullmatch(x)])
    if not todo:
        raise RuntimeError("I found the ingredients, but no steps below the heading. The rest may be further down")
    if len(found) > MOST or len(todo) > MOST or any(len(x) > LONG for x in found + todo):
        raise RuntimeError("that is too long for one recipe")
    before = [x for x in lines[max(0, top - 60):top] if 2 < len(x) < 90 and not amount(x)]
    name = before[0] if before and top_line is None and not any(p.search(before[0]) for p in SERVES) else next((x for x in before if top_line and len(x) > 4 and x.casefold() in top_line.casefold()), "")
    return dict(servings(lines[max(0, top - 60):way or top] + lines[top:top + 3]), title=name, goods=found, steps=todo, gap=gap)


def stem(word):
    word = word.casefold()
    return word[:-3] + "y" if len(word) > 4 and word.endswith("ies") else word[:-2] if len(word) > 4 and re.search(r"(?:oes|ches|shes|sses|xes)$", word) else word[:-1] if len(word) > 3 and re.search(r"[^su]s$", word) else word


def content(text):
    return {stem(x) for x in re.findall(r"[^\W\d_]+(?:'\w+)?", text)} - {"the", "of", "a", "an", "some", "to", "and", "or", "for", "in", "with"}


def wanted(what, found):
    """The ingredients that have all of these words. More than one can: flour for the dough, and flour for the table."""
    words = content(what)
    return [x for x in found if words and words <= content(re.sub(r"\([^)]*\)", "", x))]


TIME = re.compile(r"(?i)(?<![\d.,/])(?P<n>\d{1,3}(?:\.\d)?)(?: ?(?:-|–|to|or) ?(?P<to>\d{1,3}))?(?: more)?[ -]?(?P<unit>hours?|hrs?|minutes?|mins?|seconds?|secs?)\b(?:(?:,| and)? (?P<more>\d{1,2}) ?(?:minutes?|mins?)\b)?")


def times(step):
    """How long the step says: [(seconds, "10 to 12 minutes")]."""
    out = []
    for m in TIME.finditer(step):
        each = dict(h=3600, m=60, s=1)[m["unit"][0].casefold()]
        out.append((round(float(m["n"]) * each) + 60 * int(m["more"] or 0), m[0].replace("–", " to ")))
    return [x for x in out if x[0]]


def amounts(step, found):
    """Does the step name amounts of its own? Those are not changed with the ingredients, and the user has to hear it."""
    known = set().union(*map(content, found)) - UNITS
    for m in re.finditer(r"(?<![\d/.,])\d[\d/.,]*(?: \d/\d)?[ -]?([a-z]+)(?: ([a-z]+))?", plain(step).casefold()):
        if m[1] in MEASURED or not TIME.match(m[0]) and {stem(m[1]), stem(m[2] or "")} & known:
            return True
    return False
