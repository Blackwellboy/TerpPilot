"""Which one of them? "Edit" stands in every row of a list, "Name" in the part for the bill and in the part for the parcel, and a brain that is told only role and name has to guess.

For those, and only for those, this finds the few words that tell them apart: the row or the box they are in, or the line of text before them.
It goes by the tree the driver writes, where what is inside of something stands below it, further in. A guess would be worse than nothing,
because then the wrong one gets pressed with confidence: where the tree can be read in two ways, nothing is said.

The driver (Cua Driver 0.85.0, uia/mod.rs) leaves out what has no name, no value and nothing to do, but what is inside of that keeps its depth. So a line that stands further in
than the one above it need not be in it: "- Text Ada" and then "    - [1] Button Edit" is a name, and beside it a box without a name that holds the button.
"""
import re
from bisect import bisect_left

LINE = re.compile(r'( *)- (?:\[(\d+)\] )?(\w+)(?: "(.*?)")?(?= \[| = "|\s*$)', re.S)
BEGIN = re.compile(r' *- (?:\[\d+\] )?(?:' + "|".join("""Button Calendar CheckBox ComboBox Edit Hyperlink Image ListItem List MenuBar MenuItem Menu ProgressBar RadioButton ScrollBar Slider Spinner StatusBar TabItem Tab Text
    ToolBar ToolTip TreeItem Tree Custom Group Thumb DataGrid DataItem Document SplitButton Window Pane HeaderItem Header Table TitleBar Separator SemanticZoom AppBar Unknown""".split()) + r')(?: "| = "| \[|\s*$)')
NAMELESS = re.compile(r"^ *- \[(\d+)\] (?:Edit|ComboBox|Spinner)(?! \")", re.M)
ROWS = {"ListItem", "DataItem", "TreeItem"}
FIELDS = {"Edit", "ComboBox", "Spinner", "Slider", "Document"}
PRESSED = {"Button", "SplitButton", "MenuItem", "CheckBox", "RadioButton", "Hyperlink", "TabItem", "Image", "Thumb", "ScrollBar", "Separator", "TitleBar", "StatusBar"}      # their names say what they do, not what they belong to
CLOSED = {"Text", "Image", "Separator", "Button", "CheckBox", "RadioButton", "Hyperlink", "Edit", "Slider", "ProgressBar", "ToolTip"}         # what stands further in below one of these is seldom in it
SHORT, MOST = 60, 6000              # characters: of what is said about one; about all together


def flat(text):
    return " ".join(str(text or "").replace("&", "").split()).rstrip(" :*").casefold()


def whole_lines(tree):
    """The driver writes a name as it is, with its line breaks. Without the row "Ada<break>London" its button would seem to be in the row above."""
    out = []
    for line in tree.split("\n"):
        if not out or BEGIN.match(line):
            out.append(line)
        else:
            out[-1] += "\n" + line
    return out


class Lines:
    """The tree, line by line: how deep, its number, role and name, where what is in it ends, and what it is in. A box that was left out has the role "" here. Two of them side by side look like one."""

    def __init__(self, tree, rows, whole=True):
        self.all, open_, known, self.whole = [], [], any("depth" in r for r in rows.values()), whole
        def shut():
            self.all[open_.pop()]["end"] = len(self.all)
        def add(deep, id, role, name, told):
            self.all.append(dict(deep=deep, id=id, role=role, name=name, told=told, up=open_[-1] if open_ else None))
            open_.append(len(self.all) - 1)
        for m in filter(None, map(LINE.match, whole_lines(tree))):
            deep, id = len(m[1]), int(m[2]) if m[2] else None
            told = " ".join(str((rows[id].get("label") if id in rows else m[4]) or "").split())
            name = told if m[4] is not None else ""             # a control without a name is given its value or the program's word for it as one
            while open_ and self.all[open_[-1]]["deep"] >= deep:
                shut()
            if known and id in rows:                            # the driver says which control this is in
                while (up := next((self.all[n]["id"] for n in reversed(open_) if self.all[n]["id"] is not None), None)) is not None and up != rows[id].get("parent_index"):
                    shut()
            while open_ and (box := self.all[open_[-1]])["role"] in CLOSED and not (id is None and flat(name) and flat(name) in flat(box["told"])) and not (known and id in rows and box["id"] is not None):
                shut()
            for d in range(self.all[open_[-1]]["deep"] + 2 if open_ else 0, deep, 2):
                add(d, None, "", "", "")
            add(deep, id, m[3], name, told)
        while open_:
            shut()
        self.at = {x["id"]: n for n, x in enumerate(self.all) if x["id"] is not None}
        self.named = {}
        for n, x in enumerate(self.all):
            self.named.setdefault((x["role"], x["told"]), []).append(n)
        self.fields = {flat(x["name"]) for x in self.all if x["role"] in FIELDS}

    def path(self, n):
        while n is not None:
            yield n
            n = self.all[n]["up"]

    def own(self, n, same):
        """The biggest part around it that has no other one of them in it."""
        best = n
        for up in self.path(n):
            if not self.all[up]["role"]:            # may be two
                continue
            if self.all[up]["role"] == "Window" or bisect_left(same, self.all[up]["end"]) - bisect_left(same, up) > 1:
                break
            best = up
        return best

    def words(self, some, field):
        """What these lines call something. The name of a field says nothing about the field itself."""
        out = []
        for x in (self.all[n] for n in some):
            if x["role"] not in PRESSED and re.search(r"\w", x["name"]) and not (field and flat(x["name"]) in self.fields) and flat(x["name"]) not in map(flat, out):
                out.append(x["name"])
        return out

    def inside(self, n, part, told, field):
        """The names of what it is in, then the text beside it there. For a row itself: what is written in it, unless that is told right after it anyway."""
        around = [x for x in self.path(n) if part <= x < n][::-1]
        beside = range(part + 1, min(self.all[part]["end"], part + 60))
        return self.words(around + [x for x in beside if x != n and x not in around and (part != n or self.all[x]["id"] not in told)], field)

    def box(self, n):
        """What it stands in, of what has a line."""
        return next((x for x in self.path(self.all[n]["up"]) if self.all[x]["role"]), None)

    def level(self, box):
        """What stands in this, one beside the other, as if the boxes that were left out were not there. Nothing if the end of it may be missing."""
        (n, end), out = (0, len(self.all)) if box is None else (box + 1, self.all[box]["end"]), []
        if end == len(self.all) and not self.whole:
            return []
        while n < end:
            if self.all[n]["role"]:
                out.append(n)
                n = self.all[n]["end"]
            else:
                n += 1
        return out

    def before(self, parts, want, field):
        """The words in front of each, where nothing in the tree holds them together: a heading, or a name on the same level.
        They can as well stand behind each. Then some come after the last one, too, as far in as those between them, and nobody can tell. A line at the foot of the window mostly stands further out."""
        boxes = {self.box(p) for p in parts}
        if len(boxes) != 1 or not (level := self.level(boxes.pop())):
            return None
        out, last, taken = [], -1, set(parts)
        beside = [n for n in level if n not in taken and (field or self.all[n]["role"] not in FIELDS)]         # the name of a field in front of a button: only left_of can see whether that one is beside it
        speaking = [n for n in beside if self.words([n], field)]
        if {self.all[n]["deep"] for n in speaking if n > parts[-1]} & {self.all[n]["deep"] for n in speaking if parts[0] < n < parts[-1]}:
            return None
        for p in parts:
            out.append(self.words(beside[bisect_left(beside, last + 1):bisect_left(beside, p)], field))
            last = p
        near = min(map(len, out))                   # the first of them has the title of the whole window in front of it as well
        return [out[parts.index(p)][-near:] for p in want] if near else None


def left_of(rows, ids):
    """The field on the same line, to the left of each: "Browse..." belongs to the box beside it. Only if all of them have one."""
    fields, out = [(f, "" if r.get("is_password") else (r.get("label") or "").strip()) for r in rows.values() if r["role"] in ("Edit", "ComboBox") and (f := r.get("frame"))], []
    for i in ids:
        me = rows[i].get("frame")
        near = [(me["x"] - f["x"] - f["w"], name) for f, name in fields if f["y"] <= me["y"] + me["h"] / 2 <= f["y"] + f["h"] and -2 <= me["x"] - f["x"] - f["w"] < 200] if me else []
        if not near or not min(near)[1]:            # one without a name is still the one beside it, and not the next but one
            return None
        out.append([min(near)[1]])
    return out


def code(row):
    """What the program itself calls a control, if that is a word: "btnRefresh", and not "1001"."""
    x = str(row.get("automation_id") or row.get("hint") or "")
    return x[:SHORT] if re.search(r"[^\W\d_]{3}", x) and not re.search(r"\d{4}|[{}]", x) else ""


def apart(some, title=False):
    """From the words of each, as few as tell them apart, or nothing. title: the first word of the first one may be that of all of them: "People, Ada", and then "Bo, Active", "Cy, Active". So it says more."""
    full = [set(map(flat, x)) for x in some if x]
    everywhere = set.intersection(*full) if len(full) > 1 else set()
    some = [[w for w in x if flat(w) not in everywhere] for x in some]
    kinds = lambda n: len({tuple(map(flat, x[:n])) for x in some if x})
    best = max((1, 2, 3), key=lambda n: (kinds(n), -n))
    if not any(some) or all(some) and kinds(best) < 2:
        return None
    long = [", ".join(x[:3 if title and not n else best]) for n, x in enumerate(some)]
    cut = [x if len(x) <= SHORT else x[:SHORT].rstrip() + "..." for x in long]
    return cut if len(set(cut)) == len(set(long)) else [x[:160] for x in long]


def context(tree, rows, told, order=True, whole=True):
    """{number: more to say about it} for those of the controls told that cannot be told apart. order: they are told in the order of the tree. whole: the driver got to its end."""
    out, sets, found = {}, {}, []
    told = {i: rows[i] for i in told if not rows[i].get("seen")}         # what was found in the picture has numbers of its own
    for i in told:
        name = (rows[i].get("label") or "").strip()
        if not name and rows[i]["role"] in FIELDS | PRESSED and (own := code(rows[i])):
            out[i] = {"called": own}
        sets.setdefault((rows[i]["role"], name, "" if name else code(rows[i])), []).append(i)
    nameless = {int(i) for i in NAMELESS.findall(tree or "")}
    lone = [i for i, r in rows.items() if r["role"] in ("Edit", "ComboBox", "Spinner") and (i in nameless or not (r.get("label") or "").strip())]
    if not tree or not lone and all(len(x) < 2 for x in sets.values()):
        return out
    lines = Lines(tree, rows, whole)
    near = labels(lines, [i for i in lone if i in lines.at])
    out.update({i: x for i, x in near.items() if i in told})
    after = [x["after"] for x in near.values()]
    alone = {i for i, x in near.items() if after.count(x["after"]) == 1}        # "First name" stands there for the bill and for the parcel: that alone does not tell them apart
    for (role, name, _), ids in sets.items():
        same, field = lines.named.get((role, " ".join(name.split())), []), role in FIELDS       # also those further down that are not told: what stands before the next one can belong to them
        theirs = set(same)
        if len(ids := [i for i in ids if lines.at.get(i) in theirs and i not in alone]) < 2:           # one number on two lines: the tree means another control by it
            continue
        row_of = lambda n, part: next((x for x in lines.path(n) if part <= x < n and lines.all[x]["role"] in ROWS and lines.all[x]["name"]), None)
        parts = {n: lines.own(n, same) for n in same}
        in_rows = {i: row_of(lines.at[i], parts[lines.at[i]]) for i in ids}
        clear = {i for i, r in in_rows.items() if order and None not in in_rows.values() and lines.all[r]["id"] in told}        # its row is told right before it, and so it is with all of them: "Ada Lovelace", "Edit", "Grace Hopper", "Edit"
        if len(clear) == len(ids) or 9 * (len(ids) - len(clear)) > MOST:
            continue
        want = [lines.at[i] for i in ids]
        said, key = apart([lines.inside(n, parts[n], told, field) for n in want]), "in"
        for other in () if said else (lambda: not field and left_of(rows, ids), lambda: len(set(parts.values())) == len(parts) and lines.before([parts[n] for n in same], [parts[n] for n in want], field)):
            said = said or (words := other()) and apart(words, title=ids[0] == lines.all[same[0]]["id"])
        if not said and len({re.sub(r"[\W\d_]+", "", x) for x in map(code, map(rows.get, ids))} - {""}) == len(ids):        # "txtBillingName", "txtParcelName"
            said, key = [code(rows[i]) for i in ids], "called"
        if said:
            found.append({i: {key: x} for i, x in zip(ids, said) if x and i not in clear})
    size = 0
    for some in sorted(found, key=len):             # of a huge window the smaller sets first, and each whole or not at all
        size += sum(len(x) + 8 for more in some.values() for x in more.values())
        if size > MOST:
            break
        for i, more in some.items():
            out[i] = out.get(i, {}) | more
    return out


def its_place(tree, rows, id):
    """For the question he gets before a press: what this one stands in, if several say the same. (words, is it a line of a list), or nothing unless it is certain.
    Stricter than context(): only what holds it in the tree counts, the nearest first, never what merely stands before or beside it, and no other one may be said to be in the same."""
    lines = Lines(tree or "", rows)
    n = lines.at.get(id)
    if n is None or lines.all[n]["role"] != rows[id]["role"]:
        return None
    same = lines.named.get((lines.all[n]["role"], lines.all[n]["told"]), ())
    if not 1 < len(same) <= 1000:
        return None

    def around(n):
        """What holds it, from the inside out: (is it a line of a list, the words)."""
        out, last = [], n
        for up in list(lines.path(n))[1:]:
            box = lines.all[up]
            if not box["role"]:                 # a box the driver left out may be two side by side, so what is in it is not certain to belong together
                last = up
                continue
            shared = bisect_left(same, box["end"]) - bisect_left(same, up) > 1
            if box["role"] == "Window" or shared and box["role"] not in ROWS:
                break
            some = [up] if box["role"] not in FIELDS else []
            within = range(up + 1, box["end"])
            if not shared and all(lines.all[k]["role"] for k in within):
                texts = [k for k in within if lines.all[k]["role"] == "Text" and lines.all[k]["name"] and not any(x > up and lines.all[x]["role"] in PRESSED for x in lines.path(k))] if len(within) < 60 else []       # the text in a button is its own name
                parts = {next(x for x in lines.path(k) if lines.all[x]["up"] == up) for k in texts}
                boxes = [x for x in parts if lines.all[x]["role"] != "Text" and x != last]
                if 0 < len(parts) < 9 and len(boxes) < 2 and not any(lines.all[k]["role"] in ROWS and not k <= n < lines.all[k]["end"] for k in within):       # two cards beside it: nobody knows which of them it is for
                    some += texts
            if said := lines.words(some, False):
                out.append((box["role"] in ROWS, said))
            last = up
        return sorted(out, key=lambda x: not x[0])          # "Actions" in the line of Ada: the line says more
    held = {k: around(k) for k in same}
    all_ = [{flat(w) for _, said in x for w in said} for x in held.values() if x]
    everywhere = set.intersection(*all_) if len(all_) > 1 else set()
    first = {k: next(((row, left) for row, said in x if (left := [w for w in said if flat(w) not in everywhere])), None) for k, x in held.items()}
    mine = first.pop(n)
    others = [x[1] for x in first.values() if x]
    if not mine or any(set(map(flat, mine[1])) <= set(map(flat, x)) for x in others):
        return None
    for most in (SHORT, 160):
        cut = lambda x: x if len(x := ", ".join(x)) <= most else x[:most].rstrip() + "..."
        if flat(cut(mine[1])) not in [flat(cut(x)) for x in others]:
            return cut(mine[1]), mine[0]
    return None


def labels(lines, ids):
    """The text in front of fields that have no name. In a form they take turns: text, field, text, field. Text behind the last one can mean that each text belongs to the field before it,
    unless they end with a colon; and where all the texts come first and then all the fields, the last text would go to the first field."""
    groups, out = {}, {}
    for i in ids:
        groups.setdefault(lines.box(lines.at[i]), []).append(i)
    for box, some in groups.items():
        level, ours = [lines.all[n] for n in lines.level(box)], set(some)
        at = [k for k, x in enumerate(level) if x["id"] in ours]
        if len(at) != len(some) or at[0] == 0:
            continue
        before = [level[k - 1] for k in at]
        if not all(b["role"] == "Text" and re.search(r"\w", b["name"]) and abs(b["deep"] - level[k]["deep"]) <= 2 for b, k in zip(before, at)):
            continue
        if any(k > 1 and level[k - 2]["role"] in ("CheckBox", "RadioButton") and not level[k - 2]["name"] for k in at):         # that text is what the tick is for
            continue
        behind, ends = [x["name"] for x in level[at[-1] + 1:] if x["role"] == "Text" and x["deep"] in {b["deep"] for b in before + level[at[0]:at[-1]] if b["role"] == "Text"}], (":", "*")
        if not behind or all(b["name"].endswith(ends) for b in before) and not any(x.endswith(ends) for x in behind):
            out.update({level[k]["id"]: {"after": b["name"][:SHORT]} for k, b in zip(at, before)})
    return out
