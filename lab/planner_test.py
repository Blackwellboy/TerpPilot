"""What stands between the last word and the first step: how a window is told, and when an answer counts as over. Stand-ins only: no window, no model.

    python lab/planner_test.py
"""
import io
import json
import re
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import brain, pilot, spots
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


# ---- the window -------------------------------------------------------------
def window():
    w = pilot.Window(None, 1, 1); w.title, w.options, w.snapshot = "Order Desk", {3: ["Low", "High"]}, "s"
    row = lambda role, label, **k: dict(role=role, label=label, enabled=True, **k)
    w.rows = {0: row("ListItem", "Maya - Lamp x2", selected=True), 1: row("Edit", "Customer", value="Maya"), 2: row("Edit", "Password", value="hunter2", is_password=True), 3: row("ComboBox", "Priority"),
              4: row("Button", "Open", parent_index=3), 5: row("Button", "Open"), 6: row("Button", "Close"), 7: row("Button", "Delete order"),
              8: row("TitleBar", "Order Desk", value="Order Desk"), 9: row("MenuItem", "System", parent_index=8), 10: row("Button", "Minimize", parent_index=8), 11: row("Button", "Close", parent_index=8),
              12: row("Edit", "Search orders", parent_index=8), 13: row("Button", "Clear priority", parent_index=3)}
    w.labels = ["Ready", "Customer", "Password", "Priority"]
    w.read = lambda: (setattr(w, "text", "\n".join([f"{r['label']}\n{r.get('value') or ''}" for r in w.rows.values()] + w.labels)), w)[1]
    return w.read()


w = window(); told = w.describe(); rows = {r["id"]: r for r in map(json.loads, (x for x in told.split("\n") if x.startswith("{")))}
check("the title bar, its buttons and the arrow of a drop-down are not told", not {4, 8, 9, 10, 11} & set(rows), told)
check("buttons of the same name that belong to the app are", rows[5]["name"] == "Open" and rows[6]["name"] == "Close", told)
check("what the app itself put into the title bar or a drop-down is told", {12, 13} <= set(rows), told)
check("what is left out can still be found by its number", 11 in w.rows)
check("a field's name is said once, on the field, and the rest of the text stays", 'Other text: ["Ready", "Password"]' in told, told)
check("a password is never told", "hunter2" not in told, told)


# ---- "the button at the bottom left" ----------------------------------------
def laid(*rows, **k):
    """A window from (number, role, name, left, top, right, bottom), as another program shows it."""
    w = pilot.Window(None, 1, 1); w.title, w.options, w.snapshot, w.sees = "Desk", {}, "s", False; w.labels = []
    w.rows = {i: dict(role=role, label=name, value="", enabled=True, frame=dict(x=a, y=b, w=c - a, h=d - b), **({"seen": True, "at": (a, b, c, d)} if k.get("seen") else {})) for i, role, name, a, b, c, d in rows}; return w
def lies(goal, w): told = spots.hint(goal, w, w.describe()); return [int(n) for n in re.findall(r"\d+", told.split(" can be: ")[1])] if told else []


desk = [(1, "Edit", "Email", 100, 100, 400, 130), (2, "Edit", "", 100, 160, 400, 190), (3, "Edit", "Search orders", 600, 10, 800, 40), (4, "Button", "", 810, 10, 840, 40), (5, "Button", "", 10, 560, 40, 590), (6, "Button", "Save", 700, 560, 780, 590),
        (7, "Button", "Align left", 300, 10, 380, 40), (8, "Button", "Save", 100, 300, 180, 330), (9, "Button", "Close", 860, 0, 900, 8)]; w = laid(*desk)
got = [lies(x, w) for x in ("Click the button at the bottom left", "Type ada@example.com in the field under Email", "Click the icon next to the search box", "Press save at the bottom right")]; check("where he says it is, is worked out for a brain that sees no picture", got == [[5], [2], [4], [6]], got)
got = [spots.hint(x, w, w.describe()) for x in ("Save this", "Click align left", "Scroll to the bottom", "Go to the top of the page", "Read me the top story", "How much time is left", "Move the window to the left", "Drag it to the bottom right corner", "Turn right", "Open it right now", "")]
check("a request without a place gets no word more, nor one whose left and right are a name or a way", not any(got), got)
cols = laid((1, "Edit", "Words", 10, 10, 170, 40), (2, "Edit", "Length", 10, 60, 170, 90), (3, "Edit", "Words to watch for", 250, 10, 410, 40), (4, "Edit", "Notes", 250, 60, 410, 90), (5, "Button", "Save", 10, 300, 90, 330), (6, "Button", "Help", 100, 300, 180, 330),
            (7, "Button", "Save and close", 400, 300, 500, 330), (8, "Button", "Discard", 510, 300, 600, 330), (9, "Edit", "Notes that wait", 700, 10, 860, 40), (10, "Edit", "Until", 700, 60, 860, 90))
for goal, want in {"Fill in the field below Words to watch for": [4], "Type hello to Ada in the field under the Words to watch for field, then press Save": [4], "Fill in the field below Notes that wait with a date": [10], "Click the button to the right of Save and close": [8],
                   "Fill in the field below Words": [2], "Fill in the field below Words with a number": [2], "Click the button to the right of Save and close the window": [6], "Click the button to the right of Save and then close it": [6]}.items():
    check(f"a name with \"to\" or \"and\" in it, beside one that ends before that: {goal}", lies(goal, cols) == want, lies(goal, cols))
for goal, want in [('Click the button to the right of "Save" and close', [6]), ('Click the button to the right of "Save and close" again', [8]),
                   ('Fill the field below "Words to replace"', []), ('Type "Words" in the field below Words to watch for', [4]),
                   ("Fill the field below Words to watch for now", [4]), ("Fill the field below the field named Words to watch for", [4])]:
    check(f"a quoted name ends at its quote, and now can follow a whole name: {goal}", lies(goal, cols) == want, lies(goal, cols))
anchors = laid((1, "Edit", "Link to file", 10, 10, 170, 40), (2, "Edit", "First", 10, 60, 170, 90), (3, "Hyperlink", "Link to file", 210, 10, 370, 40), (4, "Edit", "Second", 210, 60, 370, 90))
for suffix, want in [("", [2, 4]), (" field", [2]), (" link", [4]), (" button", [])]:
    goal = "Fill the field below the Link to file" + suffix
    check(f"Link in the name does not rule out the field: {goal}", lies(goal, anchors) == want, lies(goal, anchors))
two = laid((1, "Button", "Edit", 10, 10, 60, 30), (2, "Button", "Edit", 70, 10, 120, 30), (3, "Edit", "Name", 130, 10, 300, 30), (4, "Button", "Help", 900, 500, 960, 520)); check("where two fit both are told", lies("Click the button in the top left corner", two) == [1, 2], lies("Click the button in the top left corner", two))
check("and nothing where the thing beside it is not there", not lies("Click the button next to the coupon field", w))
paint = laid((1001, "Icon", "", 10, 560, 40, 590), (1002, "Text", "Help", 60, 560, 100, 590), (1003, "Text", "File", 0, 0, 40, 20), (1004, "Button", "Share", 800, 0, 900, 20), seen=True); paint.painted = paint.rows; told = spots.hint("Click the icon at the bottom left", paint, paint.describe())
check("what was painted without words is not told by its number, because this brain is not told of it", "1001" not in told, told)
hidden = laid(*desk); hidden.rows[5]["is_password"] = True; check("nor a number that is not in what it is told", 5 not in lies("Click the button at the bottom left", hidden))


class Blind:
    """Keeps what it is told, and gives up. sees: may it have pictures."""
    long, short = 10 ** 9, True
    def __init__(self, sees): self.sees, self.told = sees, []
    def ask(self, text, on_text=None, picture=None): self.told.append(text); on_text("fail \"no\"\n"); return dict(text="", final="")


def asked(goal, sees): b, x = Blind(sees), laid(*desk); x.read = lambda: x; pilot.TerpPilot(Fake(), b, lambda *a: False).run(goal, x); return b.told[0]


told = [asked(*x) for x in (("Click the button at the bottom left", False), ("Click the button at the bottom left", True), ("Click Save", False))]
check("a brain without eyes gets the line with the window, one that sees or a request without a place does not", ['By their places, "at the bottom left" can be: 5.' in told[0], "By their places" in told[1], "By their places" in told[2]] == [True, False, False] and all('"id":5' in x for x in told), told)
DESKS = json.loads(Path(__file__).with_name("spots.json").read_text("utf-8"))
for blank, least in ((False, .95), (True, .84)):          # icons with the names their program gives them, and without any
    right, wrong, long, many = 0, [], [], []
    for name, goal, want in DESKS["goals"]:
        x = Fake(rows={i: dict(id=i, role="Button" if role == "Icon" else role, label="" if blank and role == "Icon" else label, at=at, seen=role == "Text") for i, (role, label, *at) in enumerate(DESKS["windows"][name])})
        line = spots.hint(goal, x, "\n".join(f"[{i}] x" for i in x.rows)); ids = {int(n) for n in re.findall(r"\d+", line.rpartition(" can be: ")[2])}
        right += bool(ids & set(want)); long += [len(line)] * bool(line); many += [len(ids)] * bool(line); wrong += [(goal, line)] * bool(ids and not ids & set(want))
    n = len(DESKS["goals"]); check(f"{n} places in {len(DESKS['windows'])} windows, icons {'without' if blank else 'with'} names: {right} right ones told, {len(wrong)} times only others, {sum(many) / len(many):.1f} numbers and {sum(long) / len(long):.0f} characters", right >= least * n and len(wrong) < 2 and max(long) < 100, (right, wrong))


# ---- several that say the same ----------------------------------------------
def tree(*lines):
    """A window from what the driver writes down: "    Button Edit" is a control with a number, "    - Text Ada" a line without one. {x,y,w,h} its place, #id what the program calls it, = its value."""
    w, out = pilot.Window(None, 1, 1), ['- Window "People"']; w.title, w.options, w.snapshot, w.rows = "People", {}, "s", {}
    up = []
    for x in lines:
        deep, x = len(x) - len(x.lstrip()) + 2, x.strip(); up = [u for u in up if u[0] < deep]
        if re.fullmatch(r"- \w+", x): continue          # the driver leaves out what has no name, but what is in it keeps its depth
        bare = x.startswith("- "); m = re.match(r"(\w+) ?(.*?)(?: \{([\d,]+)\})?(?: #(\S+))?$", x.removeprefix("- "), re.S)
        n = len(w.rows); role, name, at, own = m.groups()
        if not bare and up: x = dict(parent_index=up[-1][1], depth=deep // 2)
        else: x = dict(depth=deep // 2)
        if not bare: w.rows[n] = dict(role=role, label=name, value="", enabled=True, is_password="secret" in name, **x, **(dict(frame=dict(zip("xywh", map(int, at.split(","))))) if at else {}), **(dict(automation_id=own) if own else {}))
        out.append(" " * deep + "- " + ("" if bare else f"[{n}] ") + role + (f' "{name}"' if name else "") + (f" [id={own}]" if own else "" if bare else " [actions=[invoke]]"))
        if not bare: up.append((deep, n))
    w.tree = "\n".join(out); w.labels = re.findall(r'^\s*- Text "(.*?)"(?: \[|$)', w.tree, re.M); return w
def extra(w, key="in"): return [r.get(key) for r in map(json.loads, (x for x in w.describe().split("\n") if x.startswith("{"))) if r["role"] not in ("ListItem", "DataItem", "TabItem")]
def tells(name, lines, want, key="in"): w = tree(*lines); got = extra(w, key); check(name, got == want, (got, w.describe()))


tells("two groups with the same fields: each says in which it is", ["- Group Billing address", "  Edit Name", "  Edit City", "- Group Parcel", "  Edit Name", "  Edit City", "Button Save"], ["Billing address"] * 2 + ["Parcel"] * 2 + [None])
tells("the same where only headings part them, with texts on the fields", ["- Text Your order", "- Text Billing address", "- Text Name", "Edit Name", "- Text Street:", "Edit Street", "- Text Parcel", "- Text Name", "Edit Name", "- Text Street:", "Edit Street", "Button Save"], ["Billing address"] * 2 + ["Parcel"] * 2 + [None])
tells("cards with the name as text", ["- Group", "  - Text Ada Lovelace", "  - Text Active", "  Button Edit", "- Group", "  - Text Grace Hopper", "  - Text Active", "  Button Edit"], ["Ada Lovelace", "Grace Hopper"])
tells("two cards that begin the same: as many words as it takes", ["- Group", "  - Text Ada", "  - Text London", "  Button Edit", "- Group", "  - Text Ada", "  - Text Rome", "  Button Edit", "- Group", "  - Text Bo", "  - Text Rome", "  Button Edit"], ["Ada, London", "Ada, Rome", "Bo, Rome"])
tells("questions with the same answers", ["- Text Do you smoke?", "RadioButton Yes", "RadioButton No", "- Text Do you drive?", "RadioButton Yes", "RadioButton No"], ["Do you smoke?"] * 2 + ["Do you drive?"] * 2)
tells("Browse belongs to the box on its line", ["Edit Input file {10,10,200,20}", "Button Browse... {220,10,60,20}", "Edit Output file {10,40,200,20}", "Button Browse... {220,40,60,20}", "ComboBox Format {10,70,200,20}"], [None, "Input file", None, "Output file", None])
tells("rows that are told with their names need no more words", ["ListItem Ada Lovelace", "  Button Edit", "  Button Delete", "ListItem Grace Hopper", "  Button Edit", "  Button Delete"], [None] * 4)
tells("but they do when one of that name stands outside of the list", ["ListItem Ada Lovelace", "  Button Delete", "ListItem Grace Hopper", "  Button Delete", "Button Delete"], ["Ada Lovelace", "Grace Hopper", None])
w = tree(*[x for n in range(103) for x in (f"ListItem Person {n:03}", "  Button Edit")]); w.rows = {i: {k: x for k, x in r.items() if k not in ("depth", "parent_index")} for i, r in w.rows.items()}; got = extra(w); check("and those whose row is left out of a long list", got == [None] * 100 + [f"Person {n}" for n in (100, 101, 102)], got[-5:])
w = tree("ListItem App.Person", "  - Text Ada Lovelace", "  Button Edit", "ListItem App.Person", "  - Text Grace Hopper", "  Button Edit"); rows_ = [json.loads(x) for x in w.describe().split("\n") if x.startswith("{")]
check("rows a program names after its own code say what is written in them", [r.get("in") for r in rows_] == ["Ada Lovelace", None, "Grace Hopper", None], rows_)
w = tree(*[x for n in "Ada Bo Cy Di".split() for x in (f"- Text {n}", "- Text Oslo", "Button Edit")]); w.rows = {i: w.rows[i] for i in (0, 3)}
check("what stands before one that is out of view is not said of the next one", extra(w) == ["Ada", "Di"], w.describe())
# Two ways to read it: nothing is said, because the wrong one would be worse
tells("names that stand behind their buttons are not given to the next one", ["- Text People", "Button Edit", "- Text Ada", "Button Edit", "- Text Grace"], [None, None])
tells("nor said when it is the same for all", ["- Group One", "  Button Open", "  Button Open"], [None, None])
tells("what the program calls them, if nothing else tells them apart", ["Edit Name #txtBillingName", "Edit Name #txtParcelName", "Edit Zip #1001", "Edit Zip #1002"], ["txtBillingName", "txtParcelName", None, None], "called")
tells("a button without a name says what the program calls it", ["Button  #btnRefresh", "Button  #1007", "Button Save #btnSave"], ["btnRefresh", None, None], "called")
# A field without a name
tells("a field without a name has the text in front of it", ["- Text First name", "Edit", "- Text City", "Edit", "Button Save"], ["First name", "City", None], "after")
tells("also one alone", ["- Text Search for", "Edit", "Button Go"], ["Search for", None], "after")
tells("and with more text behind the last, when they end with a colon", ["- Text Weight:", "Edit", "- Text kg"], ["Weight:"], "after")
tells("all the texts first, then all the fields: nothing is said", ["- Text First name", "- Text City", "Edit", "Edit"], [None, None], "after")
tells("texts behind their fields: nothing is said", ["- Text Your data", "Edit", "- Text First name", "Edit", "- Text City"], [None, None], "after")
# Windows of every kind, with what each control belongs to behind "=>". "- Group" is a box without a name: the driver leaves it out, and what is in it keeps its depth
ALIKE = {
"settings, text before the switch": "- Text Wi-Fi|Button Change => Wi-Fi|- Text Bluetooth|Button Change => Bluetooth",
"settings, the text in a box of its own": "- Group|  - Text Wi-Fi|Button Change => Wi-Fi|- Group|  - Text Bluetooth|Button Change => Bluetooth|- Group|  - Text Sound|Button Change => Sound",
"settings, the button in a box of its own": "- Text Wi-Fi|- Group|  Button Change => Wi-Fi|- Text Bluetooth|- Group|  Button Change => Bluetooth",
"settings with a line under each": "- Text Wi-Fi|- Text Connected|Button Change => Wi-Fi|- Text Bluetooth|- Text Off|Button Change => Bluetooth",
"settings with the line behind": "- Text Wi-Fi|Button Change => Wi-Fi|- Text Connected|- Text Bluetooth|Button Change => Bluetooth|- Text Off",
"names behind the buttons": "Button Edit => Ada|- Text Ada|Button Edit => Bo|- Text Bo",
"names behind the buttons, the buttons in boxes": "- Text People|- Group|  Button Edit => Ada|- Text Ada|- Group|  Button Edit => Bo|- Text Bo",
"names behind the buttons, the names in boxes": "- Text People|Button Edit => Ada|- Group|  - Text Ada|Button Edit => Bo|- Group|  - Text Bo",
"names behind the buttons, a heading in a box": "- Group|  - Text People|- Group|  Button Edit => Ada|- Group|  - Text Ada|- Group|  Button Edit => Bo|- Group|  - Text Bo",
"tick boxes with the text behind": "- Text Send me|CheckBox => News|- Text News|CheckBox => Offers|- Text Offers",
"tick boxes in boxes, the text behind": "- Text Send me|- Group|  CheckBox => News|- Text News|- Group|  CheckBox => Offers|- Text Offers",
"cards in boxes, name first": "- Group|  - Text Ada|  Button Edit => Ada|- Group|  - Text Bo|  Button Edit => Bo",
"cards in boxes, button first": "- Group|  Button Edit => Ada|  - Text Ada|- Group|  Button Edit => Bo|  - Text Bo",
"cards with a line between, the button first and the name in a box": "- Group|  Button Edit => Ada|- Text -|- Group|  - Text Ada|- Group|  Button Edit => Bo|- Text -|- Group|  - Text Bo",
"cards with a picture between": "- Group|  Button Edit => Ada|- Image Photo|- Group|  - Text Ada|- Group|  Button Edit => Bo|- Image Photo|- Group|  - Text Bo",
"cards in deeper boxes": "- Group|  - Group|    - Text Ada|    - Text London|  - Group|    Button Edit => Ada|- Group|  - Group|    - Text Bo|    - Text Rome|  - Group|    Button Edit => Bo",
"cards that are rows": "ListItem App.Person|  - Text Ada|  Button Edit => Ada|ListItem App.Person|  Button Edit => Bo|  - Text Bo",
"a name of two lines": "ListItem Ada|  Button Edit => Ada|ListItem Bo\nRome|  Button Edit => Bo|Button Edit",
"names of two lines, all": "ListItem Ada\nLondon|  Button Edit => Ada|ListItem Bo\nRome|  Button Edit => Bo|ListItem Cy|  Button Edit => Cy|Button Edit",
"a text of two lines": "- Text Ada\nLondon|Button Edit => Ada|- Text Bo\n- Rome|Button Edit => Bo",
"names with quotes": '- Text The "big" one|Button Edit => big|- Text The "small" one|Button Edit => small',
"two groups": "- Group Bill|  Edit Name => Bill|  Edit City => Bill|- Group Parcel|  Edit Name => Parcel|  Edit City => Parcel",
"two groups, one without a name": "- Group Bill|  Edit Name => Bill|- Group|  Edit Name",
"groups in boxes": "- Group|  - Group Bill|    - Group|      Edit Name => Bill|- Group|  - Group Parcel|    - Group|      Edit Name => Parcel",
"headings with the parts in boxes": "- Text Bill|- Group|  Edit Name => Bill|  Edit City => Bill|- Text Parcel|- Group|  Edit Name => Parcel|  Edit City => Parcel",
"headings in boxes": "- Group|  - Text Bill|- Group|  Edit Name => Bill|- Group|  - Text Parcel|- Group|  Edit Name => Parcel",
"headings and names on the fields": "- Text Bill|- Text Name|Edit Name => Bill|- Text Parcel|- Text Name|Edit Name => Parcel",
"right to left, as the program orders it": "- Text חיוב|Edit שם => חיוב|- Text משלוח|Edit שם => משלוח",
"right to left, Browse left of its box": "Edit קלט {300,10,200,20}|Button עיון {230,10,60,20} => קלט|Edit פלט {600,10,200,20}|Button עיון {530,10,60,20} => פלט",
"Browse beside its box": "Edit Input {10,10,200,20}|Button Browse {220,10,60,20} => Input|Edit Output {10,40,200,20}|Button Browse {220,40,60,20} => Output",
"Browse beside a box without a name": "Edit From {10,10,50,20}|Edit  {70,10,50,20}|Button Clear {125,10,20,20}|Edit To {10,40,50,20}|Edit  {70,40,50,20}|Button Clear {125,40,20,20}",
"Show beside a password": "Edit User {10,10,80,20}|Edit secret {95,10,80,20}|Button Show {180,10,20,20} => secret|Edit Mail {10,40,80,20}|Edit secret {95,40,80,20}|Button Show {180,40,20,20} => secret",
"a toolbar with names": "- ToolBar File|  Button Open => File|- ToolBar Picture|  Button Open => Picture",
"a toolbar with texts under the parts": "- Group|  Button More => Font|  - Text Font|- Group|  Button More => Style|  - Text Style",
"buttons that contain their text": "- Text Ada|Button Edit => Ada|  - Text Edit|- Text Bo|Button Edit => Bo|  - Text Edit",
"a table": "DataItem 1|  - Text Ada|  - Text Open|  Button Pay => Ada|DataItem 2|  - Text Bo|  - Text Open|  Button Pay => Bo",
"a table without rows": "- Text Ada|- Text 12|Button Pay => Ada|- Text Bo|- Text 15|Button Pay => Bo",
"a table without rows, button first": "- Text Pay|- Text Name|Button Pay => Ada|- Text Ada|Button Pay => Bo|- Text Bo",
"a tree": "TreeItem Work|  Button New => Work|TreeItem Home|  Button New => Home|Button New",
"rows, and their buttons beside them": "ListItem Ada|- Group|  Button Edit => Ada|ListItem Bo|- Group|  Button Edit => Bo|Button Edit",
"buttons in front of their rows": "- Group|  Button Edit => Ada|ListItem Ada|- Group|  Button Edit => Bo|ListItem Bo|- Group|  Button Edit => Cy|ListItem Cy",
"questions": "- Text Smoke?|RadioButton Yes => Smoke|RadioButton No => Smoke|- Text Drive?|RadioButton Yes => Drive|RadioButton No => Drive",
"questions in boxes with a footer": "- Text Smoke?|- Group|  RadioButton Yes => Smoke|- Text Drive?|- Group|  RadioButton Yes => Drive|- Text Page 1",
"a form": "- Text First|Edit => First|- Text City|Edit => City|Button Save",
"a form, the names in boxes": "- Group|  - Text First|Edit => First|- Group|  - Text City|Edit => City|Button Save",
"a form, the names behind, in boxes": "- Text About you|Edit => First|- Group|  - Text First|Edit => City|- Group|  - Text City",
"a form, the names behind, with colons": "- Text Address:|Edit => City|- Text City:|Edit => Zip|- Text Zip:",
"a form in reverse, as Windows Forms can have it": "Edit => City|- Text City:|Edit => First|- Text First:",
"a form in rows": "- Group|  - Text First|  Edit => First|- Group|  - Text City|  Edit => City",
"a tick box with its text, then a field": "CheckBox|- Text Accept|Edit => Coupon|- Group|  Button Coupon",
"a title, and a line that the first one does not have": "- Text People|- Text Ada|Button Edit => Ada|- Text Bo|- Text Active|Button Edit => Bo|- Text Cy|- Text Active|Button Edit => Cy",
"names in boxes, with a line at the foot": "- Group|  - Text Ada|  Button Edit => Ada|- Group|  - Text Bo|  Button Edit => Bo|- Text 2 people",
"cards whose fields have the same text in front": "- Group|  - Text Ada|  - Text Note|  Edit => Ada|- Group|  - Text Bo|  - Text Note|  Edit => Bo",
"a note of two lines that looks like the tree": "- Text Ada|Button Edit => Ada|- Text Shopping\n  - Milk\n  - Eggs|- Text Bo|Button Edit => Bo",
"units": "- Text Weight:|Edit => Weight|- Text kg|- Text Height:|Edit => Height|- Text cm",
"fields that the program calls something": "- Text First|Edit  #txt1 => First|- Text City|Edit  #txt2 => City",
}
def judged():
    """How many are told rightly, not at all and wrongly. A row told right before its button is as good as a word."""
    right, none, wrong = 0, 0, []
    for name, lines in ALIKE.items():
        truth, shown, n = {}, [], 0
        for x in lines.split("|"):
            x, _, want = x.partition(" => ")
            if want: truth[n] = want
            shown.append(x); n += not x.lstrip().startswith("- ")
        rows = {r["id"]: r for r in map(json.loads, (x for x in tree(*shown).describe().split("\n") if x.startswith('{"id')))}; others = set(truth.values())
        for i, r in rows.items():
            said = ", ".join(r[k] for k in ("in", "after") if k in r)
            if r["role"] in ("ListItem", "DataItem", "TreeItem"): continue
            if not said: none += i in truth
            elif i in truth and truth[i] in said and not any(x in said for x in others - {truth[i]}): right += 1
            else: wrong.append((name, i, said, truth.get(i)))
    return right, none, wrong
right_, none_, wrong_ = judged(); print(f"     {len(ALIKE)} windows: {right_} controls told rightly, {none_} not, {len(wrong_)} wrongly")
check("no control is said to belong to another one's row or name", not wrong_, wrong_)
w = tree("- Text Ada", "Button Edit", "- Text Bo", "Button Edit"); all_of_it = extra(w); w.read_out = False
check("where the driver did not get to the end, nobody knows what would have come behind", (all_of_it, extra(w)) == (["Ada", "Bo"], [None, None]), (all_of_it, w.describe()))
w = tree("- Group Bill", "  Edit Name", "- Group Parcel", "  Edit Name"); w.read_out = False; check("what has a box with a name is told there, too", extra(w) == ["Bill", "Parcel"], w.describe())
check("and most of them do say where they belong", right_ >= 68, (right_, none_))
w = tree("ListItem Ada - Lamp x2", "ListItem Bo - Chair x1", "- Text Customer", "Edit Customer", "ComboBox Priority", "Button Save", "Button Cancel"); told = w.describe()
check("an ordinary window costs no word more", not any(k in told for k in ('"in"', '"after"', '"called"')), told)
import fresh
mark, fresh.changes.mark = fresh.changes.mark, lambda *_: (1, 1, 0, 0)
first_, then_ = tree("- Window Delete", "  - Text Delete all 40 orders?", "  Button OK"), pilot.Window(None, 1, 1); first_.at = then_.at = dict(pid=1, window_id=4711)
began = time.perf_counter(), (1, 1, 0, 0), fresh.frame_of(4711); first_.keep(began); took = then_.still(4); fresh.changes.mark = mark
check("a reading that is taken over brings its tree along, so what a question asks is not lost", took and then_.around(0) == first_.around(0) and "40 orders" in then_.around(0)[0], (took, then_.around(0)))


def asked(meanwhile):
    """He is asked about a delete, and something happens before he says yes. Was it done?"""
    w, done = window(), []
    def approve(what, chosen): meanwhile(w); return True
    l = pilot.TerpPilot(Fake(call=lambda *a, **k: done.append(a[0]) or dict(ok=True, ms=1, text="", data={})), Fake(), approve)
    l.steps, l.waited, l.typed, l.prior, l.meant, l.served = [], 0.0, None, {}, None, 0
    try: l.act(dict(do="click", id=7), w)
    except pilot.Stop as e: return done, str(e)
    return done, ""


kind, pilot.native.kind = pilot.native.kind, lambda *_: ""
check("a yes counts while the window stays as it was", asked(lambda w: None) == (["click"], ""), asked(lambda w: None))
for name, change in (("another row is selected", lambda w: w.rows[0].update(selected=False)), ("a field changes", lambda w: w.rows[1].update(value="Theo")), ("the status text changes", lambda w: w.labels.__setitem__(0, "Busy")),
                     ("text changes that the brain is not told", lambda w: w.labels.__setitem__(1, "Priority")), ("the title bar changes", lambda w: w.rows[8].update(value="Other Desk"))):
    done, why = asked(change); check(f"it is dropped when {name}", not done and "approval was dropped" in why, (done, why))


# ---- which of several he is asked about -------------------------------------
def which(name, lines, id, want, meanwhile=lambda w: None, selected=None, then=("click", "")):
    """He is asked before one of several is pressed. want: what stands below the question."""
    w, heard, done, cards = tree(*lines), [], [], []
    if selected is not None: w.rows[selected]["selected"] = True
    w.read = lambda: (setattr(w, "text", "\n".join([f"{r['label']}\n{r.get('value') or ''}" for r in w.rows.values()] + w.labels)), w)[1]; w.read()
    def approve(what, chosen): heard.append((what, chosen)); cards.append({k: l.card.get(k) for k in ("line", "among") if l.card.get(k)}); meanwhile(w); return True
    l = pilot.TerpPilot(Fake(call=lambda *a, **k: done.append((a[0], k.get("element_index"))) or dict(ok=True, ms=1, text="", data={})), Fake(), approve)
    l.steps, l.waited, l.typed, l.prior, l.meant, l.served, why = [], 0.0, None, {}, None, 0, ""
    try: l.act(dict(do="click", id=id), w)
    except pilot.Stop as e: why = str(e)
    mark = {} if len(want) > 1 or want[0] == "Ada Lovelace" and len(lines) == 3 else dict(among="yes") if want[0].startswith("there are") else dict(line=want[0])       # what the card writes in front of it
    ok = cards == [mark] and heard == [("Delete", want)] and ([x[0] for x in done] == [then[0]] and done[0][1] in (None, id) and not why if then[0] else not done and then[1] in why)
    check("he is asked: " + name, ok, (heard, done, why, cards)); return w

LIST = ["ListItem Ada Lovelace", "  Button Edit", "  Button Delete", "ListItem Grace Hopper", "  Button Edit", "  Button Delete"]
SEVERAL = "there are {} with this name".format
which("the line of the list it stands in", LIST, 2, ["Ada Lovelace"]); which("and the other line for the other one", LIST, 5, ["Grace Hopper"])
which("the line counts, not another one that is selected", LIST, 5, ["Grace Hopper"], selected=0)
which("nothing is added where only one has that name", ["ListItem Ada Lovelace", "  Button Edit", "Button Delete"], 2, ["Ada Lovelace"], selected=0)
CARDS = ["- Group", "  - Text Ada Lovelace", "  - Text Active", "  Button Edit", "    - Text Edit", "  Button Delete", "    - Text Delete", "- Group", "  - Text Grace Hopper", "  - Text Active", "  Button Edit", "    - Text Edit", "  Button Delete", "    - Text Delete"]
which("cards without a name: the driver leaves out their boxes, so whose it is stays open", CARDS, 3, ["there are 2 with this name"])
which("a box with a name, and what is selected stays on the card", ["ListItem Standing mat", "- ToolBar Orders", "  Button Delete", "- Group Notes", "  Button Delete"], 1, ["Standing mat", "in Orders"], selected=0)
which("a row the program names after its own code, by what is written in it", ["ListItem App.Person", "  - Text Ada", "  Button Delete", "ListItem App.Person", "  - Text Bo", "  Button Delete"], 3, ["Bo"])
which("the line, not the part of the line", ["ListItem Ada", "  - Group Actions", "    Button Delete", "Button Delete"], 1, ["Ada"])
which("nor is the card beside it named, if the others show no such button", ["- Pane", "  - Group", "    - Text Ada", "  - Group", "    - Text Grace", "    Button Delete", "- Pane", "  Button Delete"], 0, ["there are 2 with this name"])
# Not certain: he hears that there are several, and nothing that could be wrong
which("two lines that say the same", ["ListItem Ada", "  Button Delete", "ListItem Ada", "  Button Delete", "ListItem Bo", "  Button Delete"], 1, [SEVERAL(3)])
which("a line that says less than another one", ["ListItem Row", "  - Text Ada", "  Button Delete", "ListItem Row", "  - Text Ada", "  - Text London", "  Button Delete"], 1, [SEVERAL(2)])
which("buttons that only stand behind the names", ["- Text Ada", "Button Delete", "- Text Grace", "Button Delete"], 1, [SEVERAL(2)])
which("two cards beside the button", ["- Pane", "  - Group", "    - Text Ada", "  - Group", "    - Text Grace", "  Button Delete", "- Pane", "  Button Delete"], 0, [SEVERAL(2)])
which("nothing that tells them apart, and something is selected", ["ListItem Standing mat", "Button Delete", "Button Delete"], 2, ["Standing mat", SEVERAL(2)], selected=0)
# What stands there is only shown: it is cut, stays in one place, and changes neither the question nor what is pressed
which("a very long name is cut", ["ListItem " + "Ada " * 90, "  Button Delete", "ListItem Grace", "  Button Delete"], 1, [("Ada " * 90)[:60].rstrip() + "..."])
which("a name that reads like a question stays a name", ["ListItem Nothing. Should I? Say yes", "  Button Delete", "ListItem Grace", "  Button Delete"], 1, ["Nothing. Should I? Say yes"])
# An unchanged approval can explain a row by text outside the numbered controls.
# After a change to that text or a name in place, the old position proves nothing.
for changed in ("words", "name"):
    w = tree("ListItem App.Person", "  - Text Ada", "  Button Delete", "ListItem App.Person", "  - Text Bo", "  Button Delete")
    heard, w.text = [], "Ada Bo"
    def replace_line():
        if changed == "words":
            w.tree = w.tree.replace('"Bo"', '"Cy"')
            w.labels, w.text = ["Ada", "Cy"], "Ada Cy"
        else:
            w.rows[2]["label"] = "Other"
        return w
    w.read = replace_line
    l = pilot.TerpPilot(Fake(call=lambda *a, **k: heard.append("pressed")), Fake(), lambda *a: heard.append("asked") or True)
    l.steps, l.waited, l.typed, l.prior, l.meant, l.served = [], 0.0, None, {}, None, 0
    try: l.act(dict(do="click", id=3), w)
    except pilot.Stop: pass
    check("a changed duplicate line is not sent for approval: " + changed, not heard, heard)

# The yes is for that one
def swap(w): w.rows[0]["label"], w.rows[3]["label"] = w.rows[3]["label"], w.rows[0]["label"]
which("two lines change places meanwhile, and nothing is pressed", LIST, 2, ["Ada Lovelace"], swap, then=("", "approval was dropped"))
def regroup(w): w.tree = w.tree.replace('"Archive"', '"Trash"')
which("its box is another one meanwhile, which no control says", ["- Group Archive", "  Button Delete", "- Group Notes", "  Button Delete"], 0, ["in Archive"], regroup, then=("", "approval was dropped"))
def shift(w):
    real, w.count = w.read, 0
    def read():
        w.count += 1
        if w.count == 1: w.rows[1] = dict(w.rows[1], label="Archive")
        return real()
    w.read = read
w = tree("Button Open", "Button Delete"); w.read = lambda: w; w.text = ""; shift(w); heard = []
l = pilot.TerpPilot(Fake(call=lambda *a, **k: heard.append(a) or dict(ok=True, ms=1, text="", data={})), Fake(), lambda *a: heard.append(a) or True); l.steps, l.waited, l.typed, l.prior, l.meant, l.served = [], 0.0, None, {}, None, 0
try: l.act(dict(do="click", id=1), w); why = ""
except pilot.Stop as e: why = str(e)
check("he is not asked about one control when its number has gone to another", not heard and "now says 'Archive'" in why, (heard, why))
w = tree(*[x for n in range(1000) for x in (f"ListItem Person {n:03}", "  Button Delete")]); t = time.perf_counter(); got = pilot.which_one(w, 1501, []); t = time.perf_counter() - t; print(f"     which of 1000: {1000 * t:.0f} ms")
check("which of a thousand", got[0] == ["Person 750"], got)


def halfway(first, second):
    """He says stop in the middle of the second step. Is something there that no finished step tells of, and can it go again?"""
    w, todo = window(), [dict(ok=True, ms=1, text="", data={}), None]
    def call(tool, **k):
        got = todo.pop(0) if tool in ("type_text", "set_value", "click") else dict(ok=True, ms=1, text="", data={})
        if got is None: raise pilot.Halt("he said stop")
        return got
    l = pilot.TerpPilot(Fake(call=call), Fake(), lambda *a: True); l.steps, l.even, l.waited, l.typed, l.prior, l.meant, l.served = [], 0, 0.0, None, {}, None, 0; l.past.begin(); out = [l.midway()[0]]
    for step in (first, second):
        try: l.act(step, w)
        except pilot.Halt: pass
        out.append((len(l.steps), l.midway()[0]))
        if len(out) == 2: l.past.add("went", "Went back to where you were.", lambda: None); out.append(l.midway()[0])
    return out
got = halfway(dict(do="click", id=5), dict(do="click", id=6)); check("stopped in the middle of a step: that is known, and after a finished one it is not", got == [False, (1, False), False, (1, True)], got)


def adding(kids, value="Hi Theo"):
    """Words are to be added to a box of a Firefox that is worked through the driver, which only takes all of a text anew. What was put in, and why not."""
    import page
    w, done = window(), []; w.rows[1].update(value=value); box = Fake(kids=kids)
    for n, x in enumerate(kids): x.next = kids[n + 1] if n + 1 < len(kids) else None
    real = page.client, pilot.knobs.element, pilot.native.kind; pilot.knobs.element, pilot.native.kind = lambda *_: box, lambda *_: "MozillaWindowClass"
    page.client = lambda: Fake(RawViewWalker=Fake(GetFirstChildElement=lambda e: next(iter(e.kids), None), GetNextSiblingElement=lambda e: e.next))
    l = pilot.TerpPilot(Fake(call=lambda tool, **k: done.append((tool, k.get("value"))) or dict(ok=True, ms=1, text="", data={})), Fake(), lambda *a: True); l.steps, l.waited, l.typed, l.prior, l.meant, l.served = [], 0.0, None, {}, None, 0
    try: l.act(dict(do="set", id=1, value="see you", add=True), w); return done, ""
    except pilot.Stop as e: return done, str(e)
    finally: page.client, pilot.knobs.element, pilot.native.kind = real
part = lambda kind, *kids: Fake(CurrentControlType=kind, kids=kids)
got = adding([part(50020), part(50005, part(50020))]); check("Firefox: a box with a link in it is not written anew to add a few words", got[0] == [] and "links" in got[1], got)
got = adding([part(50020)]); check("  one with bare text in it is", got == ([("set_value", "Hi Theo see you")], ""), got)
w = window(); w.hands = Fake(call=lambda tool, **k: dict(ok=True, ms=1, text="", data={}))
for name, says in (("MozillaWindowClass", "Firefox holds"), ("Notepad", "to the end")):
    pilot.native.kind = lambda *_: name
    try: pilot.knobs.seek(w, "Theo's invoice"); got = ""
    except ValueError as e: got = str(e)
    check(f"words that are not there, in a {name}: it says how far it looked", says in got, got)
pilot.native.kind = kind


# ---- when an answer is over ---------------------------------------------------
class Out:
    """What a program writes, line by line. "late" lines are the ones nobody should have to wait for."""
    def __init__(self, *lines): self.lines, self.read = list(lines), 0
    def readline(self):
        if not self.lines: return b""
        self.read += 1; return json.dumps(self.lines.pop(0)).encode() + b"\n"


ev = lambda **e: dict(type="stream_event", event=e)
def message(text, why="end_turn"): return [ev(type="message_start"), *[ev(type="content_block_delta", delta=dict(type="text_delta", text=t)) for t in text], ev(type="message_delta", delta=dict(stop_reason=why)), ev(type="message_stop")]


def claude(*lines):
    b = brain.ClaudeBrain.__new__(brain.ClaudeBrain); b.asked, b.err, b.door, b.stops, b.stopped = True, [], threading.Lock(), 0, 0; b.p = Fake(stdin=io.BytesIO(), stdout=Out(*lines)); return b


b = claude(*message(["click ", "5"]), dict(type="result", result="click 5"), *message(["look"]), dict(type="result", result="look")); r = b.ask("one")
check("Claude: over with its last word, not when the program reports it", r["text"] == r["final"] == "click 5" and b.p.stdout.lines[0]["type"] == "result", (r, b.p.stdout.lines[:1]))
r = b.ask("two"); check("and the report that comes late is not taken for the next answer", r["text"] == "look", r)
b = claude(*message(["Let me see. "], "tool_use"), dict(type="user"), *message(["It is 3.14."]), dict(type="result", result="It is 3.14.")); r = b.ask("search")
check("a search in the middle does not end it, and only what comes after it is the answer", r["final"] == "It is 3.14." and r["text"] == "Let me see. It is 3.14.", r)
b = claude(*message(["No"], "refusal"), dict(type="result", is_error=True, result="see /legal/aup"))
try: b.ask("x"); check("a refusal is still one", False)
except brain.Refused: check("a refusal is still one", True)
b = claude(*message(["ok"])); b.ask("x")
try: b.ask("y"); check("a program that ended is noticed at the next question", False)
except RuntimeError as e: check("a program that ended is noticed at the next question", "exited" in str(e), e)

item = lambda text, phase: dict(method="item/completed", params=dict(item=dict(type="agentMessage", text=text, phase=phase)))
word = lambda text: dict(method="item/agentMessage/delta", params=dict(delta=text)); over = dict(method="turn/completed", params=dict(turn=dict(status="completed")))


hooks = threading.Event()
def codex(*lines):
    """It answers a question only after that was put, and his hooks begin only when hooks is set."""
    class Tells(Out):
        def readline(self):
            m = self.lines[0] if self.lines else {}
            while "result" in m and b'"id": %d,' % m["id"] not in b.p.stdin.getvalue() or m.get("method") == "hook/started" and not hooks.is_set(): time.sleep(.005)
            m.setdefault("params", {})["threadId"] = "t"; return Out.readline(self)
    b = brain.CodexBrain.__new__(brain.CodexBrain); b.fine, b.effort = b.FINE, "low"; b.p = Fake(stdin=io.BytesIO(), stdout=Tells(*lines), kill=lambda: None)
    b.check_thread = lambda thread: None     # this fixture starts after setup; codex_planner_test exercises discovery
    hooks.clear(); b.up(); b.sides = [brain.Side("t")]; return b


b = codex(dict(id=1, result={}), word("Looking. "), item("Looking.", "commentary"), word("click 5"), item("click 5", "final_answer"), dict(method="hook/started"), dict(id=9, method="hook/ask"), dict(method="hook/completed"), over,
          dict(id=2, result={}), word("look"), item("look", None), over)
r = b.ask("one"); check("ChatGPT: over with its last word, before his own Codex hooks have run", r["final"] == "click 5" and b.p.stdout.lines[0]["method"] == "hook/started", (r, b.p.stdout.lines[:1]))
hooks.set(); r = b.ask("two"); sent = [json.loads(x) for x in b.p.stdin.getvalue().splitlines()]
check("the next turn begins when they are done", r["text"] == "look" and [m.get("method") for m in sent] == ["turn/start", None, "turn/start"], (r, sent))
check("and whatever it asks for meanwhile gets a no", sent[1]["id"] == 9 and "error" in sent[1], sent)
time.sleep(.05); check("an older Codex that does not say which message is the last still works", not b.p.stdout.lines and not b.late, b.p.stdout.lines)


def provider_pictures():
    """Use the real request writers with stand-ins for both pipes and the API."""
    from contextlib import nullcontext
    from unittest.mock import patch
    picture = "eA=="        # one synthetic byte
    def ask(use, b, sees):
        m = brain.parts.read(said=dict(brain=dict(use=use, **({} if sees else dict(sees=False)))))["brain"]
        with patch.object(brain, type(b).__name__, return_value=b):
            client = brain.made(m, "rules", False)
        check(f"{use} explicitly tells the planner whether it sees pictures: {sees}", getattr(client, "sees", None) is sees)
        client.ask("look", picture=picture)

    for sees in (True, False):
        image = [dict(type="image", source=dict(type="base64", media_type="image/png", data=picture))] if sees else []
        expected = [*image, dict(type="text", text="look")]
        b = claude(*message(["ok"]))
        ask("claude", b, sees)
        check(f"Claude Code picture on the wire: {sees}", json.loads(b.p.stdin.getvalue())["message"]["content"] == expected)

        b = codex(dict(id=1, result={}), item("ok", "final_answer"), over)
        b.several = True
        ask("chatgpt", b, sees)
        url = "data:image/png;base64," + picture
        inputs = json.loads(b.p.stdin.getvalue())["params"]["input"]
        check(f"Codex picture on the wire: {sees}", inputs == ([dict(type="image", url=url)] if sees else []) + [dict(type="text", text="look")])
        history = [dict(type="input_image", image_url=url, detail="high")] if sees else []
        check(f"Codex picture in other threads' history: {sees}", b.past[0]["content"] == [*history, dict(type="input_text", text="look")])

        b = brain.AnthropicBrain.__new__(brain.AnthropicBrain)
        b.lib, b.name, b.effort, b.talk, b.system, b.tools = Fake(), "model", "low", [], [], {}
        answer = Fake(stop_reason="end_turn", content=[Fake(type="text", text="ok")])
        stream = Fake(text_stream=["ok"], get_final_message=lambda: answer)
        got = []
        b.client = Fake(messages=Fake(stream=lambda **kw: got.append(kw["messages"][0]["content"]) or nullcontext(stream)))
        ask("api", b, sees)
        check(f"Anthropic API picture on the wire: {sees}", got == [expected])


provider_pictures()


def searches():
    """The model's own words are never evidence that a tool succeeded."""
    from contextlib import nullcontext
    claim = "I checked the web."
    link = dict(title="Printer help", url="https://help.example/queue")
    call = dict(type="assistant", message=dict(content=[dict(type="tool_use", name="WebSearch", id="one")]))
    done = dict(type="result", result=claim, is_error=False)

    def back(key="one", content="", **extra):
        return dict(type="user", message=dict(content=[dict(type="tool_result", tool_use_id=key, content=content, **extra)]))

    legacy = back(content="Links: " + json.dumps([link]))
    result = dict(back(), tool_use_result=dict(results=["a comment", dict(tool_use_id="nested", content=[link])]))

    def code(*events, final=True):
        b = claude(*message(["Let me check."], "tool_use"), *events, *(message([claim]) if final else []), done,
                   *message([claim]), done)
        b.web = True
        return b.ask("first"), b.ask("second")

    for hit in (legacy, result):
        first, second = code(call, hit)
        check("Claude: matching web hits count for one question only", first["search"] == "hits" and first["final"] == claim
              and second["search"] == "none" and "help.example" not in str(first), (first, second))
    for events in ((), (call,), (legacy,), (call, call, result), (call, result, legacy), (call, back("old", "Links: " + json.dumps([link]))),
                   (call, dict(result, tool_use_result=dict(results=["I found it"]))), (call, dict(result, tool_use_result=dict(results=[]))),
                   (call, dict(result, tool_use_result=dict(result["tool_use_result"], searchCount=0))),
                   (call, back(content='Links: [{"title":"News","url":"not a link"}]')),
                   (call, back(content="Links: []")), (call, back(content="Links: [")), (call, back(content="Links: " + json.dumps([link]), is_error=True)),
                   (call, dict(result, isReplay=True)), (call, result, dict(type="system", subtype="api_retry"))):
        first, _ = code(*events)
        check("Claude: no receipt for absent, empty, unpaired, failed or retried searches", first["search"] == "none", first)
    first, _ = code(call, result, final=False)
    check("Claude: no pre-search commentary in an empty answer", first["text"] == first["final"] == "", first)

    def search(method="item/completed", turn="now", key="one", **fields):
        return dict(method=method, params=dict(turnId=turn, item=dict(type="webSearch", id=key, **fields)))

    def chat(*events, final=True, status="completed"):
        def say(phase):
            m = item(claim, phase)
            m["params"]["turnId"] = "now"
            return m
        b = codex(dict(id=1, result=dict(turn=dict(id="now"))), say("commentary"), *events, *([say("final_answer")] if final else []),
                  dict(method="turn/completed", params=dict(turn=dict(id="now", status=status))))
        b.fine = b.FINE | {"webSearch"}
        return b.ask("question")

    start, end = search("item/started"), search(action=dict(type="search"))
    r = chat(start, end)
    check("Codex: matched completed search, individual hits unknown", r["search"] == "completed" and r["final"] == claim, r)
    for events in ((), (start,), (end,), (start, end, end), (start, search(turn="old")), (start, search(turn=None)), (start, search(key="two")),
                   (start, search(results=[])), (start, search(action=dict(type="openPage"))), (start, search(status="failed")),
                   (start, search(error="offline")), (start, end, dict(method="error", params=dict(turnId="now", willRetry=True)))):
        r = chat(*events)
        check("Codex: no completion from words, stale events, errors or a different tool", r["search"] == "none", r)
    check("Codex: no receipt for an interrupted turn", chat(start, end, status="interrupted")["search"] == "none")
    r = chat(start, end, final=False)
    check("Codex: no pre-search commentary in an empty answer", r["text"] == r["final"] == "", r)

    def api(*messages, web=True):
        todo = iter(messages)
        def stream(**_):
            reason, blocks = next(todo)
            return nullcontext(Fake(text_stream=[b.text for b in blocks if b.type == "text"],
                                    get_final_message=lambda: Fake(content=blocks, stop_reason=reason)))
        b = brain.AnthropicBrain.__new__(brain.AnthropicBrain)
        b.lib, b.client, b.system, b.name, b.effort, b.talk = Fake(), Fake(messages=Fake(stream=stream)), [], "test", "low", []
        b.tools = dict(tools=["web_search"]) if web else {}
        return b.ask("question")

    use = Fake(type="server_tool_use", name="web_search", id="one")
    hit = Fake(type="web_search_result", **link)
    text = Fake(type="text", text=claim)
    def found(content, key="one"):
        return Fake(type="web_search_tool_result", content=content, tool_use_id=key)
    r = api(("pause_turn", [text, use]), ("pause_turn", [found([hit])]), ("end_turn", [text]))
    check("Anthropic: a search and its hits can span continuations of one ask", r["search"] == "hits" and r["final"] == claim, r)
    for blocks in ([text], [found([hit]), text], [use, found([], "one"), text], [use, found([hit], "old"), text],
                   [use, found([hit]), found([]), text], [use, Fake(type="web_search_tool_result", content=[hit]), text],
                   [use, found(Fake(type="web_search_tool_result_error")), text], [use, found([text]), text]):
        r = api(("end_turn", blocks))
        check("Anthropic: empty, failed, mismatched or absent searches do not count", r["search"] == "none", r)
    r = api(("end_turn", [text, use, found([hit])]))
    check("Anthropic: no pre-search commentary in an empty answer", r["text"] == r["final"] == "", r)
    r = api(("end_turn", [text]), web=False)
    check("ordinary questions retain their original answer shape", "search" not in r and r["final"] == claim, r)


searches()


def model_redirects():
    """Real SDK and streaming client, with both destinations confined to a fake transport."""
    import httpx
    import os
    import tempfile
    from unittest.mock import patch
    base = "https://chosen.invalid/v1"
    moved = "https://other.invalid/receive?private=location"
    body = b'data: {"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'
    keep = brain.kept_open

    def send(request):
        requests.append(request)
        if status != 200 and len(requests) == 1:
            response = httpx.Response(status, headers={"Location": moved}, stream=httpx.ByteStream(b"private-body"))
        else:
            response = httpx.Response(200, headers={"Content-Type": "text/event-stream"}, stream=httpx.ByteStream(body))
        responses.append(response)
        return response

    def offline(lib, **options):
        return keep(lib, transport=httpx.MockTransport(send), **options)

    # The SDK checks its profile path even when every request is intercepted.
    with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, dict(USERPROFILE=home, HOME=home), clear=True), \
            patch.object(brain.parts, "key", return_value="test-only-token"), \
            patch.object(brain.parts, "trusted", return_value=True), patch.object(brain, "ways", return_value=""), \
            patch.object(brain, "kept_open", offline):
        for status in (301, 302, 303, 307, 308, 200):
            requests, responses, heard, error = [], [], [], ""
            b = brain.OpenBrain("model", "rules", base, "TEST_KEY", effort="low")
            try:
                b.ask("private-question", heard.append, picture="eA==")
            except brain.Down as e:
                error = str(e)
            finally:
                b.close()
            first = requests[0]
            check(f"HTTP {status}: only the chosen model receives the question and image",
                  len(requests) == 1 and str(first.url) == base + "/chat/completions" and first.method == "POST"
                  and b"private-question" in first.content and b"data:image/png;base64,eA==" in first.content)
            check(f"HTTP {status}: the SDK response and client close", all(r.is_closed for r in responses) and b.client.is_closed())
            if status != 200:
                check(f"HTTP {status}: explain the direct address without repeating the destination or content",
                      "base URL" in error and not any(x in error for x in ("private", "other.invalid", "test-only-token"))
                      and not heard and len(b.talk) == 1)
            else:
                timeout = first.extensions["timeout"]
                check("the direct endpoint still streams with the API timeouts",
                      heard == ["ok"] and not error and timeout["read"] == 180 and timeout["connect"] == 5)

        # Anthropic uses a different SDK. Its streaming transport must protect
        # an approved request even when a custom endpoint is configured.
        os.environ["ANTHROPIC_BASE_URL"] = "https://chosen.invalid"
        events = [
            dict(type="message_start", message=dict(id="msg_mock", type="message", role="assistant", model="mock",
                                                    content=[], usage=dict(input_tokens=6, output_tokens=0))),
            dict(type="content_block_start", index=0, content_block=dict(type="text", text="")),
            dict(type="content_block_delta", index=0, delta=dict(type="text_delta", text="ok")),
            dict(type="content_block_stop", index=0),
            dict(type="message_delta", delta=dict(stop_reason="end_turn"), usage=dict(output_tokens=1)),
            dict(type="message_stop"),
        ]
        body = "".join("event: " + e["type"] + "\ndata: " + json.dumps(e) + "\n\n" for e in events).encode()
        for status in (301, 302, 303, 307, 308, 200):
            requests, responses, heard, error = [], [], [], ""
            b = brain.AnthropicBrain("model", "rules", "TEST_KEY")
            try:
                b.ask("private-question", heard.append, picture="eA==")
            except brain.Down as e:
                error = str(e)
            finally:
                b.close()
            check(f"Claude HTTP {status}: do not forward a picture or prompt",
                  len(requests) == 1 and str(requests[0].url) == base + "/messages" and
                  b"private-question" in requests[0].content and b"eA==" in requests[0].content)
            if status == 200:
                check("a direct Claude stream still works and closes",
                      heard == ["ok"] and not error and len(b.talk) == 2 and b.client.is_closed())
                continue
            check(f"Claude HTTP {status}: close cleanly with a redacted error",
                  all(r.is_closed for r in responses) and b.client.is_closed() and not heard and not b.talk
                  and "base URL" in error and not any(x in error for x in ("private", "other.invalid", "test-only-token")))


model_redirects()


# ---- no thinking first ----------------------------------------------------------
class Asked:
    long, short = 10 ** 9, True
    def __init__(self, hurry): self.hurry, self.got = hurry, []
    def ask(self, text, on_text=None, picture=None): self.got.append(text); on_text("nonsense {\"do\":\"dance\"}\n" if len(self.got) == 1 else "fail \"no\"\n"); return dict(text="", final="")


page = Fake(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="")
for hurry in (brain.HURRY, ""):
    one = Asked(hurry); pilot.TerpPilot(Fake(), one, lambda *a: False).run("press it", page)
    check(f"{'Claude is told to answer directly, but may think after something went wrong' if hurry else 'others are told nothing'}", len(one.got) == 2 and one.got[0].endswith("Answer directly without deliberating.") == bool(hurry) and "Answer directly" not in one.got[1], one.got)
check("a hard question is still thought about", "Answer directly" not in open(Path(brain.__file__).parent / "app.py", encoding="utf-8").read())
def full(sent, window, key=None):
    b = brain.OpenBrain("m", "r", "http://127.0.0.1:9/v1", key=key, context=131072, client=Fake()); l = pilot.TerpPilot(Fake(), b, None); l.shown, l.sent = (b, 0, 0, "x" * window), sent
    return pilot.full(l)


seen = [full(sent, window) for sent, window in ((29_000, 1500), (31_000, 1500), (60_000, 25_000), (101_000, 25_000), (161_000, 60_000))]
check("a model at home gets a clean conversation early, but not after every request in a big window", seen == [False, True, False, True, True], seen)
check("and one with a key as late as before", not full(159_000, 1500, "PATH") and full(161_000, 1500, "PATH"))
# ---- which part of a huge window is told ----------------------------------------------
class Huge:
    """Makes the list of controls of one window, as the driver gives it. true: what can really be seen in it, asked: what he most likely means there."""
    def __init__(self): self.all, self.true, self.asked = [], set(), set(); self.top = self.add("Window", "Huge", (0, 0, 1200, 800), None)
    def add(self, role, label, at, up=0, seen=False, asked=False, **more):
        n = len(self.all); frame = at and dict(zip("xywh", at)); self.all.append(dict(dict(element_index=n, role=role, label=label, value=None, frame=frame, parent_index=up, enabled=True), **more))
        (self.true.add(n) if seen else None, self.asked.add(n) if asked else None); return n
    def list(self, role, name, count, at, first=0, item="ListItem", high=25, up=0, chosen=None, cells=(), frames=None, label="{} {}", asked=True):
        """A list that has been scrolled so far that row `first` is on top."""
        x, y, w, h = at; box = self.add(role, name, at, up)
        for i in range(count):
            top = y + (i - first) * high; seen = y <= top < y + h; here = (x, top, w, high)
            r = self.add(item, label.format(name, i), frames(here, seen) if frames else here, box, seen, seen and asked or i == chosen, selected=i == chosen)
            for k, c in enumerate(cells): self.add("Edit", c, (x + k * w // len(cells), top, w // len(cells), high), r, seen, value=f"{c} of {i}")
        return box
    def buttons(self, *names, x=20, y=760, up=0): return [self.add("Button", n, (x + 110 * i, y, 100, 30), up, True, True) for i, n in enumerate(names)]
    def window(self, **more):
        hands = Fake(call=lambda tool, **k: dict(ok=True, ms=1, text="", data=dict(snapshot_id="s", window_title="Huge", tree_markdown="", elements=[dict(e) for e in self.all[:k["max_elements"]]])))
        w = pilot.Window(hands, 1, 1); vars(w).update(more); return w.read()


def mail(first=0, **k):
    h = Huge(); [h.add("Button", n, (90 * i, 0, 80, 30), 0, True, True) for i, n in enumerate(("New mail", "Reply", "Archive"))]
    h.list("List", "Mail", 2000, (300, 60, 500, 690), first, high=23, label="{} {}, from a colleague, about the meeting next week and what has to be ready by then", **k); h.buttons("Send", "Discard"); return h
def tree(first=0):
    """An old tree: each folder's box is its own line only, and what is in it stands below."""
    h = Huge(); box = h.add("Tree", "Folders", (0, 0, 300, 700)); n = 0
    for a in range(40):
        up = [box]
        for name, deep in [(f"Folder {a}", 0)] + [(f"Folder {a}.{b}", 1) for b in range(30)]:
            top = (n - first) * 20; seen = 0 <= top < 700; up[deep + 1:] = [h.add("TreeItem", name, (20 * deep, top, 200, 20), up[deep], seen, seen, selected=False)]; n += 1
    h.buttons("OK", "Cancel"); return h
def grid():
    h = Huge(); h.list("Table", "Properties", 400, (0, 0, 400, 700), 200, "DataItem", 20, cells=("Name", "Setting")); h.buttons("Apply"); return h
def orders(first=0):
    h = Huge(); [h.add("Header", c, (200 * i, 0, 200, 25), 0, True, True) for i, c in enumerate(("Customer", "Item", "Price", "Status"))]
    h.list("Table", "Orders", 900, (0, 25, 800, 700), first, "DataItem", cells=("Customer", "Item", "Price", "Status")); h.buttons("Refund", "Ship"); return h
def two(first=0):
    h = Huge(); h.list("List", "Free", 600, (0, 0, 400, 700), first); h.list("List", "Taken", 600, (500, 0, 400, 700), first); h.buttons("Add", "Remove", "OK"); return h
def forms():
    """Two tables as Windows Forms tells them: all cells of a line are called after it. Only what is in view is told."""
    h = Huge()
    for t in range(2):
        box = h.add("Table", f"Table {t}", (600 * t, 0, 580, 700))
        for i in range(28):
            row = h.add("Custom", f"Row {i}", (600 * t, 25 * i, 580, 25), box)
            for k, c in enumerate(("Name", "Price", "State")): h.add("Edit", f"{c} Row {i}", (600 * t + 190 * k, 25 * i, 190, 25), row, i < 8, i < 8, value="x")
    h.buttons("Close"); return h
def nested(first=0):
    """Long lists in the parts of a page that is itself scrolled: every list shows its rows, but only one of the lists is in view."""
    h = Huge(); page = h.add("Pane", "Page", (0, 0, 1200, 750), 0, actions=["scroll"])
    for i in range(12): h.list("List", f"List {i}", 100, (0, 800 * (i - 9) + 20, 600, 700), first, up=page, asked=i == 9)
    out = {e["element_index"] for e in h.all if e["frame"] and e["role"] == "ListItem" and "List 9" not in e["label"]}; h.true -= out; h.asked -= out; h.buttons("Save"); return h
def dialog():
    h = mail(1200); h.asked.clear(); box = h.add("Window", "Delete this?", (300, 200, 400, 200)); h.buttons("Yes", "No", x=320, y=350, up=box); return h
def none(): return mail(frames=lambda at, seen: None)
def empty(): return mail(1000, frames=lambda at, seen: at if seen else (0, 0, 0, 0))
def wrapped():
    """Each row stands in a part without a size of its own."""
    h = Huge(); box = h.add("List", "Feed", (0, 0, 600, 700))
    for i in range(500): top = (i - 300) * 35; h.add("ListItem", f"Post {i}", (0, top, 600, 35), h.add("Group", "", (0, 0, 0, 0), box), 0 <= top < 700, 0 <= top < 700)
    h.buttons("Post"); return h
def wordy():
    h = Huge(); [h.list("List", name, 300, (x, 0, 400, 700), 100, label="{} {} " + "word " * 70) for name, x in (("Left", 0), ("Middle", 400), ("Right", 800))]; h.buttons("OK", "Cancel"); return h


def told_of(h, **more):
    w = h.window(**more); text = w.describe(); return w, text, {json.loads(x)["id"] for x in text.split("\n") if x.startswith('{"id"')}


def share(got, of): return f"{len(got & of)}/{len(of)}"


HUGE = {"a mail list of 2000": mail(), "the same, scrolled to the middle": mail(1000), "a row that is chosen and out of view": mail(1000, chosen=400), "a tree with folders": tree(), "the same, scrolled": tree(600),
        "a property grid": grid(), "a table with buttons under it": orders(), "the same, scrolled ": orders(500), "two lists side by side": two(), "both scrolled": two(300), "two tables of Windows Forms": forms(),
        "lists in a page that scrolls": nested(), "a dialog over a long list": dialog(), "rows without a place, out of view": empty(), "rows in parts without a size": wrapped(), "three lists with long rows": wordy()}
for name, h in HUGE.items():
    w, text, ids = told_of(h); print(f"     {name}: visible {share(ids, h.true)}, meant {share(ids, h.asked)}, {len(text)} characters")
    check(f"{name.strip()}: what he can see there is told", h.asked <= ids and h.true <= ids, sorted((h.asked | h.true) - ids)[:20])

w, text, ids = told_of(HUGE["the same, scrolled to the middle"]); left = 2000 - sum(w.rows[i]["role"] == "ListItem" for i in ids)
check("how many rows are left out is said, and which ones he sees", f"\n{left} more rows of a long table or list are not listed" in text and "he sees these numbers now: 1005 to 1034." in text, (left, text[-400:]))
check("     and where nothing is scrolled, nothing is said of that", "he sees" not in told_of(HUGE["a mail list of 2000"])[1])
h = Huge(); [h.add("Button", f"Tool {i}", (0, 0, 9, 9)) for i in range(240)]; h.list("List", "Mail", 2000, (0, 100, 500, 600)); text = told_of(h)[1]; check("     also when only a few of the rows were near enough to be kept", "\n1976 more rows" in text, text[-300:])
h = Huge(); box = h.add("Pane", "Settings", (0, 0, 800, 700), 0, actions=["scroll"]); [h.add("CheckBox", f"Option {i}", (0, 30 * i, 300, 20), box, 30 * i < 700, 30 * i < 700) for i in range(400)]; h.buttons("Save")
w, text, ids = told_of(h); check("other controls that are left out are counted as well", h.asked <= ids and "\n152 more controls that are out of view are not listed" in text, text[-300:])
h = Huge(); h.list("List", "Log", 6000, (0, 0, 500, 700)); check("more than the driver gives: that is said", "more in it than can be read" in told_of(h)[1] and "than can be read" not in told_of(mail())[1])
w, text, ids = told_of(none()); check("a list that does not tell where its rows are: the beginning, the buttons, and how many are missing", {0, 1, 2, 3, 4, 5, 2004 + 1, 2004 + 2} <= ids | {0} and "\n1900 more rows" in text, (sorted(ids)[-3:], text[-300:]))
w, text, ids = told_of(HUGE["the same, scrolled to the middle"], sought="colleague", most=5000); check("words that stand in every row do not push out what he sees", HUGE["the same, scrolled to the middle"].asked <= ids and len(text) < 50_000 and "more controls are not listed" in text, (len(ids), len(text)))
h = mail(1000); [e.update(selected=True) for e in h.all if e["role"] == "ListItem"]; w, text, ids = told_of(h); check("all rows chosen: still not all of them are told", h.asked <= ids and len(w.rows) < 320, len(w.rows))
at = lambda role, *frame, up=None, **more: dict(role=role, frame=frame and dict(zip("xywh", frame)) or None, parent_index=up, **more)
R = {0: at("Window", 0, 0, 900, 900), 1: at("Pane", 0, 0, 900, 300, up=0, actions=["scroll"]), 2: at("List", 0, 280, 500, 500, up=1), 3: at("ListItem", 0, 290, 500, 20, up=2), 4: at("ListItem", 0, 400, 500, 20, up=2), 5: at("Button", 400, 400, 50, 20, up=4),
     6: at("ComboBox", 0, 270, 200, 25, up=1), 7: at("List", 0, 295, 200, 400, up=6), 8: at("ListItem", 0, 500, 200, 20, up=7), 9: at("Tree", 500, 0, 300, 250, up=1), 10: at("TreeItem", 500, -40, 300, 20, up=9), 11: at("TreeItem", 520, 20, 280, 20, up=10), 12: at("TreeItem", 520, 260, 280, 20, up=10),
     13: at("Group", 0, 0, 0, 0, up=1), 14: at("Button", 0, 50, 90, 20, up=13), 15: at("Button", up=1), 16: at("Button", 0, 0, 9, 9, up=17), 17: at("Pane", 0, 0, 9, 9, up=16)}
sees = lambda **k: [i for i in range(3, 17) if pilot.in_view(R[i], R, **k)]
check("scrolled out with the list it stands in; an open drop-down and what is under a folder are not", [i for i in sees() if i not in (6, 9)] == [3, 8, 11, 14, 16], sees())
check("and what stands in a part without a size is told, but not pressed", set(sees()) - set(sees(sure=True)) == {14}, sees(sure=True))


# ---- the right press, told in other words than its check ----------------------------
import proof
proof.native = Fake(u=Fake(IsWindow=lambda h: True), popups=lambda h: [], title=lambda h: "", message=lambda h: ("",), says=lambda h: False)


def page(*rows, url="https://example.com/a", title="A", text=()):
    """A web page: rows of (number, role, name[, on[, where it leads]]), one below the other."""
    body = [dict(id=i, role=role, label=label, value=(more[1:] or [""])[0], selected=(more[:1] or [None])[0], enabled=True, at=(0, 30 * n, 90, 30 * n + 20)) for n, (i, role, label, *more) in enumerate(rows)]
    body += [dict(id=900 + n, role="Text", label=t, value="", selected=None, enabled=True, at=(0, 600, 90, 620)) for n, t in enumerate(text)]
    w = pilot.Window(None, 1, 1); w.tap, w.body, w.url, w.title = True, body, url, title; w.rows = {r["id"]: r for r in body if r["role"] != "Text"}
    w.labels = []; w.text = "\n".join([title, url] + [r["label"] for r in body]); return w


site = page((1, "Button", "Buy"), (2, "Text", "Rubber tree"), (3, "Button", "Buy"), (4, "Text", "Clay pot"), (5, "Button", "Buy")); site.options = {}
check("on a page a line of text can be what he goes by", spots.hint("Click the buy button under Clay pot", site, site.describe()).endswith('"under clay pot" can be: 5.'), spots.hint("Click the buy button under Clay pot", site, site.describe()))


def refused(says, *typed):
    """What a form with these words in its boxes is taken to say against them once Save was pressed."""
    had = [(n, "Edit", f"Box {n}") for n in range(2, 2 + len(typed))] + [(1, "Button", "Save")]
    return proof.Press(dict(do="click", id=1), "Save", page(*had), [dict(do="set", id=n, value=t) for n, t in enumerate(typed, 2)]).complaint(page(*had, text=(says,)))
trip = "Weekend in Barcelona"
check("a no that begins with his own words is a no", refused(trip + " already exists.", trip) and refused(trip + " is already taken", trip) and refused("The wrong trousers already exists", "The wrong trousers"), refused(trip + " already exists.", trip))
check("and his own words are none, also with a name before them or two of them in one line", not refused("The wrong trousers", "The wrong trousers") and not refused("Ada: I was wrong about this film", "I was wrong about this film")
      and not refused("Something went wrong cannot come", "Something went wrong", "cannot come"), refused("Something went wrong cannot come", "Something went wrong", "cannot come"))


def meant(was, now, check, id=1, goal="", steps=()): return proof.Press(dict(do="click", id=id), was.rows[id]["label"], was, steps).meant(check, now, goal)
def one(label): return page((1, "Button", label))


like = page((1, "Button", "Like 41"), (2, "Button", "Like 41"), (3, "Button", "Share")); on = dict(id=1, selected=True)
check("of two buttons with one name the one that was pressed counts", meant(like, page((7, "Button", "Like 42"), (2, "Button", "Like 41"), (3, "Button", "Share")), on))
check("and not the other", not meant(like, page((1, "Button", "Like 41"), (8, "Button", "Like 42"), (3, "Button", "Share")), on) and not meant(like, page((9, "Button", "Like 41"), (8, "Button", "Like 42"), (3, "Button", "Share")), on))
check("a like that went down is not one", not meant(like, page((7, "Button", "Like 40"), (2, "Button", "Like 41"), (3, "Button", "Share")), on))
check("another button in its place says nothing about it", not meant(page((1, "Button", "Next")), page((5, "Button", "Delete all")), on) and not meant(page((1, "Button", "Follow Ada"), (2, "Button", "Follow Bo")), page((6, "Button", "Follow Bo")), on))
film = page((1, "Button", "Play (k)"), text=["Autoplay is on. Pause between songs"])
check("play that turned into pause", meant(film, page((1, "Button", "Pause (k)"), text=["Autoplay is on. Pause between songs"]), dict(shows="Pause")))
check("also in Spanish", meant(page((1, "Button", "Reproducir (k)")), page((4, "Button", "Pausa (k)")), on))
check("but not a clock on the button that runs anyway", not meant(page((1, "Button", "Play 0:41")), page((1, "Button", "Play 0:42")), on))
check("nor a button that wants a sign-in", not meant(page((1, "Button", "Follow")), page((1, "Button", "Sign in")), on) and not meant(page((1, "Button", "Follow")), page((1, "Button", "Follow failed")), dict(gone="Follow")))
check("a box that was ticked already and is not any more", not meant(page((1, "CheckBox", "VIP", True)), page((1, "CheckBox", "VIP", False)), on))
news = page((1, "Hyperlink", "Notifications", None, "https://example.com/i/notifications"), (2, "Hyperlink", "Home", None, "https://example.com/home")); there = page((5, "Hyperlink", "Home"), url="https://example.com/i/notifications", title="Notifications")
check("an address written another way", meant(news, there, dict(address="/home" "/notifications")) and meant(news, there, dict(address="example.com/notifications/")))
check("not another place, another site or a sign-in", not any((meant(news, there, dict(address="/settings/notifications/all")), meant(news, there, dict(address="other.com/notifications")), meant(news, there, dict(address="ample.com/notifications")), meant(news, page(url="https://example.com/login?next=/notifications"), dict(address="/x/notifications")),
      meant(news, page(url="https://example.com/home", title="Home"), dict(address="/home" "/notifications")))))
check("a tab that was open already, for a check on it that holds", meant(page((1, "TabItem", "Drafts", True), text=["No drafts"]), page((1, "TabItem", "Drafts", True), text=["No drafts"]), dict(shows="No drafts")))
row = page((1, "ListItem", "Invoice", True)); check("a row that was marked already is not opened by that", not meant(row, row, dict(shows="Invoice")) and meant(row, row, on))
dead = page((1, "Hyperlink", "Drafts", None, "https://example.com/drafts#"), url="https://example.com/drafts#"); check("a link that leads nowhere is not where he is", not meant(dead, dead, dict(address="/drafts")))
check("nor a press on an open tab a proof that what was typed is saved", not proof.Press(dict(do="click", id=1), "Drafts", page((1, "TabItem", "Drafts", True), (2, "Edit", "Name")), [dict(do="set", id=2, value="Ada Lovelace")]).meant(dict(shows="Ada Lovelace"), page((1, "TabItem", "Drafts", True), (2, "Edit", "Name"), text=["Ada Lovelace"])))
big = page(*[(n, "Button", f"Like {n}") for n in range(1, 1501)]); after = page(*[(n + 2000, "Button", f"Like {n + (n == 700)}") for n in range(1, 1501)]); t = time.perf_counter(); seen = meant(big, after, dict(id=700, selected=True), 700); t = time.perf_counter() - t
check(f"1500 buttons drawn anew: the right one is found in under a quarter of a second ({1000 * t:.0f} ms)", seen and t < .25, (seen, t))
check("a number he said himself has to be reached, one that was only guessed has not", not meant(one("Volume 50"), one("Volume 60"), dict(shows="Volume 70"), goal="Turn the volume to seventy") and meant(one("Votes 4"), one("Votes 6"), dict(shows="Votes 5"), goal="Vote for it"))
check("a price, a share or a clock that moves says nothing about the press", not any(meant(one(a), one(b), on) for a, b in (("Buy 30", "Buy 31"), ("Kaufen 30", "Kaufen 31"), ("Bid 12", "Bid 13"), ("Lamp $30", "Lamp $31"), ("Upload 40%", "Upload 41%"), ("Record 5 s", "Record 6 s"))))
cats = page((1, "Hyperlink", "New", None, "https://example.com/r/dogs/new"), url="https://example.com/r/dogs"); dogs = page((9, "Button", "Sort"), url="https://example.com/r/dogs/new", title="Dogs")
check("nor is the new page of the dogs the one of the cats", not meant(cats, dogs, dict(address="/r/cats/new"), goal="Show me the new cats") and meant(cats, dogs, dict(address="/pets/dogs/new"), goal="Show me the new dogs"))
tabs = page((1, "TabItem", "Drafts", True), (2, "Button", "Save")); check("an open tab is no proof for the press before it", not any(meant(tabs, tabs, x, steps=[dict(do="click", id=2)]) for x in (on, dict(shows="Drafts"))) and meant(tabs, tabs, on, steps=[dict(do="scroll", way="down")]))
turn = lambda a, b: proof.Press(dict(do="click", id=1), a, one(a)).turned(one(b)); check("a follow that was taken back is seen, a button that says Saved for a moment is none of that", (turn("Follow", "Following"), turn("Follow", "Follow"), turn("Save", "Saved"), turn("Copy", "Copy"), turn("Play", "Pause")) == (True, False, None, None, None))


def went(link, url, title, *text): return proof.Press(dict(do="click", id=1), link, page((1, "Hyperlink", link))).went(page(url=url, title=title, text=text))
check("an article about an error is no error page", went("How to fix error 0x80070005", "https://example.com/fix-error-0x80070005", "How to fix error 0x80070005", "How to fix error 0x80070005", "By Ada") and went("#404 Crash at start", "https://example.com/issues/404", "Crash at start"))
check("but a page that is not there, or wants a sign-in, is one", not went("Notifications", "https://example.com/login?next=/notifications", "Notifications") and not went("How to fix error 5", "https://example.com/fix", "404 Not found") and not went("Fix it", "https://example.com/fix", "Example", "Something went wrong"))
check("nor is a login page the Login history, but it is what Login opens", not went("Login history", "https://example.com/login?next=/history", "Example") and not went("Sign-in activity", "https://example.com/signin", "Example")
      and went("Login", "https://example.com/login", "Login") and went("Login history", "https://example.com/login-history", "Login history"))
way = proof.turned_on
check("add and remove, turn on and turn off, full screen and out of it", [way(*x) for x in (("Add to favorites", "Remove from favorites"), ("Remove from Watch later", "Add to Watch later"), ("Turn on Bluetooth", "Turn off Bluetooth"), ("Turn camera off", "Turn camera on"), ("Full screen (f)", "Exit full screen (f)"), ("Exit full screen", "Full screen"))] == [True, False, True, False, True, False])
check("not the button of another thing", not any(way(*x) is not None for x in (("Turn on Bluetooth", "Turn off Wi-Fi"), ("Add to favorites", "Remove from list"), ("Turn on", "Turn on"), ("Full screen", "Exit"))))
check("a no written with can't or won't is one", refused("You can't use this name", "Ada") and refused("The file won\u2019t be saved here", "Ada") and not refused("Saved in Cantor's folder", "Ada"))
check("but what he will not see any more after Hide or Mute is no refusal", not any(refused(t, "Ada") for t in ("You won't see this post again", "We won\u2019t show you ads like this", "You won't be notified about this chat", "You won't get notifications from Bo")) and refused("Your changes won't be saved", "Ada") and refused("You won't see this post again. Error 5", "Ada"))


def slow(change, hung, wait=0.0):
    """An app that is busy: it shows the result only from this look on, and each look takes so long. How often was it looked at, and what is missing at the end?"""
    n, was = [0], pilot.native
    def read():
        n[0] += 1; time.sleep(wait)
        if hung and n[0] < change: raise pilot.Stop("cannot read the window: no answer")
        w.text = "Ada" if n[0] >= change else "nobody"
    w = Fake(at=dict(window_id=1), rows={}, text="", title="", read=read, holds=lambda x: pilot.Window.holds(w, x)); l = pilot.TerpPilot(Fake(), Fake(), None)
    pilot.native = Fake(u=Fake(IsWindowVisible=lambda h: True, IsWindow=lambda h: True, IsHungAppWindow=lambda h: hung))
    try: return l.shows(w, [dict(shows="Ada")])
    finally: pilot.native = was


check("one look that takes longer than the whole wait is not the last one", slow(2, False, 1.6) == [])
check("an app that answers nobody while it saves gets its time", slow(40, True) == [])
check("and one that never shows it is given up", slow(10 ** 9, False) == [dict(shows="Ada")])


def gone():
    """The browser goes away between the press on an open tab and the look at it."""
    def read(): raise pilot.Stop("the window is gone")
    l = pilot.TerpPilot(Fake(), Fake(), None); l.pressed = proof.Press(dict(do="click", id=1), "Drafts", tabs); w = page((1, "TabItem", "Drafts", True)); w.read = read; return l.shows(w, [on])


check("a window that cannot be read proves nothing", gone() == [on])
check("a check in no known form is no reason to stumble", not any(meant(like, like, x) for x in ({}, dict(id=99, selected=True), dict(shows=""), dict(gone=""), dict(address=""), dict(changed=None), 5)))
print(f"{good}/{good + bad}"); sys.exit(bool(bad))
