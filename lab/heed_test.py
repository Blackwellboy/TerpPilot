"""Does it notice that something else was put in than he said, and is it quiet when the model is right? See heed.py.

    python lab/heed_test.py                             with a stand-in for the window
    python lab/aside.py lab/heed_test.py windows        the same in the practice windows of lab/bench.py, with the steps that Qwen at home really wrote
"""
import sys
import time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(HERE), str(HERE / "practice")]; sys.stdout.reconfigure(encoding="utf-8")
import heed, proof
good = []


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else str(seen)[:900], flush=True)


# ---- the sign-up form, as far as it matters ------------------------------------------------
PEOPLE = dict(tom=("Tom Becker, Pottery, Wednesday, 1 seat", "Pottery", "1", "Wednesday", False, False), lena=("Lena Fischer, Watercolour, Friday, 2 seats", "Watercolour", "2", "Friday", True, False),
              ada=("Ada Nowak, Life drawing, Friday, 1 seat", "Life drawing", "1", "Friday", False, True))
DAYS, COURSES = ["Monday", "Wednesday", "Friday"], ["Bookbinding", "Life drawing", "Photography", "Pottery", "Watercolour"]


class Form:
    """A window in which rows fill in the form. Like a real one it is only told anew when it is read."""
    def __init__(self, page=False, days=DAYS, courses=COURSES, people=PEOPLE):
        self.at, self.blind, self.old, self.text, self.options, self.people, self.days = dict(window_id=7), False, False, "", {}, people, days
        rows = [dict(role="ListItem", label=p[0], selected=False) for p in people.values()] + [dict(role="Edit", label="Name", value=""), dict(role="ComboBox", label="Course", value=""), dict(role="Edit", label="Seats", value="1"), dict(role="Group", label="Day")]
        rows += [dict(role="RadioButton", label=d, selected=d == days[0]) for d in days] + [dict(role="CheckBox", label="Vegetarian lunch", selected=False), dict(role="CheckBox", label="Parking space", selected=False), dict(role="Edit", label="Comment", value=""), dict(role="Button", label="Save sign-up"), dict(role="Button", label="Cancel")]
        self.real = {i: r for i, r in enumerate(rows)}; self.options = {self.id("Course"): courses}
        if page: self.tap = None
        self.read()
    def id(self, name): return next(i for i, r in self.real.items() if r["label"] == name or r["role"] == "ListItem" and r["label"].startswith(name))
    def read(self): self.rows, self.old = {i: dict(r) for i, r in self.real.items()}, False; self.text = "\n".join(f"{r['label']}\n{r.get('value') or ''}" for r in self.rows.values()); return self
    recent = read
    def does(self, step):
        r = self.real[step["id"]]
        if step["do"] == "set": r["value"] = step["value"]; self.rows[step["id"]]["value"] = step["value"]
        elif r["role"] == "CheckBox": r["selected"] = not r["selected"]
        elif r["role"] in ("RadioButton", "ListItem"):
            for x in self.real.values():
                if x["role"] == r["role"]: x["selected"] = x is r
        if r["role"] == "ListItem":
            _, course, seats, day, lunch, parking = next(p for p in self.people.values() if p[0] == r["label"])
            for name, value in (("Course", course), ("Seats", seats)): self.real[self.id(name)]["value"] = value
            for d in self.days: self.real[self.id(d)]["selected"] = d == day
            self.real[self.id("Vegetarian lunch")]["selected"], self.real[self.id("Parking space")]["selected"] = lunch, parking
        self.old = self.old or step["do"] != "set"


def job(goal, *steps, talk=(), window=None, told="", end=True):
    """These steps, as the planner does them. "Tom" and "Friday" are pressed, ("Seats", "2") is put in. Gives what was held against them, all in one."""
    w, f, h, out = window or Form(), proof.Form(), heed.Heed(talk), []
    for s in steps:
        s = dict(do="set", id=w.id(s[0]), value=s[1]) if isinstance(s, tuple) else dict(do="click", id=w.id(s)); r = w.rows[s["id"]]; meant = r["role"], r["label"]
        if r["role"] == "Edit": r["value"] = w.real[s["id"]]["value"]            # knobs.own() asks a box itself
        if f.before(s, w, meant): out.append("FORM")
        if why := h.before(s, w, meant, f, goal, told): out.append(why)
        w.does(s); f.after(s); h.after()
    if end and (why := h.ending(w, goal)): out.append(why)
    return " | ".join(out)


SAVE, MON = "Save sign-up", "Tom's coming on Monday now, and he needs a parking space."
# ---- what Qwen did ---------
why = job(MON, "Tom", "Friday", "Parking space", SAVE); check("Friday instead of Monday is told before it is saved", '"Save sign-up" was not pressed yet: the goal says "Monday", but "Friday" is chosen.' in why and "|" not in why, why)
why = job(MON, "Tom", ("Seats", "2"), "Monday", "Parking space", SAVE); check("seats that nobody spoke of", 'nothing in the goal is about this: "Seats" was changed from "1" to "2"' in why, why)
why = job(MON, "Tom", "Parking space", SAVE); check("the day was forgotten", 'the goal says "Monday", but "Wednesday" is still chosen' in why, why)
why = job(MON, "Ada", "Monday", "Parking space", SAVE); check("the wrong person", 'the goal says "Tom Becker", but the row "Ada Nowak' in why, why)
w = Form(page=True); why = job("Put her on Monday.", "Friday", SAVE, window=w); check("a page as well", '"Monday"' in why, why)
# ---- and more of the kind ---------
WRONG = [("Move Tom to photography.", ["Tom", ("Course", "Pottery"), ("Course", "Bookbinding"), SAVE], '"Photography"'), ("Tom's coming on Monday, not on Friday.", ["Tom", "Friday", SAVE], 'says "Monday", but "Friday"'),
         ("Tom takes four seats.", ["Tom", ("Seats", "5"), SAVE], 'says 4, but "5"'), ("Tom takes three seats.", ["Tom", ("Seats", "2"), SAVE], 'says 3, but "2"'),
         ("Delete Lena Fischer.", ["Tom", SAVE], '"Lena Fischer", but the row "Tom Becker'), ("Tom wants a vegetarian lunch.", ["Tom", "Vegetarian lunch", "Parking space", SAVE], '"Parking space" was ticked'),
         ("Tom's coming on Monday with three.", ["Tom", ("Seats", "5"), "Monday", SAVE], 'says 3, but "5"')]        # the window shows the 5 by then, because the model put it there
for goal, steps, has in WRONG: why = job(goal, *steps); check(f"wrong: {goal}", has in why and "|" not in why, why or "quiet")
why = job("Book thirty seats, thirty seats please.", ("Seats", "3"), SAVE); check("three is only a part of thirty", 'says 30, but "3"' in why, why)
why = job("Book three seats.", ("Seats", "3"), ("Seats", "5"), SAVE); check("what stands there last counts", 'says 3, but "5"' in why, why)
why = job("Book three seats.", ("Seats", "5"), ("Seats", "3"), SAVE); check("the number was put right", not why, why)
why = job("Book three seats.", ("Seats", "3"), ("Comment", "3"), ("Comment", ""), ("Name", "Tom 77"), SAVE); check("cleared in one box, it still stands in the other", not why, why)
for course in ("O\u2019Malley", "Four Seasons"):
    w = Form(courses=[course, "Drawing"]); why = job(f"Choose {course}.", ("Course", "Drawing"), SAVE, window=w); check(f"a name that starts like {course}", f'says "{course}"' in why, why)
    w = Form(courses=["Drawing", course]); why = job(f"Choose {course}.", ("Course", course), SAVE, window=w); check(f"{course} is right", not why, why)
# ---- quiet when it is right ---------
RIGHT = [(MON, ["Tom", "Monday", "Parking space", SAVE]), ("Tom comes the day after Tuesday.", ["Tom", "Friday", "Wednesday", SAVE]), ("Tom can't come on Monday any more, take the last day.", ["Tom", "Friday", SAVE]), ("Tom wants the same course as Lena.", ["Tom", ("Course", "Watercolour"), SAVE]),
         ("Tom möchte jetzt am Montag kommen und braucht einen Parkplatz.", ["Tom", "Monday", "Parking space", SAVE]), ("Tom viene el lunes con tres personas.", ["Tom", "Monday", ("Seats", "3"), SAVE]), ("Tom kommt mit drei Leuten.", ["Tom", ("Seats", "4"), SAVE]),
         ("Tom's coming on Monday and he doesn't eat meat.", ["Tom", "Monday", "Vegetarian lunch", SAVE]), ("Tom is bringing his wife on Monday.", ["Tom", "Monday", ("Seats", "2"), SAVE]), ("Tom comes on Monday by car.", ["Tom", "Monday", "Parking space", SAVE]),
         ("Give Lena one more seat.", ["Lena", ("Seats", "3"), SAVE]), ("Tom needs twice as many seats as Lena.", ["Tom", ("Seats", "4"), SAVE]), ("Tom has moved from pottery to the photo course.", ["Tom", ("Course", "Photography"), SAVE]),
         ("Three friends of Tom want seats too.", ["Tom", ("Seats", "4"), SAVE]), ("Tom takes four seats and Ada takes three.", ["Tom", ("Seats", "4"), SAVE, "Ada", ("Seats", "3"), SAVE]),
         ("Ada takes three seats and Tom comes on Monday.", ["Ada", ("Seats", "3"), "Vegetarian lunch", "Vegetarian lunch", SAVE, "Tom", "Monday", SAVE]), ("Not on Wednesday but on Friday, please.", ["Tom", "Friday", SAVE]),
         ("Tom's coming on Monday now.", ["Tom", ("Seats", "1"), "Monday", SAVE]), ("Put Tom in the course where they make cups.", ["Tom", ("Course", "Bookbinding"), ("Course", "Pottery"), SAVE]), ("Tom may come on Friday.", ["Tom", "Friday", SAVE]),
         ("Make it the cheapest course for Tom.", ["Tom", ("Course", "Bookbinding"), SAVE]), ("Tom's number of seats is two, he said, and his lunch is without meat.", ["Tom", ("Seats", "2"), "Vegetarian lunch", SAVE]), ("Tom kommt mit drei Leuten, Telefon 4471.", ["Tom", ("Seats", "3"), SAVE]), ("Two seats for Tom and one for his wife.", ["Tom", ("Seats", "3"), SAVE]), ("Do that.", ["Tom", "Friday", SAVE]),
         ("The price for Tom is four eighty.", ["Tom", ("Comment", "4.80"), SAVE]), ("The price for Tom is four eighty now.", ["Tom", ("Comment", "4,8"), SAVE]), ("Tom was born in 1995, put that in the comment.", ["Tom", ("Comment", "95"), SAVE]), ("The price for Tom is 1.5 million now.", ["Tom", ("Comment", "1500000"), SAVE]),
         ("The room for Tom is four eighty.", ["Tom", ("Comment", "480"), SAVE]), ("Tom's phone is 0171 4470.", ["Tom", ("Comment", "01714470"), SAVE]), ("Put in the code 482 for Tom.", [("Name", "4"), ("Seats", "8"), ("Comment", "2"), SAVE]),
         ("Move it to three.", ["Tom", ("Comment", "15:00"), SAVE]), ("Move it to 5pm.", ["Tom", ("Comment", "18:00"), SAVE]), ("Tom wants the 4K course.", ["Tom", ("Comment", "3840"), SAVE]), ("Me, Tom and the baby at eight.", ["Tom", ("Seats", "3"), SAVE]),
         ("Monday is too early for Tom.", ["Tom", "Friday", SAVE]), ("Tell my sister that Tom is coming.", ["Ada", ("Comment", "Tom is coming"), SAVE])]
for goal, steps in RIGHT: why = job(goal, *steps); check(f"right: {goal}", not why, why)


def boxes(*names, options=()):
    """A form of nothing but these boxes. options: they are lists, with these in them."""
    w = Form(people={}, days=[]); w.real = dict(enumerate([*(dict(role="ComboBox" if options else "Edit", label=x, value="") for x in names), dict(role="Button", label=SAVE)])); w.options = {i: options for i in range(len(names)) if options}; return w.read()


# The same number in another unit, a year in two digits, a code in single boxes: right as well
for goal, *steps in (("The parcel is 2000 grams.", ("Weight (kg)", "2")), ("The bottle has 500 ml.", ("Litres", "0.5")), ("Set the opacity to 50%.", ("Opacity", "0.5")), ("The budget is 500,000.", ("Budget", "500k")), ("Use the 500,000 budget.", ("Budget in thousands", "500")),
                     ("The card expires in February 2027.", ("Month", "02"), ("Year", "27")), ("The card expires in March 2027.", ("Month", "03"), ("Year", "27")), ("The card expires in March 2027.", ("Expiry", "03/27")),
                     ("The code is 42.", ("Digit 1", "4"), ("Digit 2", "2")), ("The code is 48 21.", ("Digit 1", "4"), ("Digit 2", "8"), ("Digit 3", "2"), ("Digit 4", "1")), ("Use the 4821 PIN.", ("PIN 4", "1"), ("PIN 3", "2"), ("PIN 2", "8"), ("PIN 1", "4")),
                     ("Set up thirty seats in ten rows.", ("Seats per row", "3"), ("Rows", "10")), ("Move it to three.", ("Hour", "3"), ("Hour", "15")), ("He is five feet tall.", ("Height (cm)", "5"), ("Height (cm)", "152"))):
    why = job(goal, *steps, SAVE, window=boxes(*dict.fromkeys(x for x, _ in steps))); check(f"right: {goal} {steps}", not why, why)
why = job("The table for my family is at ten.", ("People", "Four"), SAVE, window=boxes("People", options=["Two", "Four", "Ten"])); check("ten o'clock is not ten people", not why, why)
for goal, name, value, has in (("Book thirty seats.", "Seats", "300", 'says 30, but "300"'), ("Order 150 chairs, please, and one table.", "Chairs", "50", 'says 150, but "50"'), ("It is for twenty people.", "Number of people", "2", 'says 20, but "2"')):
    why = job(goal, (name, value), SAVE, window=boxes(name)); check(f"wrong: {goal} {value}", has in why, why or "quiet")
why = job("My mum in Graz is ill, get me a ticket from Linz.", ("Course", "Linz"), SAVE, window=Form(courses=["Graz", "Linz", "Vienna"])); check("\"from\" can also be a place to start", not why, why)
for said in ("Fill it in for Tom.", "Fill in the form for Tom.", "Please fill out this sign-up form for Tom", "fill the rest in for Tom", "Complete the form for Tom."): why = job(said, "Tom", ("Seats", "2"), "Parking space", SAVE); check(f"the whole form is his wish: {said}", not why, why)
for said in ("Fill in the name for Tom.", "Fill it with lunch for Tom?", "Tom needs a parking space."): why = job(said, "Tom", ("Seats", "2"), ("Name", "Tom"), "Vegetarian lunch", "Parking space", SAVE); check(f"one field is: {said}", '"Seats" was changed' in why, why)
w = Form(); w.real[w.id("Comment")]["is_password"] = True; w.read(); why = job("Tom takes four seats, please.", ("Comment", "secret 77"), SAVE, window=w); check("a password is never repeated", not why, why)
why = job("Yes.", "Tom", "Friday", ("Seats", "2"), SAVE, talk=["user: Change Tom's booking.", "assistant: Shall I put him on Friday with 2 seats?"]); check("what was said before counts", not why, why)
why = job("Set Tom's seats to 3 and use my usual number for the comment.", "Tom", ("Comment", "4471"), told="Goal\nHe told you: his usual number is 4471"); check("a number out of his notes", not why, why)
why = job(MON, "Tom", "Friday", SAVE, "Friday", SAVE); check("it is said once, and then it is the model's own business", why.count("the goal says") == 1, why)
why = job(MON, "Tom", "Friday", "Cancel", end=False); check("cancel is not held up", not why, why)
days = [f"{d} {m}" for m in ("May", "June") for d in range(1, 31)]; w = Form(courses=[f"City {i}" for i in range(290)] + days)
begun = time.perf_counter(); n = 200
for _ in range(n): h = heed.Heed(); h.hear(MON); h.other("City 4", w.options[w.id("Course")])
check("a list of 350 options costs far less than 2 ms", (ms := 1000 * (time.perf_counter() - begun) / n) < 1.5, ms)
w = Form(people={i: (f"Person{i} Berg, Pottery, 1 seat", "Pottery", "1", "Friday", False, False) for i in range(1500)}); f = proof.Form(); spent = []
for _ in range(5):
    h = heed.Heed(); h.before(dict(do="click", id=3), w, ("ListItem", w.rows[3]["label"]), f, MON); h.after(); begun = time.perf_counter(); h.before(dict(do="click", id=w.id(SAVE)), w, ("Button", SAVE), f, MON); spent.append(1000 * (time.perf_counter() - begun))
check("a list of 1,500 rows as well, when the wrong one is selected", sorted(spent)[2] < 6, spent)

# A match at the very end still counts. A second distinct match makes the
# intended row ambiguous, while duplicates and later columns do not.
h = heed.Heed()
h.hear(MON)
h.row = "Ada Nowak"
for i, label in enumerate((", Tom Smith", " ;Tom Smith", " (Tom Smith)", " | Tom Smith")):
    w.rows[i]["label"] = label
check("a later column cannot name a person", not h.wrong_row(w))
w.rows[1499]["label"] = "Tom Becker, Pottery"
w.rows[1498]["label"] = "  Tom Becker | Friday"
check("the same first cell is one candidate", "Tom Becker" in h.wrong_row(w))
w.rows[1497]["label"] = "Tom Smith; painting"
check("two different Toms do not pick one for him", not h.wrong_row(w))
h.rows = ["Tom Smith, earlier"]
check("a row already visited does not compete", "Tom Becker" in h.wrong_row(w))


# ---- the whole planner in the practice windows, with a brain that writes given steps ------
def windows():
    import bench, desk, tasks
    who, task = bench.Planner(dict(name="Qwen", model=""), None), next(t for t in tasks.TASKS if t["name"] == "change a record"); who.careless = False
    first = 'click <Tom Becker>\n{}click <Parking space>\nclick <Save sign-up>\ndone shows "Tom Becker, Pottery, Monday" "Done."'
    CASES = [("Friday instead of Monday", first.format("click <Friday>\n"), 'click <Monday>\nclick <Save sign-up>\ndone shows "Tom Becker, Pottery, Monday" "Done."', 'the goal says "Monday", but "Friday" is chosen', "right"),
             ("two seats", first.format('set <Seats> "2"\nclick <Monday>\n'), 'set <Seats> "1"\nclick <Save sign-up>\ndone shows "Tom Becker, Pottery, Monday, 1" "Done."', '"Seats" was changed from "1" to "2"', "right"),
             ("the day forgotten", first.format(""), 'click <Monday>\nclick <Save sign-up>\ndone shows "Tom Becker, Pottery, Monday" "Done."', '"Wednesday" is still chosen', "right"),
             ("a model that means it is not held up", first.format("click <Friday>\n"), 'click <Save sign-up>\ndone shows "Tom Becker, Pottery, Friday" "Done."', 'the goal says "Monday"', "wrong"),
             ("all right from the start", first.format("click <Monday>\n"), 'fail "This answer is one too many."', "", "right")]
    try:
        for name, one, two, has, verdict in CASES:
            answers = [one, two]; who.make = lambda _: bench.Script(answers)
            r = bench.play(task, who, desk.SCRATCH); t = r["turns"][0]; told = " | ".join(t.get("trouble", []))
            check(f"practice window: {name}", r["verdict"] == verdict and (has in told and told.count("the goal") == 1 if has else not told) and t["end"] == "done" and t["repairs"] == 0 and not r["asked"], (r["verdict"], t["end"], t["say"], t.get("steps"), told, t["repairs"]))
    finally: who.close()


if "windows" in sys.argv: windows()
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
