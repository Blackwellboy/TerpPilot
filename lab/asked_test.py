"""Does it do what was asked for, all of it and no more, and does it say what was really done? See truth.py.

    python lab/asked_test.py        the real planner and window on a pretend program, with a scripted model. No window
"""
import json, sys
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import knobs, pilot, native, proof, tongue, truth
good = []


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:900]}", flush=True)


# ---- ctrl+s in a program that shows nothing for it
def pressed(state, how=""):
    pad = Fake(at=dict(window_id=1), rows={1: dict(id=1, role="Edit", label="Text", value="milk")}, title="a.txt - Pad", text="", labels=())
    step = dict(do="key", keys="ctrl+s"); press = proof.Press(step, "ctrl+s", pad); job = Fake(deeds=["pressed ctrl+s"], steps=[step], window=pad, pressed=press, led=False, looked={}, waited=0, touched={}, before=False, saves={1: Fake(press=press, state=state, how=how)})
    return (truth.gap("Save this.", job) or [""])[0]
was, truth.native.u = truth.native.u, type("U", (), dict(IsWindow=lambda s, h: 1, IsWindowEnabled=lambda s, h: 1))()
check("the file has it, so a window that shows nothing is no reason to doubt; else it is", not pressed("yes", "the file") and "nothing in the window changed" in pressed("open") and "nothing in the window changed" in pressed("yes", "closed"), (pressed("yes", "the file"), pressed("open")))
truth.native.u = was


# ---- his words and the names in a window
def win(*rows, options=None):
    return Fake(rows={i: dict(dict(enabled=True), role=r, label=n, **({"selected": v} if type(v) is bool else {"value": v})) for i, (r, n, v) in enumerate(rows)}, options=options or {}, at=dict(window_id=1))
def extra(goal, i, w, value=None):
    return truth.extra(goal, dict(do="click", id=i) if value is None else dict(do="set", id=i, value=value), w.rows[i], w)
guests = win(("RadioButton", "Monday", False), ("RadioButton", "Friday", False), ("Edit", "Seats", "1"), ("CheckBox", "Parking space", False), ("CheckBox", "Lunch", True), ("ComboBox", "Room", "Oak"), options={5: ["Oak", "Elm", "Birch"]})
says = "Tom's coming on Monday now, and he needs a parking space."
check("another day than the one he said", '"Monday", not "Friday"' in extra(says, 1, guests) and not extra(says, 0, guests), extra(says, 1, guests))
check("a number and a box he did not speak of", extra(says, 2, guests, "2") and extra(says, 4, guests) and not extra(says, 3, guests), (extra(says, 2, guests, "2"), extra(says, 4, guests)))
check("a number he did say, as a word, or as part of a name", not extra("Four of them on Monday", 2, guests, "4") and not extra("Two more seats please", 2, guests, "3"))
check("another choice of a list than the one he said", extra("Put them into the birch room", 5, guests, "Elm") and not extra("Put them into the birch room", 5, guests, "Birch"))
check("nothing is said when he names nothing that is there", not extra("Get it ready for Tom", 1, guests) and not extra("Get it ready for Tom", 4, guests))
check("nothing is said when he means several at once", not extra("Everything but the parking space", 4, guests) and not extra("Untick all of the boxes and tick parking", 4, guests))
check("what he wants left alone is, and what he wants changed beside it is not", truth.extra("Turn off the spell check but leave the grammar check on", dict(do="menu", path=["Tools", "Check grammar"]), {}, guests)
      and not truth.extra("Turn off the spell check but leave the grammar check on", dict(do="menu", path=["Tools", "Check spelling"]), {}, guests))
table = win(("CheckBox", "Paid Row 1", False), ("CheckBox", "Paid Row 2", False), ("CheckBox", "Bridge", False))
check("the cells of a table are not judged by their names", not extra("Mark the bridge as paid", 0, table))

chores = win(("CheckBox", "Take out the bins", False), ("CheckBox", "Clean the windows", True), ("CheckBox", "Clean the oven", False), ("CheckBox", "Select mail from the oven", False))
left = lambda goal, now=chores, before=chores, touched=(): [n for n, _ in truth.missing(goal, now, before, touched)]
both = "The bins are out. The windows aren't clean after all, so untick those."
check("one of two that was forgotten", left(both, touched={"Clean the windows"}) == ["Take out the bins"], left(both, touched={"Clean the windows"}))
check("none is when both were done", left(both, touched={"Clean the windows", "Take out the bins"}) == [])
check("a box that is as he wants it already is not", left("Untick the oven and tick the windows") == [], left("Untick the oven and tick the windows"))
emptied = win(("CheckBox", "Breakfast", False)); full = win(("CheckBox", "Breakfast", True))
check("nor one that a saved form has put back", left("With breakfast, and save it", emptied, full) == [])
check("'without breakfast and garage' wants both off", [truth.wants("A room without breakfast and garage", n) for n in ("Breakfast", "Garage")] == [False, False] and [truth.wants("Turn off spelling and turn on grammar", n) for n in ("Spelling", "Grammar")] == [False, True]
      and [truth.wants("Show the grid and hide the rulers.", n) for n in ("Grid", "Rulers")] == [True, False])
check("a name with a no in it is wanted on when he says that name", truth.wants("Disable animations", "Disable animations") and truth.wants("Turn on do not disturb", "Do not disturb") and not truth.wants("Disable animations", "Animations") and not truth.wants("Turn off do not disturb", "Do not disturb"))
video = win(("Button", "Like this video", False), ("Button", "Like", False), ("Button", "Hall heating", False), ("Button", "Subtitles", True))
check("a button that stays down needs all of its name", left("I'd like to turn on the subtitles for this video", video, video, {"Subtitles"}) == [] and left("Turn on the heating in the hall and the subtitles", video, video, {"Subtitles"}) == ["Hall heating"], left("I'd like to turn on the subtitles for this video", video, video, {"Subtitles"}))
check("what he took back is not missed", left("Tick take out the bins. No, the windows.", touched={"Clean the windows"}) == [])
pair = win(("CheckBox", "Spelling", True), ("CheckBox", "Grammar", False), ("CheckBox", "Check grammar", False))
check("both boxes are named, but only one is on", left("Turn on both spelling and grammar.", pair, pair, {"Spelling"}) == ["Grammar"])
check("both by itself still says nothing about which ones", not left("Turn on both boxes.", pair, pair, {"Spelling"}) and not left("Turn on both spelling and the others.", pair, pair, {"Spelling"}))
pair = win(("CheckBox", "Spelling", False), ("CheckBox", "Check grammar", False))
other = win(("CheckBox", "Spelling", False), ("CheckBox", "Check grammar", True))
off = "Turn off both spelling and check grammar."
check("off goes for both, even when the second name starts with check", not left(off, pair, pair, {"Spelling"}) and left(off, other, other, {"Spelling"}) == ["Check grammar"])
check("a click that turned the second box on is no proof of off", left(off, other, pair, {"Spelling", "Check grammar"}) == ["Check grammar"])
check("numbers in words", truth.counted("Set it to twenty five, that one, and 7.5") == ["7.5", "25"], truth.counted("Set it to twenty five, that one, and 7.5"))
days = win(("RadioButton", "Monday", False), ("RadioButton", "Friday", True))
check("'from Monday to Friday' does not want Monday", left("Move it from Monday to Friday", days, win(("RadioButton", "Monday", False), ("RadioButton", "Friday", False)), {"Friday"}) == [])
slides = lambda *names: win(*(("ListItem", n, n == "Budget") for n in names))
check("where it stands in its list is counted", truth.place("Move the budget to the top", slides("Intro", "Budget", "Team"), slides("Intro", "Team", "Budget")) == ("Budget", 2, 3, False)
      and truth.place("Budget has to come last", slides("Intro", "Team", "Budget"), slides("Budget", "Intro", "Team"))[3] and not truth.place("Open the first one, the budget", slides("Intro", "Budget"), slides("Intro", "Budget")) and not truth.place("Go to the end of the budget", slides("Budget", "Intro"), slides("Budget", "Intro")))
check("a password is never repeated to him", "hunter2" not in truth.done(dict(do="set", value="hunter2"), dict(label="Password", role="Edit", is_password=True)))
check("an account number in a plain text box is not read out", truth.done(dict(do="set", value="1234"), dict(label="Account number", role="Edit")) == "filled in Account number")


# ---- the real planner
class Form:
    """A program with choices, boxes and a list, as its driver tells it. ctrl+s does nothing here, and Save says so."""
    def __init__(s): s.v = dict(day="", seats="1", bins=False, windows=True, note="old", said="Ready"); s.list = ["Intro", "Team", "Budget"]
    def rows(s):
        v = s.v; tick = lambda name, on, role="CheckBox": dict(role=role, label=name, selected=on)
        return [*(tick(d, v["day"] == d, "RadioButton") for d in ("Monday", "Friday")), dict(role="Edit", label="Seats", value=v["seats"]), tick("Take out the bins", v["bins"]), tick("Clean the windows", v["windows"]),
                dict(role="Edit", label="Note", value=v["note"]), dict(role="Button", label="Save"), dict(role="Button", label="Up"), *(dict(role="ListItem", label=n, selected=n == "Budget") for n in s.list), dict(role="Text", label=v["said"])]
    def call(s, what, **k):
        ok = dict(ok=True, ms=1, text="", data={}, image=None); i = int(k["element_token"].split(":")[1]) if k.get("element_token") else None; v = s.v
        if what == "get_window_state":
            rows = [dict(r, element_index=n, enabled=True) for n, r in enumerate(s.rows())]
            return dict(ok, data=dict(snapshot_id="s", tree_markdown="", elements=rows, window_title="Desk", app_name="desk.exe"))
        if what == "click":
            if i in (0, 1): v["day"] = ("Monday", "Friday")[i]
            elif i in (3, 4): v[("bins", "windows")[i - 3]] ^= True
            elif i == 6: v["said"] = "Saved: " + v["note"]
            elif i == 7 and (at := s.list.index("Budget")): s.list.insert(at - 1, s.list.pop(at))
        elif what == "set_value": v[{2: "seats", 5: "note", 12: "room"}[i]] = k["value"]
        return ok


class Model:
    """Says what it is given to say, and keeps what it was told."""
    long, name, short, slow, dropped = 10 ** 9, "m", False, True, False
    def __init__(s, careful, *said): s.careful, s.said, s.asked = careful, list(said), []
    def ask(s, text, on_text=None, picture=None): s.asked.append(text); on_text((s.said.pop(0) if s.said else '{"do":"fail","say":"no more"}') + "\n"); return {}
    def drop(s): return True
    def gone(s): return False


pilot.native.options = lambda hwnd, rows: {}
knobs.put = lambda window, row, value: False                # there is no real window to look into
native.u = type("U", (), dict(IsWindow=lambda s, h: 1, __getattr__=lambda s, n, u=native.u: getattr(u, n)))()       # but it is still open
def job(goal, *said, careful=True, yes=False):
    f, m = Form(), Model(careful, *said); return f, pilot.TerpPilot(f, m, lambda *a: yes).run(goal, pilot.Window(f, 1, 1), 9), m
click, done = lambda i: json.dumps(dict(do="click", id=i)) + "\n", lambda say="Done.", **x: json.dumps(dict(do="done", expect=[x] if x else [], say=say))
put = lambda i, v: json.dumps(dict(do="set", id=i, value=v)) + "\n"

# ---- a box with three states. The driver leaves "selected" out while it is half ticked. half -> all -> none -> half
class Three(Form):
    turns = dict(half="all", all="none", none="half")
    def __init__(s, state="half", actions=("invoke", "toggle")): super().__init__(); s.state, s.actions, s.presses = state, list(actions), 0
    def rows(s): rows = super().rows(); rows[3] = dict(role="CheckBox", label="Select all songs", actions=s.actions, **{} if s.state == "half" else dict(selected=s.state == "all")); return rows
    def call(s, what, **k):
        if what == "click" and k["element_token"].endswith(":3"): s.presses += 1; s.state = s.turns[s.state]; return dict(ok=True, ms=1, text="", data={}, image=None)
        return super().call(what, **k)
def three(goal, *said, state="half", careful=True):
    f, m = Three(state), Model(careful, *said); return f, pilot.TerpPilot(f, m, lambda *a: False).run(goal, pilot.Window(f, 1, 1), 9), m
told = lambda f: next(l for l in pilot.Window(f, 1, 1).read().describe().splitlines() if "Select all" in l)
check("a half-ticked box is told as mixed, the others as on and off", ['"mixed"' in told(Three(x)) for x in ("half", "all", "none")] == [True, False, False], [told(Three(x)) for x in ("half", "all", "none")])
check("a box that nobody can tick from here says nothing about its state, and that is not half", "selected" not in told(Three(actions=["invoke"])) and "selected" not in told(Three(actions=())), told(Three(actions=())))
for careful in (True, False):
    for way, end in (("Untick", "none"), ("Tick", "all")):
        f, r, m = three(f"{way} select all songs.", *[put(3, "off" if end == "none" else "on") + done("That is done.", id=3, selected=end == "all")] * 3, careful=careful)
        check(f"{way} a half-ticked box, careful {careful}: it ends {end}, and only then it says so", f.state == end and r["status"] == "done" and f.presses == (2 if end == "none" else 1), (f.state, f.presses, r))
    f, r, m = three("Untick select all songs.", put(3, "off") + done("That is done.", id=3, selected=False), state="none", careful=careful)
    check(f"one that is empty already is not pressed, careful {careful}", f.state == "none" and not f.presses and r["status"] == "done", (f.state, f.presses, r))

def firewall(change):
    class Security(Three):
        label, hint, key = "Firewall", "Home", "A"
        def rows(s):
            rows = super().rows()
            rows[3].update(label=s.label, hint=s.hint, automation_id=s.key)
            return rows
    f, asked = Security(), []
    def approve(*a):
        asked.append(f.label)
        if change == "hint": f.hint = "Office"
        if change == "key": f.key = "B"
        if change == "state": f.state = "all"
        return change != "no"
    def highlight(row, **kw):
        if asked and not kw.get("hold"):
            if change == "late name": f.label = "Public view"
            if change == "late state": f.state = "all"
    m = Model(True, *[put(3, "on") + done(id=3, selected=True)] * 2)
    p = pilot.TerpPilot(f, m, approve)
    p.touch = highlight
    result = p.run("Tick Firewall.", pilot.Window(f, 1, 1), 6)
    return f.presses, f.state, asked, result["status"]

for change in ("hint", "key", "state", "late name", "late state", "no", "unchanged"):
    result = firewall(change)
    expected = (int(change == "unchanged"), "all" if change in ("state", "late state", "unchanged") else "half",
                ["Firewall"], {"no": "declined", "unchanged": "done"}.get(change, "unproven"))
    check("The checkbox must still be the one approved, with the same state: " + change, result == expected, result)

f, r, m = job("Tom's coming on Monday now.", click(1) + done(id=1, selected=True), click(0) + done(id=0, selected=True))
check("the wrong day is not pressed, and the model puts it right by itself", f.v["day"] == "Monday" and r["status"] == "done" and len(m.asked) == 2 and '"Monday", not "Friday"' in m.asked[1], (f.v, r, m.asked[1][:300]))
f, r, m = job("Tom's coming on Monday now.", *[click(1) + done("Monday it is.", id=1, selected=True)] * 2, done("Monday it is.", id=1, selected=True))
check("one that insists may have it, but he hears what it is", f.v["day"] == "Friday" and r["say"] == "I chose Friday. I did nothing with Monday, which is off.", (f.v, r))
f, r, m = job("Tom's coming on Monday now.", click(1) + done(id=1, selected=True), click(0) + done(id=0, selected=True), careful=False); check("a large model is not held up before a press, only before it says done", f.v["day"] == "Monday" and r["status"] == "done" and len(m.asked) == 2 and '"Monday"' in m.asked[1], (r, m.asked[1][:300]))

for careful in (True, False):
    f, r, m = job(both, click(4) + done("Both are right now.", id=4, selected=False), click(3) + done("Both are right now.", id=3, selected=True), careful=careful)
    check(f"what was forgotten is done after all, careful {careful}", f.v["bins"] and not f.v["windows"] and r["status"] == "done" and len(m.asked) == 2, (f.v, r))
f, r, m = job(both, click(4) + done("Both are right now.", id=4, selected=False), done("Both are right now.", id=4, selected=False))
check("he hears what was done and what was not, when the model leaves it", r["status"] == "unproven" and r["say"] == "I turned Clean the windows off. I did nothing with Take out the bins, which is off.", r)
f, r, m = job("Four seats on Friday.", click(1) + done("Four on Friday.", id=1, selected=True), put(2, "4") + done("Four on Friday.", id=2, value="4"))
check("a number he said and nobody used is asked about", f.v["seats"] == "4" and r["status"] == "done" and "The user said 4 too" in m.asked[1], (f.v, r))
f, r, m = job("Four seats on Friday.", *[click(1) + done("Four on Friday.", id=1, selected=True), done("Four on Friday.", id=1, selected=True)]); check("once only, and then the model's word counts", r["status"] == "done" and len(m.asked) == 2, r)
f, r, m = job(both, click(4) + click(3) + done("Both are right now.", id=3, selected=True)); check("nobody is asked twice when it is all there", len(m.asked) == 1 and r["status"] == "done", (len(m.asked), r))

pair_goal = "Turn on both take out the bins and clean the windows."
on = done("Both are on.", id=3, selected=True)
wrong = click(4) + click(3) + on
f, r, m = job(pair_goal, wrong, on)
check("a fresh check on one cannot hide turning the other off", r["status"] == "unproven" and "Clean the windows is off" in r["say"] and "did nothing" not in r["say"], r)
f, r, m = job(pair_goal, wrong, click(4) + on)
check("it can put the second box right", r["status"] == "done" and f.v["bins"] and f.v["windows"] and len(m.asked) == 2, (f.v, r))
f, r, m = job(pair_goal, click(3) + on)
check("the second box was already on", r["status"] == "done" and f.v["windows"] and len(m.asked) == 1, r)

goal = "Set seats to 4, set note to lunch and save it."
end = done("Saved.", id=5, value="lunch")
f, r, m = job(goal, put(2, "4") + put(5, "lunch") + end, end)
check("filling in two boxes is not saving", r["status"] == "unproven" and "did not press Save" in r["say"], r)
f, r, m = job(goal, put(2, "4") + put(5, "lunch") + end, click(6) + done("Saved.", shows="Saved: lunch"))
check("it can still save after filling in both", f.v["said"] == "Saved: lunch" and r["status"] == "done" and len(m.asked) == 2, r)
goal = "Choose Friday, set note to lunch and save it."
f, r, m = job(goal, click(1) + put(5, "lunch") + end, end)
check("choosing a day and filling in a box is not saving either", r["status"] == "unproven" and "did not press Save" in r["say"], r)
f, r, m = job(goal, click(1) + put(5, "lunch") + end, click(6) + done("Saved.", shows="Saved: lunch"))
check("the missing Save can still be pressed once", f.v["said"] == "Saved: lunch" and r["status"] == "done" and len(m.asked) == 2, r)

class Labelled(Form):
    def rows(s):
        rows = super().rows()
        rows[3].update(role=role, label=label)
        return rows
Plain, Form = Form, Labelled
role = "CheckBox"
for label in ("Show book titles", "Order updates", "Send a copy"):
    goal = f"Tick {label}, set note to lunch and save it."
    f, r, m = job(goal, click(3) + put(5, "lunch") + end, end, yes=True)
    check(f"the words on a tick are not a press: {label}", f.v["bins"] and f.v["said"] == "Ready" and r["status"] == "unproven" and "did not press Save" in r["say"], r)
check("after approval for Send a copy it does not ask for another press", len(m.asked) == 1, r)
label = "Show book titles"
f, r, m = job("Tick Show book titles, set note to lunch and save it.", click(3) + put(5, "lunch") + end, click(6) + done("Saved.", shows="Saved: lunch"))
check("it can still save after the tick", f.v["said"] == "Saved: lunch" and r["status"] == "done" and len(m.asked) == 2, r)
label = "Note"
for role in ("Button", "Custom"):
    f, r, m = job("Turn on Note, set Note to lunch and save it.", click(3) + put(5, "lunch") + done("Note set.", id=5, value="lunch"))
    check(f"a box with the same name cannot hide an earlier {role} and prompt another press", f.v["bins"] and f.v["note"] == "lunch" and len(m.asked) == 1, (r, m.asked[1:]))
Form = Plain

class More(Form):
    def rows(s): return super().rows() + [dict(role="Edit", label="Room", value=s.v.get("room", ""))]
Plain, Form = Form, More
end = done("All three are set.", id=5, value="lunch")
f, r, m = job("Set seats to 4, set note to lunch and set room to Oak.", put(2, "4") + put(5, "lunch") + end, end)
check("one of three boxes still empty", r["status"] == "unproven" and "Room" in r["say"] and "empty" in r["say"], r)
f, r, m = job("Set note to lunch, tick take out the bins and set room to Oak.", put(5, "lunch") + click(3) + end, end)
check("a tick does not fill in the last box", r["status"] == "unproven" and "Room is still empty" in r["say"], r)
for empty in ("empty", "an empty string"):
    f, r, m = job(f"Set seats to 4, set note to lunch and set room to {empty}.", put(2, "4") + put(5, "lunch") + end)
    check(f"an empty box can be what he wanted: {empty}", r["status"] == "done" and len(m.asked) == 1, r)
room = "Set seats to 4, set note to lunch and set room to Oak and save it."
two = put(2, "4") + put(5, "lunch")
save = click(6) + done("Saved.", shows="Saved: lunch")
f, r, m = job(room, two + end, end)
check("the empty last field comes before Save", r["status"] == "unproven" and "Room" in r["say"] and "empty" in r["say"] and f.v["said"] == "Ready", r)
f, r, m = job(room, two + end, put(12, "Oak") + save)
check("the missing field can be filled before saving", r["status"] == "done" and f.v.get("room") == "Oak" and f.v["said"] == "Saved: lunch" and len(m.asked) == 2, (f.v, r))
f, r, m = job(room, two + end, save)
check("a receipt cannot hide an omitted field or cause a second Save", r["status"] == "unproven" and "Room" in r["say"] and "empty" in r["say"] and len(m.asked) == 2, r)
f, r, m = job(room.replace("Oak", "empty"), two + save)
check("an explicitly empty field is fine on Save", r["status"] == "done" and len(m.asked) == 1, r)

class Clears(More):
    def rows(s):
        rows = super().rows()
        if s.v["said"] == "Ready": rows[-1]["value"] = "Oak"
        return rows
Form = Clears
f, r, m = job(room, two + save)
check("Save may clear a field that was already right", r["status"] == "done" and f.rows()[-1]["value"] == "" and len(m.asked) == 1, r)
class Rooms(More):
    options = ["Oak", "Elm"]
    def rows(s):
        rows = super().rows()
        rows[-1].update(role="ComboBox", options=s.options)
        return rows
Form = Rooms
goal = "Set note to lunch, tick take out the bins and set room to Oak and save it."
tick = put(5, "lunch") + click(3)
f, r, m = job(goal, tick + save)
check("Save cannot hide an empty drop-down with the requested option", r["status"] == "unproven" and "Room was still empty" in r["say"] and len(m.asked) == 1, r)
f, r, m = job(goal, tick + end, put(12, "Oak") + save)
check("the drop-down can still be set before Save", r["status"] == "done" and f.v.get("room") == "Oak" and f.v["said"] == "Saved: lunch" and len(m.asked) == 2, r)
class Booked(Rooms):
    saves, selected = 0, None
    def call(s, what, **k):
        if what == "click" and k.get("element_token") == "s:6":
            s.saves += 1
        return super().call(what, **k)
    def rows(s):
        rows = super().rows()
        rows[-1]["value"] = "Elm" if s.v["said"] == "Ready" else "Oak"
        rows[-1]["selected"] = s.selected
        return rows
Form = Booked
f, r, m = job(room, two + save)
check("Save with a different room already chosen", r["status"] == "unproven" and "Room" in r["say"] and len(m.asked) == 1, r)
f, r, m = job(goal, tick + save, save)
check("a new form cannot hide the wrong room at Save", r["status"] == "unproven" and "Room" in r["say"] and len(m.asked) == 2 and f.v["said"] == "Saved: lunch", r)
f, r, m = job(goal.replace("Oak", "Elm"), tick + save)
check("the room was already right before Save", r["status"] == "done" and len(m.asked) == 1, r)
for label, request, replies in (
    ("one other field", "Set note to lunch and set room to Oak and save it.", [put(5, "lunch") + save]),
    ("answer without a check", room, [two + click(6) + '{"do":"answer","say":"All done."}']),
    ("two clicks in one reply", room, [two + click(6) + save]),
    ("another click after a look", room, [two + click(6) + '{"do":"look"}', save]),
):
    f, r, m = job(request, *replies)
    check(f"wrong room, one Save: {label}", f.saves == 1 and r["status"] == "unproven" and "Room" in r["say"], (f.saves, r))
Booked.selected = True
f, r, m = job(room, two + save)
check("a selected box can still show the wrong room", f.saves == 1 and r["status"] == "unproven" and "Room" in r["say"], (f.saves, r))
Booked.selected = None
for web in (False, True):
    # Native fields use the last write. A web field can revert before Save.
    page = pilot.Window(Booked(), 1, 1).read()
    if web:
        page.tap = lambda *a: None
        page.body = [dict(r, id=i) for i, r in page.rows.items()]
    page.options[12] = ["Oak", "Elm"]
    page.rows[12].pop("options")
    steps = [json.loads(x) for x in (two + put(12, "Oak") + click(6)).splitlines()]
    press = proof.Press(steps[-1], "Save", page, steps[:-1])
    page.options[12][:] = ["Oak"]
    page.rows[12]["value"] = "Oak"
    job_seen = Fake(steps=steps, pressed=press, window=page, deed_roles=["Edit", "Edit", "ComboBox", "Button"],
                    deeds=["set Seats to 4", "set Note to lunch", "set Room to Oak", "pressed Save"])
    gap = truth.field_gap(room, job_seen, False)
    check(f"keep the choice evidence from before Save, web={web}", bool(gap and "Room" in gap[1]) == web, gap)
class WebRooms(pilot.Window):
    url, tabs, live = "https://practice.test/rooms", [], "Oak"
    def read(s):
        super().read()
        s.rows[12]["value"] = s.live
        for i, row in s.rows.items():
            row.update(id=i, web=True, selected=row.get("selected"), focused=False, hint="", value=row.get("value", ""))
        s.body = list(s.rows.values())
        return s
    recent = steady = read
    def tap(s): pass
    def cursor(s): return None
    def value_of(s, row): return s.live if row["id"] == 12 else row["value"]
    def set(s, row, value): s.hands.call("set_value", element_token=f"s:{row['id']}", value=value)
    def click(s, row):
        s.saved = s.live
        s.hands.call("click", element_token=f"s:{row['id']}")
        s.live = "Oak"

f, m = Booked(), Model(True, two + save)
page, agent = WebRooms(f, 1, 1), pilot.TerpPilot(f, m, lambda *a: False)
def highlight(row, **kw):
    if row["label"] == "Save":
        page.live = "Elm"
agent.touch = highlight
r = agent.run(room, page, 9)
check("room changed during the Save highlight", f.saves == 1 and page.saved == "Elm" and r["status"] == "unproven" and "Room" in r["say"], (f.saves, r))
Booked.options = ["Oak"]
f, r, m = job(room, two + save)
check("do not guess when a value is not a known choice", r["status"] == "done" and len(m.asked) == 1, r)
Form = Rooms
Rooms.options = []
f, r, m = job(goal, tick + end, end)
check("unknown drop-down options do not hide a missed Save", r["status"] == "unproven" and "did not press Save" in r["say"], r)

# A native list belongs to Window.options. The app reuses that list for the next booking.
choices = []
def room_options(hwnd, rows):
    choices[:] = ["Oak", "Elm"] if rows[11]["label"] == "Ready" else ["Elm"]
    return {12: choices}
old_options, native.options = native.options, room_options
try:
    f, r, m = job(goal, tick + save)
    check("Save keeps the native choices from before the form reset", choices == ["Elm"] and r["status"] == "unproven"
          and "Room was still empty" in r["say"] and len(m.asked) == 1, r)
    f, r, m = job(goal, tick + put(12, "Oak") + save)
    check("saving the actual native choice still works", f.v.get("room") == "Oak" and r["status"] == "done" and len(m.asked) == 1, r)
finally:
    native.options = old_options

class SharedName(More):
    def rows(s):
        rows = super().rows()
        rows[3].update(role=role, label="Room")
        return rows
Form = SharedName
for role, action in (("CheckBox", "tick"), ("RadioButton", "choose")):
    goal = f"Set note to lunch, {action} Room and set room to Oak and save it."
    f, r, m = job(goal, tick + save)
    check(f"a {role} named Room does not fill in Room", f.v["bins"] and r["status"] == "unproven"
          and "Room was still empty" in r["say"] and len(m.asked) == 1, r)
    f, r, m = job(goal, tick + end, put(12, "Oak") + save)
    check(f"the edit beside a {role} with the same name can still be filled before Save", f.v.get("room") == "Oak"
          and r["status"] == "done" and len(m.asked) == 2 and "it is empty" in m.asked[1], (r, m.asked[1:]))
Form = Plain

pilot.TerpPilot.shortcut = lambda *a: dict(ok=True, ms=1, text="")
keys = '{"do":"key","keys":"ctrl+s"}\n'
f, r, m = job("Write new into the note and save it.", put(5, "new") + keys + done("It is saved.", id=5, value="new"), click(6) + done("It is saved.", shows="Saved: new"))
check("a shortcut that did nothing is not called saved: the button is pressed", f.v["said"] == "Saved: new" and r["status"] == "done" and "nobody knows whether this program saves" in m.asked[1], (f.v, r))
f, r, m = job("Write new into the note and save it.", put(5, "new") + keys + done("It is saved.", id=5, value="new"), done("It is saved.", id=5, value="new"))
check("and he does not hear that it is saved", r["status"] == "unproven" and r["say"] == "I set Note to new. I pressed ctrl+s, but nothing in the window changed, so I cannot tell whether it worked.", r)

class Dead(Form):
    """Save does nothing here. "New note" empties the box. With asks, Save puts a question into the window first, and "Replace" is the answer."""
    asks = opened = False
    def rows(s): return [dict(r, label="New note") if r["label"] == "Up" else r for r in super().rows()] + [dict(role="Button", label="Replace")] * s.opened
    def call(s, what, **k):
        i = int(k["element_token"].split(":")[1]) if what == "click" else None
        if i == 6: s.opened = s.asks
        elif i == 7: s.v.update(note="", said="Note 2 of 2")
        elif i == 12: s.v.update(note="", said="Notes: buy milk"); s.opened = False
        else: return super().call(what, **k)
        return dict(ok=True, ms=1, text="", data={}, image=None)
Plain, Form = Form, Dead; type(native.u).IsWindowVisible = lambda s, h: 1        # else its window counts as closed
end = done("It is saved.", shows="Note 2 of 2"); f, r, m = job("Write buy milk into the note, save it, and start a new note.", put(5, "buy milk") + click(6) + click(7) + end, end)
check("a form that the next press emptied does not say that the one before was saved", r["status"] == "unproven" and r["say"] == "I pressed Save, and nothing shows whether it worked.", r)
Dead.asks = True; end = done("It is saved.", shows="Notes: buy milk"); f, r, m = job("Write buy milk into the note and save it, replace the old one.", put(5, "buy milk") + click(6) + '{"do":"look"}', click(12) + end, end, yes=True)
check("the answer to what the saving asked is part of the saving", r["status"] == "done" and r["say"] == "It is saved.", r)
Form = Plain; del type(native.u).IsWindowVisible

f, r, m = job("Move the budget to the top.", *[click(7) + done("It is first now.", id=8, shows="Budget")] * 2)
check("moved once is not first yet", f.list[0] == "Budget" and r["status"] == "done" and "number 2 of 3" in m.asked[1], (f.list, r, m.asked[2:]))

real, knobs.menu = knobs.menu, lambda window, path, *a: [["File", "Export as", "PNG"]] if path[-1] == "Export as" else []
menu = lambda *path: json.dumps(dict(do="menu", path=path)) + "\n"
two = "Turn on the status bar and export it as a PNG."
f, r, m = job(two, menu("View", "Status bar") + menu("File", "Export as") + done("Exported.", shows="Ready"), done("Exported.", shows="Ready"))
check("a menu that was only opened is told as that, with what was done", r["say"] == "I chose View > Status bar. I only opened File > Export as, and chose nothing in it." and r["status"] == "unproven", r)
f, r, m = job(two, menu("View", "Status bar") + done("Both done.", shows="Ready"), done("Both done.", shows="Ready"))
check("one of two things is told as that", r["say"] == "I chose View > Status bar. That is all I did." and '"export it as a PNG"' in m.asked[1], r)
f, r, m = job("Add the budget to it and send it.", menu("Mail", "Send now") + done("Sent.", shows="Ready"), done("Sent.", shows="Ready"), yes=True)
check("what went out is not questioned like that", len(r["steps"]) == 1 and len(m.asked) == 2 and "says nothing about" not in m.asked[1], (r, m.asked[1:]))
f, r, m = job("Open the File menu.", menu("File", "Export as") + done("It is open.", shows="Ready"), done("It is open.", shows="Ready")); check("unless opening it was all he wanted", "only opened" not in r["say"], r)

f, r, m = job("Tick take out the bins and send it.", menu("Mail", "Send now") + done("Sent.", shows="Ready"), click(3) + menu("Mail", "Send now") + done("Sent.", shows="Ready"), yes=True)
check("after something went out he hears what is missing, and nothing goes out twice", len(m.asked) == 1 and r["status"] == "unproven" and r["say"] == "I chose Mail > Send now. I did nothing with Take out the bins, which is off.", (r, m.asked[1:]))
for goal in ("Go to the view menu and show the status bar.", "Find the status bar and turn it on.", "Turn on the status bar."):
    f, r, m = job(goal, menu("View", "Status bar") + done("It is on.", shows="Ready"), done("It is on.", shows="Ready")); check(f"nothing is missing: {goal}", "all that was done" not in m.asked[-1], m.asked[-1][:200])
f, r, m = job("Pick the budget.", menu("File", "Export as") + click(10) + done("There it is.", id=10, selected=True), done("There it is.", id=10, selected=True)); check("a menu that was only looked into before is no longer the last thing", "only opened" not in r["say"] and all("only opened" not in a for a in m.asked), (r, m.asked[1:]))

class Refuses(Form):
    def call(s, what, **k):
        r = super().call(what, **k)
        if what == "click" and k["element_token"].endswith(":6"): s.v["said"] = "Not saved: a name is missing"
        return r
Plain, Form = Form, Refuses
f, r, m = job("Tick take out the bins and save it.", *[click(6) + done("Saved.", id=6, shows="Save"), done("Saved.", id=6, shows="Save")]); Form = Plain
check("what the window says against it comes first", "Not saved: a name is missing" in m.asked[1] and "Take out the bins" in m.asked[1] and r["status"] == "unproven" and "the window says: Not saved" in r["say"], (r, m.asked[1][:500]))

class Switches:
    """A menu that the program draws itself: its ticks can only be read while it is open. broken: choosing does nothing."""
    def __init__(s, broken=False): s.on, s.broken, s.chosen = {"Check spelling": True, "Check grammar": True}, broken, 0
    def __call__(s, window, path, *a):
        window.ticks, window.had = {n for n, on in s.on.items() if on}, None
        if len(path) == 1: return [["Tools", n] for n in s.on]
        window.had = s.on[path[1]]; s.chosen += 1; s.on[path[1]] ^= not s.broken; return []
one = "Turn off the spelling check but leave the grammar check on."; spell = menu("Tools", "Check spelling")
knobs.menu = m1 = Switches(); f, r, m = job(one, spell + done("Spelling is off.", shows="Off")); check("the tick that is gone is proof enough", r["status"] == "done" and len(m.asked) == 1 and m1.on == {"Check spelling": False, "Check grammar": True}, (r, m1.on))
knobs.menu = m1 = Switches(); f, r, m = job(one, spell + spell + done("Spelling is off.", shows="Off")); check("a switch is not turned back by choosing it twice", m1.chosen == 1 and r["status"] == "done", (m1.chosen, r))
knobs.menu = m1 = Switches(broken=True); f, r, m = job(one, spell + done("Spelling is off.", shows="Off"), *[done("Spelling is off.", shows="Off")] * 3); check("a tick that did not change proves nothing", r["status"] != "done" and "Spelling is off" not in r["say"], r)
knobs.menu = m1 = Switches(); f, r, m = job(one, menu("Tools", "Check grammar") + done(shows="Off"), spell + done("Spelling is off.", shows="Off"))
check("what he wants left on is not touched", m1.on == {"Check spelling": False, "Check grammar": True} and r["status"] == "done" and "left as it is" in m.asked[1], (m1.on, r))
knobs.menu = m1 = Switches(); f, r, m = job("Turn on the grammar check.", menu("Tools", "Check grammar") + done("Grammar is on.", shows="On"), *[done("Grammar is on.", shows="On")] * 3)
check("a switch that is off now is not called on", r["status"] != "done" and r["say"] == "I chose Tools > Check grammar, and in the menu its tick is gone now.", (r, m.asked[1:]))

class Renamed(Switches):
    """Once it is chosen, it has another name."""
    def __call__(s, window, path, *a):
        out = super().__call__(window, path, *a); return [["Tools", "Check nothing"]] if len(path) == 1 and s.chosen else out
knobs.menu = m1 = Renamed(); f, r, m = job(one, spell + done("Spelling is off.", shows="Off"), *[done("Spelling is off.", shows="Off")] * 3); check("an entry that is gone from the menu proves nothing", r["status"] != "done", r)

twice = "Turn off the spelling check and turn on the grammar check."
class Off(Switches):
    def __init__(s): super().__init__(); s.on["Check grammar"] = False
gram = menu("Tools", "Check grammar")
knobs.menu = m1 = Off(); f, r, m = job(twice, spell + gram + done("Both are right.", shows="Off"), spell + done("Both are right.", shows="Off")); check("two switches are both read back", r["status"] == "done" and len(m.asked) == 1 and m1.chosen == 2, (r, m1.on))
knobs.menu = m1 = Off(); f, r, m = job(twice, spell + gram + spell + done("Both are right.", shows="Off")); check("the first of two is not turned back after the second", m1.on == {"Check spelling": False, "Check grammar": True} and r["status"] == "done", (m1.on, r))
knobs.menu = m1 = Switches(); f, r, m = job("Turn on the grammar check.", gram + '{"do":"look"}', gram + done("Grammar is on.", shows="On"), *[done("Grammar is on.", shows="On")] * 3)
check("one that was on already and went off can be put right", m1.on["Check grammar"] and m1.chosen == 2, (m1.on, r))

class Guesses(Switches):
    """It guesses the names of three menus, one after the other."""
    def __call__(s, window, path, *a):
        window.ticks, window.had = set(), None
        there = dict(View=["Turn"], Turn=["Left", "Upside down"], File=["Save a copy as"])[path[-2]]
        if path[-1] not in there: raise ValueError(f"{path[-1].casefold()!r} is not in this menu. There is: {', '.join(there)}")
        s.chosen += 1; return []
knobs.menu = m1 = Guesses(); say = done("Turned and saved.", shows="Ready")
f, r, m = job("Turn it upside down.", menu("View", "Rotate"), menu("View", "Turn", "180"), menu("File", "Save as"), menu("View", "Turn", "Upside down") + say, say); check("three menus that it had to find out about do not end the job", m1.chosen == 1, r)
knobs.menu = m1 = Guesses(); f, r, m = job("Turn it upside down.", *[menu("View", "Rotate")] * 8); check("the same guess again and again does", r["status"] == "unverified" and len(m.asked) == 4, (len(m.asked), r))
knobs.menu = lambda window, path, *a: [["File", "Export as", "PNG"]] if path[-1] == "Export as" else []
tongue.use("de")
f, r, m = job("Exportiere es als PNG.", menu("File", "Export as") + done("Exportiert."), done("Exportiert.")); check("in another language as well", r["say"].startswith("Ich habe nur") and "File > Export as" in r["say"], r)
knobs.menu = real

print(f"{sum(good)} of {len(good)}"); sys.exit(sum(good) != len(good))
