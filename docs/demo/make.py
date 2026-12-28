"""Fills docs/demo/index.html with extracts from the records in results/, so that no number or result on the page is typed by hand.

    python docs/demo/make.py            writes the extracts into the page
    python docs/demo/make.py --check    changes nothing, and ends with 1 if the page does not match the records

What a practice window shows after each step is worked out here by the rules of that window (lab/practice/windows.ps1, lab/order_desk.ps1).
Where a record says what was in the window at the end, the last picture has to be exactly that, or this stops.
"""
import copy, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PAGE = HERE / "index.html"
MARK = re.compile(r'(<script type="application/json" id="records">\n)(.*?)(\n</script>)', re.S)
LIMIT = 400_000
CLAUDE, LOCAL, CALLS, HOME = (f"results/2026-12-23-{n}.json" for n in ("bench-sonnet56-6", "bench-local-qwen38-27b-6", "calls-claude-local-voice-2", "calls-home-2"))
MODELS = {"claude-sonnet-5-6": "Claude Sonnet 5.6", "local-qwen38-27b": "Qwen 3.8 27B, local"}
CARD = "RTX 4090"         # what the local model ran on. The records do not say it, docs/MODELS.md does
FIELD = {"pressed": "", "typed in": "", "chose": "", "changed": "", "ticked": "", "selected in": ""}


def need(ok, why):
    if not ok: sys.exit(f"docs/demo/make.py: {why}")


def place(file): return ROOT / file        # lab/docs_test.py puts its own here: before an export the files lie in two places
def load(file): return json.loads(place(file).read_text("utf-8"))
def row(file, task): return next(r for r in load(file)["results"] if r["task"] == task)


def about(file, task):
    a = load(file)["about"]
    return dict(file=file, task=task, model=MODELS[a["model"]], version=a["version"], date=a["date"], card=CARD if a["model"].startswith("local") else "")


# ---- the practice windows, by their own rules ------------------------------
def person(p): return f"{p['name']}, {p['course']}, {p['day']}, {p['seats']} seat{'s' if p['seats'] > 1 else ''}"
def order(o): return f"{o['customer']} - {o['item']} x{o['qty']} [{o['priority']}]"


class Signup:
    title, blank = "Course Sign-up", dict(name="", course="", day="Monday", seats=1, lunch=False, parking=False, comment="")
    days, keys = ("Monday", "Wednesday", "Friday"), {"Name": "name", "Course": "course", "Seats": "seats"}
    def __init__(self, data): self.people, self.at, self.form, self.status = copy.deepcopy(data["people"]), -1, dict(self.blank), "Ready"
    def do(self, control, value, index):
        if control == "People": self.at, self.form = index, dict(self.people[index])
        elif control == "New sign-up": self.at, self.form, self.status = -1, dict(self.blank), "New sign-up: fill in the form, then Save sign-up"
        elif control in self.keys: self.form[self.keys[control]] = int(value) if control == "Seats" else value
        elif control in self.days: self.form["day"] = control
        elif control == "Vegetarian lunch": self.form["lunch"] = not self.form["lunch"]
        elif control == "Parking space": self.form["parking"] = not self.form["parking"]
        elif control == "Save sign-up":
            if self.at < 0: self.people.append(dict(self.form)); self.at = len(self.people) - 1
            else: self.people[self.at] = dict(self.form)
            self.status = f"Saved: {self.form['name']}"
        else: need(False, f"no rule for {control}")
    def data(self): return dict(people=self.people)
    def view(self): return dict(rows=[person(p) for p in self.people], sel=self.at, form=dict(self.form), status=self.status)


class Contacts:
    title = "Contacts"
    def __init__(self, data): self.people, self.at = data["people"], -1
    def do(self, control, value, index): need(control == "People", f"no rule for {control}"); self.at = index
    def data(self): return dict(people=self.people)
    def view(self): return dict(rows=[p["name"] for p in self.people], sel=self.at, form=dict(self.people[self.at]) if self.at >= 0 else dict(name="", phone="", address=""), status="Ready")


class Delivery:
    title = "Delivery Note"
    def __init__(self, data): self.kept, self.form, self.status = dict(data), {k: v for k, v in data.items() if k != "saved"}, "Ready"
    def do(self, control, value, index):
        if control == "Save note": self.kept, self.status = dict(self.form, saved=self.kept["saved"] + 1), "Delivery note saved"
        else: need(control.lower() in self.form, f"no rule for {control}"); self.form[control.lower()] = value
    def data(self): return self.kept
    def view(self): return dict(rows=[], sel=-1, form=dict(self.form), status=self.status)


class Orders:
    title, blank = "Order Desk", dict(customer="", item="", qty="", priority="", gift=False, notes="")
    def __init__(self, data): self.orders, self.at, self.form, self.status = list(data), -1, dict(self.blank), "Ready"
    def do(self, control, value, index):
        if control == "Orders": self.at, self.form = index, dict(self.orders[index])
        else: need(control == "Delete order", f"no rule for {control}"); del self.orders[self.at]; self.at, self.status = -1, "Deleted"      # its form keeps the old text, as the real one does
    def view(self): return dict(rows=[order(o) for o in self.orders], sel=self.at, form=dict(self.form), status=self.status)


WINDOWS = dict(signup=Signup, contacts=Contacts, delivery=Delivery, orders=Orders)


def as_the_code_says(file, *texts):
    code = place(file).read_text("utf-8")
    for t in texts: need(t in code, f"{file} no longer has {t!r}")


# ---- the test in practice windows ------------------------------------------
def bench(file, task, other):
    r = row(file, task); need(len(r["turns"]) == 1, f"{task} has more than one turn")
    turn, first, last, n = r["turns"][0], r["first_ms"], r["last_ms"], len(r["touched"])
    shows = {k: WINDOWS[k](v) for k, v in r["start"].items()}
    def picture(hot=""): return dict(hot=hot, win={k: w.view() for k, w in shows.items()})
    moves = [s for s in turn["steps"] if s["do"] != "window"]; need(len(moves) == n, f"{task}: {len(moves)} steps and {n} touches")
    where = lambda c: next(k for k in shows if (k == "contacts") == (c == "People")) if len(shows) > 1 else next(iter(shows))
    cues, at = [], 0
    for s in turn["steps"]:
        if s["do"] == "window":             # looking at another window leaves no mark in it. Only when it is the very first step does the app's own clock have a time for it
            t = None if cues else turn["own_first_ms"]; need(cues or t < first, f"{task}: the first look came after the first touch")
            nxt = r["touched"][at]; cues.append(dict(kind="look", t=t, timed=t is not None, bar=f"Switched to {shows[where(re.sub('^' + '|^'.join(FIELD), '', nxt).strip())].title}")); continue
        what = r["touched"][at]; verb = next(v for v in FIELD if what.startswith(v + " ")); control = what[len(verb) + 1:]; win = where(control)
        value, index = s.get("value"), s["id"] if verb == "selected in" else None
        shows[win].do(control, value, index)
        name = shows[win].view()["rows"][index] if index is not None else control
        t = first if at == 0 else last if at == n - 1 else round(first + (last - first) * at / (n - 1))
        cues.append(dict(kind="step", t=t, timed=at in (0, n - 1), bar=f"Set {name} to {value}" if value is not None else f"Clicked {name}", shot=picture(f"{win}.{control}")))
        at += 1
    for k, w in shows.items(): need(w.data() == r["end"][k], f"{task} in {file}: the window worked out here is not the one in the record")
    if r["asked"]:                          # which step it was about is in its words, and when is not in the record
        need(len(r["asked"]) == 1 and r["asked"][0] == "Press " + r["touched"][-1].removeprefix("pressed "), f"{task}: another question than expected")
        before, after = cues[-2]["t"], cues[-1]["t"]; k = len(cues) - 1
        cues.insert(k, dict(kind="asked", t=round((before + after) / 2), timed=False, head=r["asked"][0] + "?", yes="Press it", no="Don't press", item="", needless=r["needless"] > 0))
    # what is different in the end, and what of it nobody asked for: judged by a run of the same job that the test found right
    good = r if r["ok"] else row(other, task); need(good["ok"], f"{task}: no right run to compare with"); need(good["start"] == r["start"], f"{task}: other start")
    diff = []
    for k in shows:
        if "people" in r["start"][k]:
            old, new, want = (x[k]["people"] for x in (r["start"], r["end"], good["end"]))
            for i, p in enumerate(new):
                if i >= len(old): diff.append(dict(row=i, win=k, text=f"New: {person(p)}", bad=p != want[i])); continue
                diff += [dict(row=i, win=k, key=f, text=f"{p['name']}, {f}: {show(old[i][f])} \u2192 {show(p[f])}", bad=p[f] != want[i][f]) for f in p if p[f] != old[i][f]]
        else:
            diff += [dict(win=k, key=f, text=f"{f.capitalize()}: {show(v)}", bad=v != good["end"][k][f]) for f, v in r["end"][k].items() if f != "saved" and v != r["start"][k][f]]
    need(any(d["bad"] for d in diff) != r["ok"], f"{task}: what is marked as wrong does not fit the verdict")
    return dict(about(file, task), spoken=False, goal=turn["goal"], cues=cues, start=dict(hot="", win={k: WINDOWS[k](v).view() for k, v in r["start"].items()}),
                end=turn["own_total_ms"], first=first, last=last, say=turn["say"], ok=r["ok"], verdict=r["verdict"], said_done=r["said_done"], diff=diff)


def show(v): return {True: "yes", False: "no", "": "empty"}.get(v, str(v)) if not isinstance(v, int) or isinstance(v, bool) else str(v)


# ---- the calls, said aloud -------------------------------------------------
def desk():
    """What the Order Desk opens with. The record of the calls does not keep what was in the window, so it is read from the window's own code."""
    found = re.findall(r"@\{customer='(.*?)';item='(.*?)';qty=(\d+);priority='(.*?)';gift=\$false;notes=''\}", place("lab/order_desk.ps1").read_text("utf-8"))
    return [dict(customer=c, item=i, qty=q, priority=p, gift=False, notes="") for c, i, q, p in found]


def call(file, task):
    r = row(file, task); t, words = r["trace"][0], [w.split(": ", 1) for w in r["words"]]
    said = {k: [v for kind, v in words if kind == k] for k in ("heard", "hold", "said", "result")}
    question = next(x for x in said["said"] if x.startswith(said["hold"][0] + ": ")); item = question.removeprefix(said["hold"][0] + ": ").removesuffix(". Should I?")
    w = Orders(desk()); index = next(i for i, o in enumerate(w.orders) if order(o) == item); yes = t["status"] == "done"
    need(said["heard"][0].rstrip(".") == t["goal"].rstrip(".") and r["ok"], f"call {task}: not as expected")
    start = dict(hot="", win=dict(orders=w.view())); w.do("Orders", None, index); held = dict(hot="orders.Orders", win=dict(orders=w.view()))
    # the calls keep no list of steps: only when the first press was. In this window an order has to be selected before it can be deleted
    cues = [dict(kind="pass", t=t["passed_on"], timed=True, bar=""), dict(kind="step", t=t["acted"], timed=True, bar=f"Clicked {item}", shot=held),
            dict(kind="ask", t=None, head=said["hold"][0] + "?", item=item, yes="Delete", no="Keep", said=question),          # the two buttons: own() in src/effects.py
            dict(kind="answer", t=t["last_word"], timed=True, yes=yes)]
    if yes:
        w.do("Delete order", None, None); need(len(w.orders) == len(desk()) - 1, "call yes: nothing was deleted")
        cues.append(dict(kind="step", t=round((t["last_word"] + t["finished"]) / 2), timed=False, bar="Clicked Delete order", shot=dict(hot="orders.Delete order", win=dict(orders=w.view()))))
    answer = next(x for x in reversed(said["result"]))
    return dict(about(file, task), spoken=True, goal=t["goal"], start=start, cues=cues, end=t["finished"], first=t["acted"], last=None, say=answer, ok=r["ok"], verdict=t["status"], said_done=False,
                diff=[dict(win="orders", text=f"{'Gone' if yes else 'Still there'}: {item}", bad=False)])


def build():
    as_the_code_says("lab/practice/windows.ps1", "'Course Sign-up'", "'Contacts'", "'Delivery Note'", "'New sign-up: fill in the form, then Save sign-up'", '"Saved: $($p.name)"', "'Delivery note saved'")
    as_the_code_says("lab/order_desk.ps1", "'Order Desk'", "$status.Text='Deleted'")
    need(f"Qwen 3.8 27B on an {CARD}" in place("docs/MODELS.md").read_text("utf-8"), f"docs/MODELS.md no longer says that the local model ran on an {CARD}")
    pair = lambda task, first=CLAUDE: [bench(f, task, LOCAL if f == CLAUDE else CLAUDE) for f in ((CLAUDE, LOCAL) if first == CLAUDE else (LOCAL, CLAUDE))]
    return dict(jobs=[dict(id="form", runs=pair("new record")), dict(id="yes", runs=[dict(call(f, "yes"), no=call(f, "no")) for f in (CALLS, HOME)]), dict(id="two", runs=pair("copy over")), dict(id="wrong", runs=pair("change a record", LOCAL))])


def filled(page):
    """The page with what the records say today."""
    found = MARK.search(page); need(found, "index.html has no place for the records")
    text = json.dumps(build(), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/").replace('{"id"', '\n{"id"')
    return page[:found.start(2)] + text + page[found.end(2):]


def check(page):
    need(filled(page) == page, "index.html does not match the records. Run: python docs/demo/make.py")
    need(len(page.encode()) < LIMIT, "index.html is too big")


def main():
    page = PAGE.read_text("utf-8")
    if "--check" in sys.argv[1:]:
        check(page); return print("docs/demo/index.html matches the records")
    page = filled(page)
    with PAGE.open("w", encoding="utf-8", newline="\n") as f: f.write(page)
    print(f"docs/demo/index.html filled, {PAGE.stat().st_size} bytes")


if __name__ == "__main__": main()
