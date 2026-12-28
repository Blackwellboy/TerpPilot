"""What is read and done in Java programs, without any Java: a pretend bridge stands in for Java's own, with a small window of buttons, fields, lists, tables, trees and menus.
It proves that a window is written down with the right words, numbers and places; that a press, a choice and a text go where they were meant, or are refused before anything
was changed; that an emoji, which Java counts as two letters, moves nothing; that everything borrowed from Java is given back; and that each question gets its own answer.
    python lab/jab_test.py"""
import contextlib, ctypes, io, json, os, random, subprocess, sys, threading
from here import LAB, ROOT, SCRATCH
sys.path.insert(0, ROOT)
import jab

failed, HWND = [], 77
units = lambda s: s.encode("utf-16-le", "surrogatepass")


def check(name, ok, more=""):
    print(("PASS  " if ok else "FAIL  ") + name + (f"   {more!r}" if not ok else ""), flush=True)
    ok or failed.append(name)


def why(f, *a):
    """The words of the refusal, or None when it was not refused."""
    try:
        f(*a)
    except ValueError as e:
        return str(e)


# ---- the pretend Java --------------------------------------------------------
class Node:
    def __init__(self, role, name="", *kids, at=(0, 0, 100, 20), states="enabled,showing,visible", acts=(), text="", about="", value=None, low="", high="", step=1, keys=(), on=None):
        self.role, self.name, self.kids, self.at, self.states, self.acts, self.about, self.up = role, name, list(kids), at, set(states.split(",")), list(acts), about, None
        self.text, self.value, self.low, self.high, self.step, self.keys, self.on, self.did, self.caret, self.marked, self.shape, self.deaf, self.after = units(text), value, low, high, step, keys, on, [], 0, None, None, False, 0
        for x in self.kids:
            x.up = self


class Fn:
    """ctypes lets a function have argtypes, and so does this."""
    def __init__(self, f): self.f = f
    def __call__(self, *a): return self.f(*a)


class Java:
    """Each object that is handed out is a new loan, as in the real one, and has to be given back once."""
    def __init__(self, top):
        self.top, self.loans, self.next, self.wrong, self.windows, self.asked = top, {}, 100, [], {HWND: top}, 0
        for name in jab.FUNCTIONS:
            setattr(self, name, Fn(getattr(self, "_" + name)))
        self.Windows_run = lambda: None

    def lend(self, node):
        if node is None:
            return 0
        self.next += 1
        self.loans[self.next] = node
        return self.next

    def _isJavaWindow(self, hwnd): return hwnd in self.windows

    def _getAccessibleContextFromHWND(self, hwnd, vm, ac):
        vm._obj.value, ac._obj.value = 5, self.lend(self.windows[hwnd])
        return 1

    def _getAccessibleContextInfo(self, vm, ac, out):
        x, i = self.loans.get(ac), out._obj
        self.asked += 1
        if vm != 5 or x is None or x.deaf:
            return 0
        i.name, i.about, i.role, i.role_en, i.states, i.states_en = x.name, x.about, "Rolle", x.role, "deutsch", ",".join(sorted(x.states))
        i.index, i.kids, (i.x, i.y, i.wide, i.high) = x.up.kids.index(x) if x.up else 0, len(x.kids), x.at
        return 1

    def _getAccessibleChildFromContext(self, vm, ac, n):
        x = self.loans[ac]
        return self.lend(x.kids[n]) if 0 <= n < len(x.kids) else 0

    def _getAccessibleParentFromContext(self, vm, ac): return self.lend(self.loans[ac].up)

    def _releaseJavaObject(self, vm, ac):
        if self.loans.pop(ac, None) is None:
            self.wrong.append(ac)

    def _getAccessibleActions(self, vm, ac, out):
        x = self.loans[ac]
        out._obj.n = len(x.acts)
        for n, name in enumerate(x.acts):
            out._obj.all[n].name = name
        return 1

    def _doAccessibleActions(self, vm, ac, what, bad):
        x, name = self.loans[ac], what._obj.all[0].name
        if what._obj.n != 1 or name not in x.acts:
            return 0
        x.did.append(name)
        if name.casefold() in ("increment", "decrement"):
            new = float(x.value) + (x.step if name[0] in "iI" else -x.step)
            if float(x.low or "-inf") <= new <= float(x.high or "inf"):
                x.value = str(int(new)) if new == int(new) and "." not in str(x.value) else str(new).upper()              # 1E-17, as Java writes it
        if name == "toggleexpand":
            x.states ^= {"expanded"}
        return 1

    def _getAccessibleTextInfo(self, vm, ac, out, a, b):
        x = self.loans[ac]
        out._obj.size, out._obj.caret = len(x.text) // 2, x.caret
        return 1

    def _getAccessibleTextRange(self, vm, ac, first, last, buffer, room):
        x = self.loans[ac]                      # the last letter is in it, and nothing is given when it lies behind the end
        if not 0 <= first <= last < len(x.text) // 2 or last - first + 1 > room:
            self.wrong.append((first, last))
            return 0
        part = x.text[2 * first:2 * last + 2]
        ctypes.memmove(buffer, part, len(part))
        return 1

    def _getAccessibleTextSelectionInfo(self, vm, ac, out):
        x = self.loans[ac]
        if x.marked:
            out._obj.start, out._obj.end = x.marked
            out._obj.text = x.text[2 * min(x.marked):2 * max(x.marked)].decode("utf-16-le", "replace")[:1000]
        return 1

    def _setTextContents(self, vm, ac, value):
        x = self.loans[ac]
        x.did.append("text")
        if "fixed" not in x.states:
            x.text = units(value)
        return 1

    def _setCaretPosition(self, vm, ac, n): self.loans[ac].caret = n; return 1

    def number(self, ac, out, what):
        out.value = str(getattr(self.loans[ac], what) or "")
        return 1

    def _getCurrentAccessibleValueFromContext(self, vm, ac, out, n): return self.number(ac, out, "value")
    def _getMinimumAccessibleValueFromContext(self, vm, ac, out, n): return self.number(ac, out, "low")
    def _getMaximumAccessibleValueFromContext(self, vm, ac, out, n): return self.number(ac, out, "high")

    def _getAccessibleTableInfo(self, vm, ac, out):
        x, t = self.loans[ac], out._obj
        if not x.shape:
            return 0
        (t.rows, t.cols), t.ac, t.table = x.shape, self.lend(x), self.lend(x)
        return 1

    def _getAccessibleKeyBindings(self, vm, ac, out):
        x = self.loans[ac]
        out._obj.n = len(x.keys)
        for n, (letter, held) in enumerate(x.keys[:50]):
            out._obj.all[n].letter, out._obj.all[n].held = letter, held
        return bool(x.keys)

    def _clearAccessibleSelectionFromContext(self, vm, ac):
        x = self.loans[ac]
        x.did.append("clear")
        todo = list(x.kids)
        while todo:
            y = todo.pop()
            y.states.discard("selected")
            todo += y.kids

    def _addAccessibleSelectionFromContext(self, vm, ac, n):
        x = self.loans[ac]
        x.did.append(n)
        if "fixed" not in x.states:
            if x.role == "combo box":
                x = x.kids[0].kids[0]
            x.kids[n].states.add("selected")

    def _isAccessibleChildSelectedFromContext(self, vm, ac, n):
        return "selected" in self.loans[ac].kids[n].states


class Clock:
    """Time passes only when it is waited, or by `tick` with every look at it."""
    def __init__(self): self.t, self.tick = 1000.0, 0.0
    def time(self): return self.t
    def perf_counter(self): self.t += self.tick; return self.t


clock = Clock()


def bridge(*kids, name="Notes", role="frame"):
    java, clock.tick = Java(Node(role, name, *kids, at=(0, 0, 800, 600))), 0.0
    real, ctypes.CDLL = ctypes.CDLL, lambda dll: java
    try:
        b = jab.Bridge("pretend.dll")
    finally:
        ctypes.CDLL = real
    b.pump = lambda wait: setattr(clock, "t", clock.t + wait)
    return b, java


def ask(b, do, *a):
    """One question, as main() does it: what was read before is given back afterwards."""
    try:
        return getattr(b, do)(*a)
    finally:
        old, b.old = b.old, []
        b.free(old)


def look(b):
    """Reads the window. Gives the rows by their label, and all of it."""
    d = ask(b, "read", [HWND])
    json.dumps(d)
    return {r["label"]: r for r in d["elements"]}, d


# ---- the words ------------------------------------------------------------------
def words():
    for x, want in {"  a \n b ": "a b", "<html><b>Save</b><br>all": "Save all", " <HTML><head><title>x</title></head><body>Yes": "Yes", "<html><style>p{color:red}</style>No</html>": "No",
                    "a < b > c": "a < b > c", "<b>kept</b>": "<b>kept</b>", "": "", "<html>": "", "Größe\u00a0ändern": "Größe ändern",
                    "<html>Save &amp; close": "Save & close", "<html>a&nbsp;&nbsp;b &lt;b&gt; &#252;": "a b <b> ü", "Save &amp; close": "Save &amp; close"}.items():
        check(f"plain words of {x!r}", jab.plain(x) == want, jab.plain(x))
    names = ["Red", "Dark red", "Green", "", "Greenish", "Straße"]
    for want, n in {"red": 0, " RED ": 0, "dark": 1, "green": 2, "greeni": 4, "STRASSE": 5, "ark": 1, "aße": 5}.items():
        check(f"the entry for {want!r}", jab.one(want, names) == n)
    check("two entries that fit: both are named and none is taken", (s := why(jab.one, "gre", names)) and "2 entries" in s and "Green, Greenish" in s, s)
    check("the same entry twice is not guessed either", "2 entries" in (why(jab.one, "a", ["A", "a", "ab"]) or ""))
    check("no words fit nothing", all("is not here" in (why(jab.one, x, names) or "") for x in ("", "  ", "blue")) and "is not here" in (why(jab.one, "x", []) or ""))
    check("a long list of names stays short in the answer", len(why(jab.one, "zz", ["name %d" % i for i in range(5000)])) < 1000)
    rnd = random.Random(4)
    good = 0
    for _ in range(400):
        some = ["".join(rnd.choice("abÄß 😀1") for _ in range(rnd.randint(0, 4))) for _ in range(rnd.randint(1, 7))]
        want = rnd.choice(some)
        exact, said = [i for i, n in enumerate(some) if jab.flat(n) == jab.flat(want)], None
        try:
            said = jab.one(want, some)
        except ValueError:
            pass
        good += said == (exact[0] if len(exact) == 1 and jab.flat(want) else None)
    check("400 lists: an exact name is always found, and never when it stands there twice", good == 400, good)
    for text, n in {"a": 1, "😀": 2, "ä": 1, "\ud83d": 1, "": 0}.items():
        check(f"Java counts {n} for {text!r}", len(jab.coded(text)) == 2 * n)
    check("the answers of Java's bridge have the size its header gives them", [ctypes.sizeof(x) for x in (jab.Info, jab.Can, jab.Do, jab.Text, jab.Marked, jab.Table, jab.Key, jab.Keys)] == [6188, 131076, 16388, 12, 2056, 40, 8, 404],
          [ctypes.sizeof(x) for x in (jab.Info, jab.Can, jab.Do, jab.Text, jab.Marked, jab.Table, jab.Key, jab.Keys)])


# ---- reading --------------------------------------------------------------------
def table(rows, cols, at=None, tall=20, word="r{}c{}"):
    x = Node("table", "Prices", *[Node("label", word.format(r, i)) for r in range(rows) for i in range(cols)], at=at or (0, 0, 400, rows * tall))
    x.shape = rows, cols
    return x


def reading():
    save = Node("push button", "Save", at=(10, 10, 80, 20), acts=["click"])
    field = Node("text", "", states="enabled,showing,editable,single line", text="Zoë 😀", at=(100, 50, 200, 20))
    under = Node("text", "", states="enabled,showing,editable", text="x", at=(100, 120, 200, 20))
    far = Node("text", "", states="enabled,showing,editable", at=(100, 300, 200, 20))
    combo = Node("combo box", "Colour", Node("popup menu", "", Node("list", "", Node("label", "Red"), Node("label", "Blue", states="enabled,showing,selected"))))
    slider = Node("slider", "Volume", value="30", low="0", high="100")
    b, java = bridge(save, Node("push button", "", about="Go back"), Node("push button", "Hidden", states="enabled"), Node("scroll bar", "Bar"), Node("push button", "Grey", states="showing"),
                     Node("check box", "Loud", states="enabled,showing,checked"), Node("label", "Name:", at=(40, 50, 50, 20)), field, Node("label", "Town :", at=(100, 98, 60, 20)), under, far, combo, slider,
                     Node("password text", "Secret", text="hunter2", states="enabled,showing,editable"), Node("text", "", text="only\n to  read"), Node("panel", "", Node("push button", "Deep")),
                     Node("internal frame", "Inner", Node("push button", "Inside")), Node("page tab list", "", Node("page tab", "Tab 1", Node("push button", "On tab"))), name='My "own" ünit')
    rows, d = look(b)
    tree = d["tree_markdown"]
    check("the window's name leads the tree", tree.splitlines()[0] == '- Window "My \\"own\\" ünit"', tree)
    check("the numbers go up from 1, and each token has its own", [r["element_index"] for r in d["elements"]] == list(range(1, len(d["elements"]) + 1)) and all(r["element_token"] == f"{d['snapshot_id']}:{r['element_index']}" for r in d["elements"]))
    check("a place is given as left, top, width and height", rows["Save"]["frame"] == dict(x=10, y=10, w=80, h=20), rows["Save"])
    check("a button without a name has the words of its tip", "Go back" in rows)
    check("what does not show, and scroll bars, are left out", "Hidden" not in tree and "Bar" not in tree)
    check("greyed out and ticked are told", rows["Grey"]["enabled"] is False and rows["Save"]["enabled"] is True and rows["Loud"]["selected"] is True and rows["Save"]["selected"] is None)
    empty = {r["label"]: r["selected"] for r in look(bridge(Node("check box", "Copy", states="enabled,showing"), Node("radio button", "Friday", states="enabled,showing"), Node("push button", "Go"))[0])[1]["elements"]}
    check("an empty box is off, and not half ticked", empty.get("Copy") is False and empty.get("Friday") is False and empty.get("Go", 0) is None, empty)
    boxes = [Node("check box", name, states="enabled,showing,indeterminate" + extra) for name, extra in (("Some", ""), ("Both", ",checked"))]
    cells = table(1, 4)
    for cell, states in zip(cells.kids, ({"selected", "indeterminate"}, {"checked", "indeterminate"}, {"checked"}, set())):
        cell.role, cell.name = "check box", ""
        cell.states.update(states)
    mixed, _ = look(bridge(*boxes, cells)[0])
    check("a partly checked box stays mixed even with the checked flag", all(mixed[x.name]["selected"] is None for x in boxes))
    check("unnamed checkbox cells say mixed independently of row selection", mixed.get("mixed, mixed, checked, not checked", {}).get("selected") is True, list(mixed))
    check("a field takes the label before it, without the colon", rows.get("Name", {}).get("value") == "Zoë 😀", list(rows))
    check("or the one right above it", rows.get("Town", {}).get("value") == "x", list(rows))
    check("and none that is far away", rows.get("", {}).get("frame", {}).get("y") == 300, list(rows))
    check("a drop-down tells its entries and the chosen one", (rows["Colour"]["options"], rows["Colour"]["value"]) == (["Red", "Blue"], "Blue"), rows["Colour"])
    check("a slider tells where it stands and how far it goes", (rows["Volume"]["value"], rows["Volume"]["range"]) == ("30", ["0", "100"]), rows["Volume"])
    check("a password is never read", rows["Secret"]["value"] == "" and rows["Secret"]["is_password"] and "hunter2" not in json.dumps(d))
    check("text that can only be read stands there as text", '- Text "only to read"' in tree, tree)
    check("parts in a panel are found, those on a tab belong to the tab", rows["Deep"]["parent_index"] is None and rows["On tab"]["parent_index"] == rows["Tab 1"]["element_index"])
    check("a window in the window is named", '  - Window "Inner"\n    - [' in tree, tree)
    look(b); n = len(java.loans)
    for _ in range(3):
        look(b)
    check("all that Java lent for the last reading is given back, once", len(java.loans) == n and not java.wrong, (n, len(java.loans), java.wrong))
    check("an old number is not taken for a new one", "not in the last reading" in why(b.click, rows["Save"]["element_token"]) and not save.did)
    java.windows[88] = Node("window", "Popup", Node("push button", "Late"), Node("label", "Name:", at=(40, 300, 50, 20)))
    d = ask(b, "read", [HWND, 88])
    check("a second window is in the same reading, and each part knows its own", {r["label"]: r["window"] for r in d["elements"]}.get("Late") == 88 and d["elements"][0]["window"] == HWND)
    check("a label of another window is no label here", d["elements"][[r["frame"]["y"] for r in d["elements"]].index(300)]["label"] == "", d["elements"])
    check("a window that is not Java's is refused", "says nothing about this window" in (why(b.read, [5]) or ""))
    b, java = bridge(*[Node("push button", f"b{i}") for i in range(400)])
    clock.tick = .01
    rows, d = look(b)
    check("a window that takes too long is cut off, and that is said once", 50 < len(rows) < 400 and d["tree_markdown"].count("too big to be read") == 1, len(rows))
    gone = Node("push button", "Gone")
    b, java = bridge(Node("push button", "A"), gone, Node("push button", "B")); gone.deaf = True
    check("one part that vanishes meanwhile does not spoil the rest", list(look(b)[0]) == ["A", "B"])


def long_ones():
    b, java = bridge(table(3, 2))
    rows, d = look(b)
    check("a short table is read whole, a row with all its cells", list(rows) == ["Prices", "r0c0, r0c1", "r1c0, r1c1", "r2c0, r2c1"], list(rows))
    check("each row has its own strip of the table", [rows[f"r{n}c0, r{n}c1"]["frame"] for n in range(3)] == [dict(x=0, y=20 * n, w=400, h=20) for n in range(3)], d["elements"])
    for rows_, cols, whole in ((75, 2, True), (76, 2, False), (150, 1, True), (151, 1, False)):
        b, java = bridge(Node("viewport", "", table(rows_, cols), at=(0, 0, 400, 100)))
        _, d = look(b)
        check(f"{rows_} rows with {cols} columns: " + ("all" if whole else "only those near"), ("not listed" not in d["tree_markdown"]) == whole and (len(d["elements"]) == rows_ + 1) == whole, len(d["elements"]))
    for slid, first, last in ((0, 0, 11), (10000, 495, 511), (19900, 990, 1000)):
        b, java = bridge(Node("viewport", "", table(1000, 1, at=(0, -slid, 400, 20000)), at=(0, 0, 400, 100)))
        _, d = look(b)
        have = [r["label"] for r in d["elements"][1:]]
        check(f"slid down by {slid}: the rows in view, and five on both sides", have == [f"r{i}c0" for i in range(first, last)], (have[:1], have[-1:]))
        check(f"slid down by {slid}: the rest is counted", f"{1000 - last + first} more rows of this table" in d["tree_markdown"], d["tree_markdown"][-200:])
    b, java = bridge(table(0, 0), Node("list", "Empty"))
    check("an empty table and an empty list are no trouble", len(look(b)[0]) == 2)
    leaf = Node("label", "Leaf", states="enabled,showing,selected")
    shut = Node("label", "Shut", Node("label", "Unseen"))
    b, java = bridge(Node("tree", "Files", Node("label", "Open", leaf, shut, states="enabled,showing,expanded")))
    rows, d = look(b)
    check("a tree: open branches are read, closed ones are named", list(rows) == ["Files", "Open", "Leaf", "Shut"] and rows["Open"]["open"] is True and rows["Shut"]["open"] is False and "open" not in rows["Leaf"], rows)
    check("a tree: each knows the one above it", rows["Leaf"]["parent_index"] == 2 and rows["Open"]["parent_index"] == 1 and rows["Leaf"]["selected"] is True)
    b, java = bridge(Node("tree", "Big", *[Node("label", f"n{i}") for i in range(900)]))
    _, d = look(b)
    check("a huge tree ends, and says how many are left", len(d["elements"]) == 501 and "400 more here are not listed" in d["tree_markdown"], (len(d["elements"]), d["tree_markdown"][-60:]))


# ---- doing ----------------------------------------------------------------------
def pressing():
    save, german, dead, grey = Node("push button", "Save", acts=["wiggle", "click"]), Node("push button", "Sichern", acts=["klicken", "mehr"]), Node("push button", "Dead"), Node("push button", "Grey", states="showing", acts=["click"])
    b, java = bridge(save, german, dead, grey, Node("menu", "File"), Node("page tab list", "", Node("page tab", "One"), Node("page tab", "Two")), Node("list", "Fruit", Node("label", "Fig"), Node("label", "Plum")), table(3, 2))
    rows, _ = look(b); to = lambda name: rows[name]["element_token"]
    b.click(to("Save")); b.click(to("Sichern"))
    check("a button is clicked, also where Java speaks German", (save.did, german.did) == (["click"], ["klicken"]), (save.did, german.did))
    check("what cannot be pressed is said", "cannot be pressed" in why(b.click, to("Dead")))
    check("a greyed out one is not pressed", "disabled" in why(b.click, to("Grey")) and not grey.did)
    check("a menu is no button", "use menu" in why(b.click, to("File")))
    b.click(to("Two")); tabs = java.top.kids[5]
    check("a tab without a press is chosen by its place", tabs.did == [1] and "selected" in tabs.kids[1].states, tabs.did)
    b.click(to("Plum")); fruit = java.top.kids[6]
    check("a row is chosen, and what was chosen before is not any more", fruit.did == ["clear", 1])
    b.click(to("r2c0, r2c1")); t = java.top.kids[7]
    check("a row of a table is chosen by its first cell", t.did == ["clear", 4], t.did)
    t.kids[5].name = "changed"
    check("a row that says something else now is not chosen", "now says 'r2c0, changed'" in (why(b.click, to("r2c0, r2c1")) or "") and t.did == ["clear", 4])
    save.name = "Delete all"
    check("a button that says something else now is not pressed", "now says 'Delete all'" in (why(b.click, to("Save")) or "") and save.did == ["click"])
    german.states.discard("showing")
    check("one that is hidden now is not pressed", "does not show" in (why(b.click, to("Sichern")) or "") and len(german.did) == 1)
    dead.deaf = True
    check("one that is gone is said to be gone", "not there any more" in (why(b.click, to("Dead")) or ""))
    check("made-up numbers are refused", all(why(b.click, x) for x in ("", "java1:1", f"java{b.n}:0", f"java{b.n}:999", f"java{b.n}:", f"java{b.n}:x", None, 7)))
    fruit.states.add("fixed")
    check("a row that does not get chosen is not called chosen", "was not selected" in (why(b.click, to("Fig")) or ""))
    b.held.clear()
    leaf = Node("label", "Leaf"); tree = Node("tree", "Files", Node("label", "Top"), Node("label", "Open", Node("label", "Other"), leaf, states="enabled,showing,expanded"))
    b, java = bridge(tree); rows, _ = look(b); b.click(rows["Leaf"]["element_token"])
    check("an item deep in a tree: the whole tree is cleared, and the item chosen in its branch", tree.did == ["clear"] and tree.kids[1].did == [1] and "selected" in leaf.states, (tree.did, tree.kids[1].did))
    branch, other = tree.kids[1], tree.kids[0]
    branch.kids.remove(leaf); other.kids.append(leaf); leaf.up = other
    check("moving a live item to another branch cannot select its old neighbour", why(b.click, to("Leaf")) and tree.did == ["clear"] and branch.did == [1], (tree.did, branch.did))
    look(b)
    check("the extra look at the branch gives back its loans once", set(java.loans) == set(b.held) and not java.wrong)
    for kind in ("list", "tree", "table"):
        group = Node(kind, "Places", Node("label", "Paris"), Node("label", "London"))
        group.shape = 2, 1
        b, java = bridge(group); rows, _ = look(b)
        for state, change in (("enabled", "disabled"), ("showing", "hidden")):
            group.states.remove(state)
            n = len(group.did)
            check(f"a row is left alone when the {kind} is {change}", why(b.click, to("London")) and len(group.did) == n, group.did[n:])
            group.states.add(state)
        if kind == "list":
            group.kids.reverse()
            n = len(group.did)
            check("a list that changed order is not pressed at the old place", why(b.click, to("London")) and len(group.did) == n, group.did[n:])


def setting():
    colours = Node("list", "", *[Node("label", x) for x in ("Red", "Dark red", "Blue")])
    combo, stuck = Node("combo box", "Colour", Node("popup menu", "", colours)), Node("combo box", "Stuck", Node("popup menu", "", Node("list", "", Node("label", "Only"))), states="enabled,showing,fixed")
    branch, single = Node("label", "Branch", Node("label", "Sub"), acts=["toggleexpand"]), Node("label", "Single")
    slider = Node("slider", "Volume", value="30", low="0", high="200", step=5, acts=["Increment", "Decrement"])
    spin = Node("spinbox", "Count", value="1", low="-3", high="9", acts=["increment", "decrement"])
    half = Node("spinbox", "Half", value="1.0", step=.5, acts=["increment", "decrement"]); fixed = Node("spinbox", "Fixed", value="1"); day = Node("spinbox", "Day", value="Monday", acts=["increment", "decrement"])
    b, java = bridge(combo, stuck, Node("tree", "Tree", branch, single), slider, spin, half, fixed, day, Node("check box", "Tick"))
    rows, _ = look(b); put = lambda name, value: b.set(rows[name]["element_token"], value)
    put("Colour", "red"); check("a drop-down: the exact name goes before a longer one", combo.did == [0], combo.did)
    check("a drop-down: a word that is not there changes nothing", "There is: Red, Dark red, Blue" in (why(put, "Colour", "Pink") or "") and combo.did == [0])
    check("a drop-down that does not follow is not called chosen", "was not chosen" in (why(put, "Stuck", "only") or ""))
    put("Branch", "Open"); check("a branch opens", branch.did == ["toggleexpand"])
    rows, _ = look(b); put("Branch", "expanded"); check("an open one stays open, and is not closed by saying open again", branch.did == ["toggleexpand"] and "expanded" in branch.states)
    put("Branch", "closed"); check("and it closes", "expanded" not in branch.states)
    check("other words for a branch are refused, and one with nothing under it", "open" in (why(put, "Branch", "maybe") or "") and "nothing to open" in (why(put, "Single", "open") or ""))
    check("a check box takes no value", "takes no value" in (why(put, "Tick", "on") or ""))
    for value, end in (("50", "50"), ("35", "35"), ("50%", "100"), (" 0 % ", "0"), ("100%", "200")):
        put("Volume", value); check(f"a slider from 0 to 200 set to {value!r} stands at {end}", slider.value == end, slider.value)
    n = len(slider.did)
    for value in ("201", "-1", "101%", "loud", "", "%"):
        s = why(put, "Volume", value); check(f"a slider refuses {value!r} and does not move", s and slider.value == "200" and len(slider.did) == n, s)
    check("a value between two steps: it says that it does not go there exactly", "does not go to 12 exactly" in (why(put, "Volume", "12") or ""))
    put("Count", "-3"); check("a counter goes below zero", spin.value == "-3" and spin.did == ["decrement"] * 4, spin.value)
    put("Count", "9"); check("and up to its end", spin.value == "9"); check("not above", "goes from -3 to 9" in (why(put, "Count", "10") or "") and spin.value == "9")
    for value, end in (("2.5", "2.5"), ("1,5", "1.5"), ("-2", "-2.0")):
        put("Half", value); check(f"a counter without ends, in halves, set to {value!r}", half.value == end, half.value)
    check("one that has no arrows, or no number, is left alone", "cannot be moved" in (why(put, "Fixed", "2") or "") and "cannot be moved" in (why(put, "Day", "2") or "") and not day.did)
    many, tenth = Node("spinbox", "Many", value="999", high="2000000", acts=["increment", "decrement"]), Node("spinbox", "Tenth", value="0.0", low="0.0", step=.1, acts=["increment", "decrement"])
    great = Node("spinbox", "Great", value="1.0E7", acts=["increment", "decrement"])
    b, java = bridge(many, tenth, great); rows, _ = look(b); put = lambda name, value: b.set(rows[name]["element_token"], value)
    for value, end in (("1,000", "1000"), ("1,002 pieces", "1002"), ("1.001,0", "1001"), ("1,003.00", "1003")):
        put("Many", value); check(f"a counter set to {value!r} stands at {end}", many.value == end, many.value)
    for value in ("1 000", "1.2.3", "1,00,000", "1'000", "1e3", "5-7"):
        s = why(put, "Many", value); check(f"{value!r} is refused, not read as its first digits", "is not a number" in (s or "") and many.value == "1003", (s, many.value))
    many.value = "999999"; put("Many", "1.000.000"); check("a million with points", many.value == "1000000", many.value)
    many.value = "1000000000"; many.high = ""; put("Many", "1000000001"); check("large numbers that differ by one are not the same", many.value == "1000000001", many.value)
    for value, end in (("0.3", .3), ("0,7", .7), ("0.1", .1), ("0.0", 0)):
        s = why(put, "Tenth", value); check(f"a counter in steps of 0.1 goes to {value}", s is None and abs(float(tenth.value) - end) < 1e-9, (s, tenth.value))
    n = len(tenth.did); s = why(put, "Tenth", "0"); check("and is known to stand there", s is None and len(tenth.did) == n, (s, tenth.value))
    check("but nothing between two steps counts as there", "exactly" in (why(put, "Tenth", "0.25") or ""))
    s = why(put, "Great", "10000001"); check("a number as Java writes large ones", s is None and float(great.value) == 10000001, (s, great.value))
    b, java = bridge(fixed); rows, _ = look(b); put = lambda name, value: b.set(rows[name]["element_token"], value)
    put("Fixed", "1"); check("one that stands there already needs no arrows", not fixed.did)


def writing():
    line, page = Node("text", "Line", states="enabled,showing,editable,single line", acts=["insert-break", "caret-end"]), Node("text", "Page", states="enabled,showing,editable", acts=["insert-break"], text="ab")
    secret, fixed = Node("password text", "Secret", states="enabled,showing,editable"), Node("text", "Fixed", states="enabled,showing,editable,fixed", text="old")
    b, java = bridge(line, page, secret, fixed); rows, _ = look(b); put = lambda name, value: b.set(rows[name]["element_token"], value)
    says = lambda x: x.text.decode("utf-16-le", "surrogatepass")
    check("without a click no field has the cursor", all("no box" in (why(*x) or "") for x in ((b.type, "x"), (b.key, "end"))))
    for value in ("Zoë", "", "日本語 😀👩‍👩‍👧", "\u202eright", "a" * 1000, "😀" * 500):
        put("Line", value); check(f"written as it is: {value[:12]!r}, {len(value)} long", says(line) == value)
    n = len(line.did)
    for value in ("a" * 1001, "😀" * 500 + "a"):
        check("one letter more than Java takes: nothing is written", "takes at most 1000" in (why(put, "Line", value) or "") and "is 1001" in why(put, "Line", value) and len(line.did) == n)
    check("two lines do not go into a field with one", "only one line" in (why(put, "Line", "a\r\nb") or "") and len(line.did) == n)
    put("Page", "a\r\nb"); check("but into one with more, and with Java's own line end", says(page) == "a\nb")
    check("a password is never typed", "by the user himself" in (why(put, "Secret", "x") or "") and not secret.did)
    reads, real = [], java.getAccessibleTextSelectionInfo
    java.getAccessibleTextSelectionInfo = lambda *args: reads.append(True) or real(*args)
    check("nor is its selection read before refusing to type", "himself" in (why(b.type, "x") or "") and not reads and not secret.did)
    java.getAccessibleTextSelectionInfo = real
    check("a field that did not take it is not called written", "now says 'old'" in (why(put, "Fixed", "new") or ""))
    b.click(rows["Page"]["element_token"]); page.text, page.caret, page.marked = units("😀bc"), 2, None
    b.type("ä👍"); check("typed at the cursor, behind an emoji", says(page) == "😀ä👍bc" and page.caret == 5, (says(page), page.caret))
    for marked in ((2, 5), (5, 2)):
        page.text, page.marked = units("ab123cd"), marked; b.type("X"); check(f"what is marked is replaced, marked from {marked[0]} to {marked[1]}", says(page) == "abXcd" and page.caret == 3, says(page))
    for call in ("getAccessibleTextInfo", "getAccessibleTextRange", "getAccessibleTextSelectionInfo"):
        page.text, page.marked, page.caret, n = units("abcd"), (1, 3) if call.endswith("SelectionInfo") else None, 2, len(page.did)
        real = getattr(java, call)
        def missed(*args):
            setattr(java, call, real)
            return 0
        setattr(java, call, missed)
        s = why(b.type, "X")
        check(f"when {call} fails once, typing leaves the whole field alone", s and says(page) == "abcd" and len(page.did) == n, (s, says(page)))
    real = java.getAccessibleTextRange
    for change in ("partial", "disabled", "selection changed"):
        page.text, page.marked, page.caret, n = units("abcd"), (1, 3), 2, len(page.did)
        def changed(vm, ac, first, last, buffer, room):
            java.getAccessibleTextRange = real
            if change == "disabled": page.states.remove("enabled")
            if change == "selection changed": page.text = units("a12d")
            return real(vm, ac, first, 1 if change == "partial" else last, buffer, room)
        java.getAccessibleTextRange = changed
        s = why(b.type, "X")
        check(f"a successful but {change} reading stops before typing", s and len(page.did) == n, (s, says(page)))
        page.states.add("enabled")
    page.text, page.marked = units("a" + "c" * 2400 + "b"), (1, 2401)
    b.type("X"); check("even a long selection can be replaced", says(page) == "aXb")
    page.text, page.marked, page.caret = units("c" * 2500), None, 10
    check("typing into a long text is refused, and the text stays whole", "Nothing was changed" in (why(b.type, "x") or "") and says(page) == "c" * 2500)
    page.text, page.caret = units("c" * 2500), 0
    check("also at its very beginning, where a cut would be easy to miss", "Nothing was changed" in (why(b.type, "x") or "") and len(page.text) == 5000, len(page.text))
    page.states.discard("editable"); page.text = units("ab")
    check("a field that was locked meanwhile takes nothing", "only be read" in (why(b.type, "x") or "") and says(page) == "ab"); page.states.add("editable")
    rnd, good = random.Random(9), 0
    for _ in range(200):
        parts = ["".join(rnd.choice("ab é😀\n漢") for _ in range(rnd.randint(0, 9))) for _ in range(4)]
        a, m = len(units(parts[0])) // 2, len(units(parts[1])) // 2
        page.text, page.caret, page.marked = units(parts[0] + parts[1] + parts[2]), a, (a, a + m) if m else None
        b.type(parts[3]); good += says(page) == parts[0] + parts[3] + parts[2] and page.caret == a + len(units(parts[3])) // 2
    check("200 texts, typed into anywhere: only what was marked goes, and the cursor stands behind it", good == 200, good)
    for n in (0, 1, 1999, 2000, 2001, 3999, 4000, 4001, 9000):
        x = b.box; page.text = units("a" + "😀" * 5000)[:2 * n]
        check(f"{n} letters are read whole, up to the most that is wanted", x.raw(4000)[0] == page.text[:8000] and x.raw(10000)[0] == page.text)
    check("Java was never asked for letters behind the end", not java.wrong, java.wrong[:3])
    b.key("enter"); check("enter in a field with more lines", page.did[-1] == "insert-break")
    check("a key the field knows nothing of", "nothing happens there with home" in (why(b.key, "home") or ""))
    b.click(rows["Line"]["element_token"]); n = len(line.did)
    check("enter is not pressed where Java would do nothing without a word", "enter cannot be pressed" in (why(b.key, "return") or "") and len(line.did) == n)
    b.key("ctrl+end"); check("another key is", line.did[-1] == "caret-end")
    real, n = java.getAccessibleActions, len(line.did)
    java.getAccessibleActions = lambda *args: line.states.remove("showing") or real(*args)
    check("a field hidden while its keys were read gets no key", why(b.key, "ctrl+end") and len(line.did) == n)
    java.getAccessibleActions = real; line.states.add("showing")
    token = rows["Line"]["element_token"]
    check("a current token in another window takes no click or value", why(b.click, token, 88) and why(b.set, token, "wrong", 88) and len(line.did) == n)
    b.click(token, HWND); b.set(token, "right", HWND)
    check("its own window still takes the value", says(line) == "right")
    line.text = b""; ask(b, "read", [HWND]); ask(b, "read", [HWND]); b.type("ok"); check("the cursor's field outlives new readings", says(line).endswith("ok"))
    for change in ("disabled", "renamed"):
        if change == "disabled": line.states.remove("enabled")
        else: line.name = "Other"
        n = len(line.did)
        check(f"a field that is now {change} takes neither letters nor keys", all(why(*x) for x in ((b.type, "x"), (b.key, "ctrl+end"))) and len(line.did) == n)
        line.states.add("enabled"); line.name = "Line"
    java.windows[88] = Node("frame", "Other", Node("text", "Line", states="enabled,showing,editable"))
    ask(b, "read", [88]); n = len(line.did)
    check("letters and keys for another window stay out of this field", all(why(*x, 88) for x in ((b.type, "x"), (b.key, "ctrl+end"))) and len(line.did) == n)
    b.type("x", HWND); check("the same field in its own window still takes them", says(line).endswith("x"))
    line.states.discard("showing"); check("but not the field itself", "no box" in (why(b.type, "x") or ""))


def menus():          # Java gives a letter as its key, so always a capital: a small a is the 1 of the number pad
    item = lambda name, *keys, states="enabled,visible": Node("menu item", name, keys=keys, states=states, acts=["click"])
    save, twin, grey = item("Save\u2026", ("S", 2)), item("Same"), item("Undo", ("\x1a", 2), states="visible")
    b, java = bridge(Node("root pane", "", Node("layered pane", "", Node("menu bar", "", Node("menu", "File", save, Node("separator", "x"), item(""), Node("menu", "Export", item("As picture...", ("E", 11)), item("As text", ("T", 8)))),
                     Node("menu", "Edit", grey, item("Run", ("\x05", 256)), item("Run all", ("\x0c", 257)), twin, item("same"), item("Both", ("B", 8), ("C", 2)))))))
    all_ = b.menus(HWND)
    check("the whole menu bar, with its shortcuts", all_ == [[["File", "Save"], True, "ctrl+s"], [["File", "Export", "As picture"], True, "ctrl+alt+shift+e"], [["File", "Export", "As text"], True, ""], [["Edit", "Undo"], False, "ctrl+z"], [["Edit", "Run"], True, "f5"],
          [["Edit", "Run all"], True, "shift+f12"], [["Edit", "Same"], True, ""], [["Edit", "same"], True, ""], [["Edit", "Both"], True, "ctrl+c"]], all_)
    b2, _ = bridge(Node("menu bar", "", *[item(f"k{n}", (chr(n), held)) for n, held in ((127, 514), (127, 512), (40, 514), (34, 515), (155, 513), (8, 520), (225, 514), (3, 514), (40, 2))], item("two", ("K", 8), ("\x7f", 514))))
    said = [x[2] for x in b2.menus(HWND)]
    check("keys without a letter have their names, one that is not known or stands alone has none, and a bracket stays a bracket", said == ["ctrl+delete", "", "ctrl+down", "ctrl+shift+pagedown", "shift+insert", "alt+backspace", "ctrl+down", "", "ctrl+(", "ctrl+delete"], said)
    b.press(HWND, ["file", " SAVE "]); check("an entry is pressed by its words", save.did == ["click"])
    check("a greyed out one is not", "greyed out" in (why(b.press, HWND, ["Edit", "Undo"]) or "") and not grey.did)
    check("nor one of two with the same words", "2 entries fit" in (why(b.press, HWND, ["Edit", "Same"]) or "") and not twin.did)
    check("nor one that is not there, or only a menu", all("is not in the menu" in (why(b.press, HWND, x) or "") for x in (["File", "Quit"], ["Save"], ["File"], ["File", "Export"], ["File", "Save", "More"], [])))


# ---- out of view ------------------------------------------------------------------
def finding():
    b, java = bridge(Node("push button", "r1c0"), table(40, 2)); look(b)
    check("a row is found by words across its cells, with its table and the count", b.find(" R33c0,  r33C1") == [2, 33, 40])
    check("the first of several", b.find("c0") == [2, 0, 40]); check("the last row, too", b.find("r39") == [2, 39, 40])
    before = len(java.loans); check("nothing fits: nothing", b.find("nowhere") is None); check("and the 80 cells that were looked through are given back", len(java.loans) - before < 5 and not java.wrong, (before, len(java.loans)))
    b, java = bridge(table(1000, 1)); look(b); clock.tick = .5
    asked, seen, hit = 0, java.asked, None
    while hit is None and asked < 50:
        hit, asked = b.find("r950c0"), asked + 1
    check("a long search takes several questions and goes on where it was", hit == [1, 950, 1000] and 1 < asked < 50, (hit, asked))
    check("no row is read twice for that", java.asked - seen == 951, java.asked - seen)
    b.find("r950c0"); part = java.asked; b.find("r5c0"); check("other words begin at the top again", java.asked - part == 6, java.asked - part)
    def search(b, query):
        for n in range(1, 60):
            if (hit := b.find(query)) or b.far[0] == "":
                return hit, n
    first, second = table(1000, 1), table(1000, 1, word="s{}c{}"); second.name = "More"
    b, java = bridge(first, second); rows, _ = look(b); clock.tick = .5; n = rows["More"]["element_index"]
    for want in (5, 950):
        hit, asked = search(b, f"s{want}c0"); check(f"two tables of one size: row {want} of the second is found", hit == [n, want, 1000] and asked > 1, (hit, asked))
    seen = java.asked; search(b, "nowhere"); check("and no row of either is read twice", java.asked - seen == 2000, java.asked - seen)
    b.find("s5c0"); first.shape = 500, 1; ask(b, "read", [HWND]); check("a table that has changed is searched from the top", search(b, "r5c0")[0] == [1, 5, 500])
    first.shape = 1000, 1; look(b); b.find("s5c0"); java.windows[88] = Node("frame", "Other", table(1000, 1, word="s{}c{}")); ask(b, "read", [88]); hit, _ = search(b, "s5c0")
    check("the same words in another window begin at its top", hit == [1, 5, 1000], hit); clock.tick = 0
    wide, small = Node("list", "Wide", at=(0, -300, 400, 2000)), Node("table", "Small", at=(0, 0, 50, 500)); small.shape = 0, 1
    fits = Node("list", "Fits", at=(0, 0, 900, 102))
    b, java = bridge(Node("viewport", "", small, at=(0, 0, 50, 100)), Node("viewport", "", Node("panel", "", wide), at=(0, 0, 400, 100)), Node("viewport", "", fits, at=(0, 0, 900, 100)), Node("list", "Free", at=(0, 0, 999, 9999)))
    rows, _ = look(b); n = rows["Wide"]["element_index"]
    check("the largest part with something to scroll", list(b.slides()) == [n, (0, -300, 400, 1700), (0, 0, 400, 100)], b.slides())
    check("one that is asked for", b.slides(rows["Small"]["element_index"])[0] == rows["Small"]["element_index"]); check("nothing to scroll in one that fits, or slides in nothing", b.slides(rows["Fits"]["element_index"]) is None and b.slides(rows["Free"]["element_index"]) is None)


# ---- questions and answers -----------------------------------------------------------
def talking():
    b, java = bridge(*[Node("push button", f"b{i}") for i in range(30)]); clock.tick, out = .05, io.StringIO()
    with contextlib.redirect_stdout(out):
        b.read([HWND]); quiet = out.getvalue(); b.asking, b.told = 4, clock.t; b.read([HWND])
    said = [json.loads(x) for x in out.getvalue().splitlines()]
    check("while it takes long, whoever asked hears that it goes on, and nobody hears it unasked", not quiet and 1 < len(said) < 15 and all(x == dict(n=4, busy=True) for x in said), said)
    p = subprocess.Popen([sys.executable, os.path.abspath(__file__), "serve", str(os.getpid())], stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8")
    guard = threading.Timer(20, p.kill); guard.start()

    def put(n, do, *a):
        p.stdin.write(json.dumps(dict(n=n, do=do, **{"with": a}), ensure_ascii=False) + "\n"); p.stdin.flush()

    def get():
        while "busy" in (x := json.loads(p.stdout.readline() or '{"n": 0, "why": "it ended"}')):
            pass
        return x
    put(1, "read", [HWND]); d = get(); rows = {r["label"]: r["element_token"] for r in d.get("back", {}).get("elements", [])}
    check("a question over the line gets its answer, in any alphabet", d["n"] == 1 and list(rows) == ["Größe 😀"], d)
    put(2, "set", rows.get("Größe 😀"), "ж😀"); put(3, "set", rows.get("Größe 😀"), "a\nb"); put(4, "nonsense"); put(5, "read", [HWND]); four = [get() for _ in range(4)]
    check("several at once: each gets its own, in their order", [x["n"] for x in four] == [2, 3, 4, 5], four)
    check("done, refused with words, and a fault that does not end it", "why" not in four[0] and "only one line" in four[1].get("why", "") and "Java's bridge failed" in four[2].get("why", "") and four[3].get("back", {}).get("elements", [{}])[0].get("value") == "ж😀", four)
    p.stdin.close(); check("it ends by itself when nobody can ask any more", p.wait() == 0); guard.cancel()


def main():
    jab.time = clock
    for part in (words, reading, long_ones, pressing, setting, writing, menus, finding, talking):
        try:
            part()
        except Exception as e:
            check(f"{part.__name__} came to its end", False, f"{type(e).__name__}: {e}, line {e.__traceback__.tb_next.tb_lineno if e.__traceback__.tb_next else 0}")
    print("all good" if not failed else f"{len(failed)} failed: {failed}")
    sys.exit(bool(failed))


if __name__ == "__main__":
    if sys.argv[1:2] == ["serve"]:
        world = Java(Node("frame", "Fenster", Node("text", "Größe 😀", states="enabled,showing,editable,single line")))
        ctypes.CDLL = lambda dll: world
        jab.main()
    main()
