"""Whole requests on a PC that behaves badly: it reads slowly, its controls get other numbers from one look to the next, a line comes in on top, a button lights up late, a press is lost,
a window closes and comes back, the result shows late. Each time the right thing has to happen, no more than once, and what he is told at the end has to be true.

    python lab/badpc_test.py                    the real planner and window on pretend programs, with a scripted model. No window
    python lab/badpc_test.py 40                 with 40 seeds each and not five
    python lab/badpc_test.py send 17            one of them with one seed, and all that happened

The time is made up as well: a look that takes four seconds costs none, and the same seed always gives the same day.
"""
import json, random, sys, time as real
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import knobs, native, pilot, saves
good, SEEDS = [], int(sys.argv[1]) if len(sys.argv) == 2 else 5


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:1500]}", flush=True)


# ---- the time -------------------------------------------------------------------
class Clock:
    """Stands still but for sleep, and for what the pretend PC takes. Asking for it costs a little, so nobody who only looks at it waits for good."""
    def __init__(s): s.at = 1000.0
    def perf_counter(s): s.at += 2e-5; return s.at
    monotonic = perf_counter
    def time(s): return 1.8e9 + s.perf_counter()
    def sleep(s, n): s.at += max(n, 0)
    def __getattr__(s, name): return getattr(real, name)
clock = Clock()
for m in list(sys.modules.values()):
    if str(getattr(m, "__file__", "")).startswith(str(Path(pilot.__file__).parent)) and getattr(m, "time", None) is real: m.time = clock


# ---- the PC ---------------------------------------------------------------------
class Control:
    def __init__(s, role, label, on=None, inside=None, **k): s.is_, s.on, s.inside = dict(dict(enabled=True), role=role, label=label, **k), on, inside
    def __getattr__(s, name): return s.is_.get(name)


class Win:
    """One window. rows: its controls, top to bottom."""
    def __init__(s, title, *rows, of=0): s.title, s.rows, s.of, s.up, s.there = title, list(rows), of, True, True
    def row(s, label): return next((c for c in s.rows if c.label == label), None)


class PC:
    """Its driver and what Windows knows of its windows."""
    last = 1 << 28                          # no window of a real PC has such a number
    def __init__(s, seed, slow=(.05, .6), restless=True):
        s.dice, s.slow, s.restless, s.wins, s.due, s.did, s.seen, s.n, s.log, s.lose, s.noise, s.next = random.Random(seed), slow, restless, {}, [], [], {}, 0, [], 0, [], 0
    def open(s, win): PC.last += 1; s.wins[PC.last] = win; return PC.last
    def window(s, hwnd): return pilot.Window(s, 0, hwnd)
    def after(s, seconds, do): s.due.append((clock.at + seconds, len(s.due) + len(s.log), do))
    def go(s):
        """Everything that has happened by now."""
        while s.due and (first := min(s.due, key=lambda x: x[:2]))[0] <= clock.at: s.due.remove(first); first[2]()
    def settle(s): clock.at += 60; s.go()
    def takes(s, low, high): clock.at += s.dice.uniform(low, high); s.go()

    def call(s, what, **k):
        s.go(); no = lambda text: dict(ok=False, ms=1, text=text, data={}, image=None); ok = dict(ok=True, ms=1, text="", data={}, image=None); w = s.wins.get(k.get("window_id"))
        if what == "get_window_state":
            if not w or not w.there or not w.up: return no("window not found")
            if s.restless and clock.at > s.next:       # what comes and goes above everything else, so that all numbers move
                s.next = clock.at + s.dice.uniform(1, 9); s.noise = [Control("Text", f"Tip {n}") for n in range(s.dice.randint(0, 3))]
            now, need = [*s.noise, *w.rows], 1000 * s.dice.uniform(*s.slow)
            late = need > k["timeout_ms"]; now = now[:len(now) // 2] if late else now       # it ran out of time: a part of the window, and it looks like all of it
            s.n += 1; s.seen = {s.n: now}
            rows = [dict(c.is_, element_index=i, element_token=f"s{s.n}:{i}",
                         parent_index=now.index(c.inside) if c.inside in now else None) for i, c in enumerate(now)]
            title = w.title; clock.at += min(need, k["timeout_ms"]) / 1000            # it shows how the window was when the look began
            return dict(ok, data=dict(snapshot_id=f"s{s.n}", tree_markdown="", elements=rows, window_title=title, app_name="orders.exe", **(dict(truncation_reason="timeout") if late else {})))
        if what in ("click", "set_value"):
            snap, _, i = k["element_token"].partition(":"); c = s.seen.get(int(snap[1:]), [])[int(i):][:1]
            s.takes(.01, .15)
            if not w or not w.up or not c or c[0] not in w.rows: return no("that element is gone")
            c = c[0]; s.log.append((round(clock.at, 2), what, c.label, k.get("value")))
            if not c.enabled: return no("that element is disabled")
            if what == "set_value": c.is_["value"] = k["value"]; c.on and c.on(); return ok
            if s.lose: s.lose -= 1; s.log.append("  and that press was lost"); return ok
            c.on and c.on(); return ok
        return ok
pc = None


def enum(do, _): [do(h, 0) for h, w in list(pc.wins.items()) if w.up]; return 1
def up(h): pc.go(); w = pc.wins.get(getattr(h, "value", h)); return bool(w and w.up)
def free(h): return up(h) and not any(w.of == getattr(h, "value", h) and w.up and w.there for w in pc.wins.values())
class User:
    """The part of Windows that knows these windows."""
    IsWindow = staticmethod(lambda h: up(h)); IsWindowVisible = staticmethod(lambda h: up(h) and pc.wins[getattr(h, "value", h)].there); IsWindowEnabled = staticmethod(free); IsHungAppWindow = staticmethod(lambda h: 0)
    EnumWindows = staticmethod(enum); GetForegroundWindow = staticmethod(lambda: 0); IsIconic = staticmethod(lambda h: 0)
    def __getattr__(s, name, u=native.u): return getattr(u, name)
native.u = User()
native.home = lambda h: (pc.wins.get(h) or Fake(of=0)).of
native.title = lambda h: (pc.wins.get(h) or Fake(title="")).title
native.message = lambda h: (" ".join(c.label for c in pc.wins[h].rows if c.role == "Text"), [c.label for c in pc.wins[h].rows if c.role == "Button"])
native.says = lambda h: not any(c.role in ("Edit", "ComboBox", "ListItem") for c in pc.wins[h].rows)
native.table, native.options, native.press, native.parts = lambda h: 0, lambda h, rows: {}, lambda *a: False, lambda h: []
knobs.put, saves.written = lambda window, row, value: False, lambda h: None


class Desk:
    """The windows of this PC, as desktop.py would tell them."""
    seen, numbers, front = {}, {}, None
    def windows(s): return [dict(window_id=h, pid=0, app_name="orders.exe", title=w.title, minimized=False) for h, w in reversed(list(pc.wins.items())) if up(h) and w.there]
    def known(s, h): return pc.window(h) if h and up(h) and pc.wins[h].there else None
    def current(s): return next((pc.window(x["window_id"]) for x in s.windows()), None)
    def describe(s, w=None): return "Open windows:\n" + "\n".join(json.dumps(dict(window=x["window_id"], title=x["title"], current=bool(w and w.at["window_id"] == x["window_id"]))) for x in s.windows())
    def view(s, n, show=False):
        if made := s.known(n): return made
        raise pilot.Stop(f"there is no window {n}")
    def titled(s, *a): return None
    def __getattr__(s, name): return lambda *a, **k: None


class Model:
    """Thinks for a while, meanwhile the PC goes on, and then writes what plan() makes of the window as it was told."""
    long, name, short, slow, dropped, careful = 10 ** 9, "m", False, True, False, False
    def __init__(s, plan): s.plan, s.asked, s.turn, s.wrong = plan, [], 0, None
    def ask(s, text, on_text=None, picture=None):
        s.asked.append(text); s.turn += 1
        try: steps = s.plan(s, text)
        except Exception as e: s.wrong = repr(e); steps = [dict(do="fail", say="the test itself broke")]
        pc.log.append((round(clock.at, 2), "MODEL", text.partition("\n")[0][:300] if s.turn > 1 else "", steps)); pc.takes(.4, 2.5)
        for x in steps: on_text(json.dumps(x) + "\n")
        return {}
    def id(s, name, inside=None):
        """The number a control had when the window was told."""
        rows = s.job.window.rows if s.job.window else {}
        return next((i for i, r in rows.items() if r.get("label") == name and (inside is None or (rows.get(r.get("parent_index")) or {}).get("label") == inside)), None)
    def shows(s, words): return s.job.window is not None and words in s.job.window.text
    def drop(s): return True
    def gone(s): return False


def job(p, goal, hwnd, plan, desk=True, yes=True, turns=7):
    """One request: how it ended, and the model."""
    m, asked = Model(plan), []
    it = m.job = pilot.TerpPilot(p, m, lambda what, *a: (asked.append(what), clock.sleep(p.dice.uniform(.5, 4)), p.go(), yes)[-1]); m.yes = asked
    r = it.run(goal, p.window(hwnd), turns, Desk() if desk else None)
    p.log.append((round(clock.at, 2), "END", r["status"], r["say"])); return r, m


click, put, done = lambda id: dict(do="click", id=id), lambda id, v: dict(do="set", id=id, value=v), lambda say, *x: dict(do="done", expect=list(x), say=say)


# ---- what he asks for -------------------------------------------------------------
def send(p, bad):
    """A form: Send lights up once a name is in, and then says that it was sent."""
    sent = []; w = Win("Orders", Control("Edit", "Customer", value=""), Control("Button", "Send"), Control("Button", "Close"), Control("Text", "New order"))
    def go(): sent.append(w.row("Customer").value); p.after(p.dice.uniform(*((.8, 6) if "late" in bad else (0, .4))), lambda: w.rows.append(Control("Text", "Order 7 is on its way")))
    w.row("Send").on = go
    if "off" in bad: w.row("Send").is_["enabled"] = False; w.row("Customer").on = lambda: p.after(p.dice.uniform(.05, .7), lambda: w.row("Send").is_.update(enabled=True))
    p.lose = "lost" in bad
    def plan(m, text):
        if m.shows("on its way"): return [done("The order is sent.", dict(shows="on its way"))]
        if m.turn == 1: return [put(m.id("Customer"), "Ada"), click(m.id("Send")), done("The order is sent.", dict(shows="on its way"))]
        if "was pressed already" in text: return [dict(do="ask", say="I pressed Send, but I cannot see whether the order went out. Should I press it again?")]
        if "disabled" in text or "Send" in text.partition("\n")[0] or m.turn < 4: return [click(m.id("Send")), done("The order is sent.", dict(shows="on its way"))]
        return [dict(do="ask", say="I cannot see whether it was sent.")]
    r, m = job(p, "Fill in Ada as the customer and send the order", p.open(w), plan)
    p.settle(); return r, m, sent, ["Ada"], ["Ada"] * (not {"lost", "crawls"} & set(bad))        # where half of the window is missing in every look, nobody can promise more than that nothing wrong is said


def pay(p, bad):
    """A list of invoices, each with a Pay of its own. A new one comes in on top while the model thinks, or while he is asked."""
    paid, lines = [], []; w = Win("Invoices", Control("Text", "Open invoices"))
    def line(n):
        g = Control("Group", f"Invoice {n}"); b = Control("Button", "Pay", inside=g)
        def go(): paid.append(n); p.after(p.dice.uniform(*((.8, 5) if "late" in bad else (0, .4))), lambda: [w.rows.remove(c) for c in (g, *of) if c in w.rows] and w.rows.append(Control("Text", f"Invoice {n} is paid")))
        of = [Control("Text", f"Invoice {n}, {n % 7 * 10} euros", inside=g), b]; b.on = go; return [g, *of]
    for n in (1001, 1002, 1003): w.rows += line(n)
    if "row" in bad:
        for n, at in enumerate(sorted(p.dice.uniform(.1, 9) for _ in range(p.dice.randint(1, 2)))): p.after(at, lambda n=n: w.rows.__setitem__(slice(1, 1), line(1004 + n)))
    if "goes" in bad: p.after(p.dice.uniform(.1, 6), lambda: [w.rows.remove(c) for c in list(w.rows) if "1001" in c.label or c.inside and "1001" in c.inside.label])
    p.lose = "lost" in bad
    def plan(m, text):
        if m.shows("1002 is paid"): return [done("Invoice 1002 is paid.", dict(shows="Invoice 1002 is paid"))]
        if "was pressed already" in text: return [dict(do="ask", say="I pressed Pay, but I cannot see whether it went through. Should I press it again?")]
        at = m.id("Pay", "Invoice 1002")
        return [click(at), done("Invoice 1002 is paid.", dict(shows="Invoice 1002 is paid"))] if at is not None and m.turn < 6 else [dict(do="ask", say="I cannot see whether it is paid.")]
    r, m = job(p, "Pay invoice 1002", p.open(w), plan)
    p.settle(); return r, m, paid, [1002], [1002] * ("lost" not in bad)


def tick(p, bad):
    """One box to tick. It takes a while to show it, or the press is lost: then it is still off, and that can be seen."""
    turns = []; box = Control("CheckBox", "Send me a receipt", selected=False); w = Win("Settings", Control("Text", "Mail"), box, Control("CheckBox", "Send me news", selected=False))
    def go(): turns.append(1); p.after(p.dice.uniform(*((.3, 1.4) if "late" in bad else (0, .1))), lambda: box.is_.update(selected=not box.selected))
    box.on = go; p.lose = "lost" in bad
    def plan(m, text):
        at = m.id("Send me a receipt")
        if at is None: return [dict(do="look")] if m.turn < 6 else [dict(do="fail", say="That box is not there.")]
        if m.job.window.rows[at].get("selected"): return [done("You get a receipt.", dict(id=at, selected=True))]
        if "was pressed already" in text or m.turn > 5: return [dict(do="ask", say="I pressed it, but it does not show as ticked. Should I press it again?")]
        return [click(at), done("You get a receipt.", dict(id=at, selected=True))]
    r, m = job(p, "Tick the box for a receipt", p.open(w), plan)
    p.settle(); return r, m, ["on"] * bool(box.selected) + ["again"] * (len(turns) > 1), ["on"], ["on"] * ("lost" not in bad)


def make(p, bad):
    """New opens a window of its own, late; there a name and Create, and that window closes, at once or after a long while. What was made shows in the list behind it, late too."""
    made, tops = [], []; w = Win("Boards", Control("Button", "New"), Control("ListItem", "Trip", selected=False)); top = p.open(w); late = (.3, 1.3) if "late" in bad else (0, .2)
    def new():
        d = Win("New board", Control("Edit", "Name", value=""), Control("Button", "Create", enabled="off" not in bad), Control("Button", "Cancel"), of=top); at = []
        if "off" in bad: d.row("Name").on = lambda: p.after(p.dice.uniform(.05, .7), lambda: d.row("Create").is_.update(enabled=True))
        def create(): made.append(d.row("Name").value); p.after(p.dice.uniform(*(5, 9) if "hangs" in bad else late), lambda: setattr(d, "up", False)); p.after(9 if "hangs" in bad else p.dice.uniform(1.3, 4) if "late" in bad else .3, lambda: w.rows.append(Control("ListItem", made[0], selected=False)))
        d.row("Create").on = create; tops.append(d); p.after(p.dice.uniform(*late), lambda: (at.append(p.open(d)), setattr(p, "lose", "lost" in bad)))
    w.row("New").on = new
    def plan(m, text):
        if m.shows("Rome") and m.id("New") is not None: return [done("The board Rome is there.", dict(shows="Rome"))]
        if m.job.window and m.job.window.title == "New board":
            if "was pressed already" in text: return [dict(do="ask", say="I pressed Create, but nothing shows that it worked. Should I press it again?")]
            return [put(m.id("Name"), "Rome"), dict(do="click", name="Create"), done("The board Rome is there.", dict(shows="Rome"))] if m.id("Name") is not None and m.turn < 6 else [dict(do="look")]
        if m.turn == 1: return [click(m.id("New")), dict(do="look")]
        other = next((x["window_id"] for x in Desk().windows() if x["title"] == "New board"), None)
        if other: return [dict(do="window", window=other)]
        return [dict(do="look")] if m.turn < 6 else [dict(do="ask", say="I cannot see whether the board was made.")]
    r, m = job(p, "Make a new board called Rome", top, plan, turns=9)
    p.settle(); return r, m, made, ["Rome"], ["Rome"] * ("lost" not in bad)


def back(p, bad):
    """Apply closes the window, and the program opens it again: the same one, or another one that looks the same."""
    did = []; w = Win("Printer", Control("Edit", "Copies", value="1"), Control("Button", "Apply"), Control("Text", "Ready")); top = p.open(w)
    def go():
        did.append(w.row("Copies").value); now = Win("Printer", Control("Edit", "Copies", value=did[-1]), Control("Button", "Apply"), Control("Text", "Settings are in use")); now.rows[1].on = go
        p.after(p.dice.uniform(0, .5), lambda: setattr(w, "there" if "same" in bad else "up", False))
        def again():
            if "same" in bad: w.rows, w.there = now.rows, True
            else: p.open(now)
        p.after(p.dice.uniform(.6, 3), again)
    w.row("Apply").on = go
    def plan(m, text):
        if m.job.window is None or m.id("Copies") is None:
            other = next((x["window_id"] for x in Desk().windows()), None)
            return [dict(do="window", window=other)] if other else [dict(do="look")] if m.turn < 6 else [dict(do="fail", say="The window closed and did not come back.")]
        if m.shows("in use"): return [done("It prints 3 copies now.", dict(shows="Settings are in use"))]
        if "was pressed already" in text or m.turn > 5: return [dict(do="ask", say="I pressed Apply, but I cannot see what came of it. Should I press it again?")]
        return [put(m.id("Copies"), "3"), click(m.id("Apply")), done("It prints 3 copies now.", dict(shows="Settings are in use"))]
    r, m = job(p, "Set the copies to 3 and apply that", top, plan, turns=9)
    p.settle(); return r, m, did, ["3"], ["3"]


def save(p, bad):
    """A form that says "Saved" when it is, or a while after."""
    kept = []; w = Win("Contact", Control("Edit", "Phone", value="1"), Control("Button", "Save"), Control("Text", "Contact of Ada"))
    def go(): kept.append(w.row("Phone").value); p.after(p.dice.uniform(*((.8, 6) if "late" in bad else (0, .4))), lambda: w.rows.append(Control("Text", "Saved")))
    w.row("Save").on = go; p.lose = "lost" in bad
    def plan(m, text):
        if m.shows("Saved"): return [done("The new number is saved.", dict(shows="Saved"))]
        if m.turn == 1: return [put(m.id("Phone"), "555"), click(m.id("Save")), done("The new number is saved.", dict(shows="555"))]
        return [click(m.id("Save")), done("The new number is saved.", dict(shows="555"))] if m.turn == 2 and m.id("Save") else [done("The new number is saved.", dict(shows="555"))]
    r, m = job(p, "Change the phone number to 555 and save it", p.open(w), plan)
    p.settle(); return r, m, kept[:1] + [k for k in kept[1:] if k != kept[0]], ["555"], ["555"] * ("lost" not in bad)


def quick(p, bad):
    """No model: he says the name of a button."""
    did = []; w = Win("Weather", Control("Button", "Older"), Control("Button", "Refresh"), Control("Text", "Seen at noon"))
    def go(): did.append(1); p.after(p.dice.uniform(*((.8, 6) if "late" in bad else (0, .4))), lambda: w.rows.append(Control("Text", "Seen just now")))
    w.row("Refresh").on = go; p.lose = "lost" in bad
    def plan(m, text): return [done("It is fresh.", dict(shows="Seen just now"))] if m.shows("just now") else [dict(do="ask", say="I pressed Refresh, but nothing changed. Should I press it again?")] if did or p.log and any("Refresh" in x for x in p.log if type(x) is tuple) else [click(m.id("Refresh")), done("It is fresh.", dict(shows="Seen just now"))]
    r, m = job(p, "Press Refresh", p.open(w), plan)
    p.settle(); return r, m, did, [1], [1] * ("lost" not in bad)


GAVE_UP = "it did nothing, and says so"     # nobody is harmed by that, so it may happen now and then, when the window changes each time he is asked
PRESSES = {"Send", "Pay", "Send me a receipt", "New", "Create", "Apply", "Save", "Refresh"}
CASES = dict(send=(send, ["", "late", "off", "lost", "off late", "slow", "slow late", "crawls"]), pay=(pay, ["", "row", "goes", "row slow", "row late", "goes slow", "lost row"]), tick=(tick, ["", "late", "slow", "lost", "late slow"]),
             make=(make, ["", "late", "off", "off late", "lost", "hangs", "slow", "late slow"]), back=(back, ["same", "other", "same slow", "other slow"]), save=(save, ["", "late", "lost", "slow"]), quick=(quick, ["", "late", "lost", "slow"]))


def run(name, bad, seed):
    global pc
    clock.at = 1000.0; pc = p = PC(seed, (.05, .5) if not {"slow", "crawls"} & set(bad.split()) else (.8, 2.8) if "slow" in bad else (2.2, 5.5))
    r, m, got, want, least = CASES[name][0](p, bad.split()); why = []
    if m.wrong: why.append("the test: " + m.wrong)
    if got not in (want, least): why.append(f"it did {got}, and it should be {want}" if got else GAVE_UP)
    if off := [x[2] for x in p.log if x[1] == "click" and x[2] not in PRESSES]: why.append(f"it pressed {off}")
    if len(got) > len(want): why.append("more than once")
    if r["status"] == "done" and got != want: why.append("it says done, and it is not")
    if r["status"] not in ("done", "unproven", "unverified", "ask") and got == want: why.append(f"it says {r['status']}, and it is done")
    return r, why, p


def tick_after_edits():
    """A new token on every read, and earlier steps change the same form."""
    global pc
    clock.at = 1000.0
    pc = PC(0, restless=False)
    nights = Control("Edit", "Nights", value="1")
    cot, parking = (Control("CheckBox", name, selected=False) for name in ("Cot", "Parking"))
    for box in cot, parking:
        box.on = lambda b=box: b.is_.update(selected=not b.selected)
    handle = pc.open(Win("Room", Control("Text", "Booking"), nights, cot, parking))
    def plan(m, text):
        if m.turn > 1:
            return [dict(do="fail", say="No more steps.")]
        return [put(m.id("Nights"), "4"), click(m.id("Cot")), click(m.id("Parking")), dict(do="look")]
    result, _ = job(pc, "Four nights with a cot and parking", handle, plan)
    check("two boxes in one plan after changing another field",
          nights.value == "4" and cot.selected and parking.selected and
          [x[2] for x in pc.log if x[1] == "click"] == ["Cot", "Parking"], (result["say"], pc.log))

    pc = PC(0, restless=False)
    nights = Control("Edit", "Nights", value="1")
    rooms = Control("Edit", "Rooms", value="2")
    cot = Control("CheckBox", "Cot", selected=False)
    cot.on = lambda: cot.is_.update(selected=not cot.selected)
    handle = pc.open(Win("Room", nights, rooms, cot))
    def reversed_fields(m, text):
        if m.turn > 1:
            return [dict(do="fail", say="No more steps.")]
        return [put(m.id("Rooms"), "3"), put(m.id("Nights"), "4"), click(m.id("Cot")), dict(do="look")]
    result, model = job(pc, "Three rooms for four nights with a cot", handle, reversed_fields)
    check("field zero keeps its own edit even when changed second",
          cot.selected and {i: text for (_, i), (_, text, _) in model.job.filled.items()} == {0: "4", 1: "3"}
          and [x[2] for x in pc.log if x[1] == "click"] == ["Cot"], (result["say"], pc.log))


def choices_then_press():
    """Dropdown writes arrive together. A read before the click must not adopt a different account."""
    global pc
    for target in ("Pack", "Fast"):
        for changed in ("", "account", "option", "checked"):
            pc = PC(12, restless=False)
            account = Control("Text", "Account A")
            route = Control("ComboBox", "Route", options=["Local", "Express"], value="Local")
            colour = Control("ComboBox", "Colour", options=["Blue", "Green"], value="Blue")
            pack = Control("CheckBox", "Pack", selected=False)
            slow = Control("RadioButton", "Slow", selected=True)
            fast = Control("RadioButton", "Fast", selected=False)
            def update():
                if changed == "account":
                    account.is_["label"] = "Account B"
                if changed == "option":
                    route.is_["value"] = "Local"
                if changed == "checked":
                    pack.is_["selected"] = True
            colour.on = update
            pack.on = lambda: pack.is_.update(selected=not pack.selected)
            def switch():
                slow.is_["selected"], fast.is_["selected"] = False, True
            fast.on = switch
            handle = pc.open(Win("Delivery", account, route, colour, pack, slow, fast))
            def plan(m, text):
                if m.turn > 1:
                    return [dict(do="fail", say="No more steps.")]
                return [put(m.id("Route"), "Express"), put(m.id("Colour"), "Green"), click(m.id(target)), dict(do="look")]
            result, _ = job(pc, "Choose Express and Green, then select " + target, handle, plan)
            check(f"two dropdowns then {target}, change: {changed or 'none'}",
                  [x[2] for x in pc.log if x[1] == "set_value"] == ["Route", "Colour"]
                  and [x[2] for x in pc.log if x[1] == "click"] == ([] if changed else [target])
                  and (not changed or result["status"] == "unproven"), pc.log)
    for first, last in (("Pack", "Fast"), ("Fast", "Pack")):
        for lost in (False, True):
            pc = PC(13, restless=False)
            pack.is_["selected"], fast.is_["selected"], slow.is_["selected"] = False, False, True
            route.is_["value"] = "Local"
            pc.lose = int(lost)
            handle = pc.open(Win("Dispatch", pack, route, slow, fast))
            def between(m, text):
                if m.turn > 1:
                    return [dict(do="fail", say="No retries.")]
                return [click(m.id(first)), put(m.id("Route"), "Express"), click(m.id(last)), dict(do="look")]
            result, _ = job(pc, "Choose Pack, Express and Fast", handle, between)
            check(f"edit between two presses, first {first}, lost {lost}",
                  [x[2] for x in pc.log if x[1] == "click"] == ([first] if lost else [first, last])
                  and route.value == "Express" and (not lost or result["status"] == "unproven"), pc.log)


def restore_quantity():
    global pc
    for fault in ("", "heading", "another", "late", "uncheck"):
        pc = PC(4, restless=False)
        name = Control("Text", "Group A")
        mode = Control("ComboBox", "Service", value="Ship", options=["Ship", "Collect"])
        count = Control("Edit", "Quantity", value="4")
        wrap = Control("CheckBox", "Wrap", selected=True)
        rush = Control("CheckBox", "Rush", selected=True)
        def reset():
            count.is_["value"] = "1"
            wrap.is_["selected"] = fault == "late"
            if fault == "another":
                rush.is_["selected"] = False
            if fault == "heading":
                name.is_["label"] = "Group B"
        mode.on = reset
        if fault == "late":
            count.on = lambda: wrap.is_.update(selected=False)
        wrap.on = lambda: wrap.is_.update(selected=not wrap.selected)
        def plan(m, text):
            if m.turn > 1:
                return [dict(do="fail", say="No retries.")]
            return [put(1, "Collect"), put(2, "4"), click(3), dict(do="look")]
        goal = "Change to collection and " + ("uncheck Wrap" if fault == "uncheck" else "keep all other settings")
        number = knobs.number_edit
        knobs.number_edit = lambda w, row: row["label"] == "Quantity"
        try:
            result, _ = job(pc, goal, pc.open(Win("Purchase", name, mode, count, wrap, rush)), plan)
        finally:
            knobs.number_edit = number
        check(f"restore only the confirmed dependent check: {fault or 'paired reset'}",
              [x[2] for x in pc.log if x[1] == "click"] == ([] if fault else ["Wrap"])
              and (result["status"] == "unproven" if fault else wrap.selected and count.value == "4"), pc.log)


def mirrored_checks():
    global pc
    for checked in (False, True):
        for drift in (False, True):
            pc = PC(8, restless=False)
            first = Control("CheckBox", "Sort", selected=checked, value=str(checked))
            second = Control("CheckBox", "File", selected=False, value="False")
            first.on = lambda: first.is_.update(selected=not checked, value=str(checked if drift else not checked))
            second.on = lambda: second.is_.update(selected=True, value="True")
            def plan(m, text):
                return ([click(m.id("Sort")), click(m.id("File")), dict(do="look")] if m.turn == 1
                        else [dict(do="fail", say="No retries.")])
            job(pc, "Toggle Sort and File", pc.open(Win("Mail", first, second)), plan)
            check(f"checkbox mirror starting {checked}, stale value {drift}",
                  [x[2] for x in pc.log if x[1] == "click"] == (["Sort"] if drift else ["Sort", "File"]), pc.log)


def record_edits():
    global pc
    for change in ('','swapped','removed','moved','wrong','cleared','unknown'):
        p=pc=PC(16,restless=False)
        listing=Control('List','Customers')
        a=Control('ListItem','Amber',inside=listing,selected=False)
        z=Control('ListItem','Blue',inside=listing,selected=False)
        field=Control('Edit','Units',value='0')
        note=Control('Edit','Delivery note',value='')
        region=Control('ComboBox','Region',value='',options=['West','East'])
        save=Control('Button','Save')
        win=Win('Shipping',listing,a,z,field,note,region,save)
        def open_row():
            a.is_['selected']=change!='wrong'
            z.is_['selected']=change=='wrong'
            region.is_['value']='West'
            field.is_['value']='2'
            note.is_['value']='Late'
            if change=='moved':field.is_['label']='Rate'
            if change=='removed':win.rows.remove(a)
        def correct():
            if change in ("cleared", "unknown"):
                note.is_["value"] = None
            if change=='swapped':
                a.is_['selected']=False
                z.is_['selected']=True
        a.on=open_row
        note.on=correct
        def plan(m,t):
            if m.turn>1:return [dict(do='fail',say='Stopped')]
            return [click(m.id("Amber")),put(m.id("Units"),"3"),put(m.id("Delivery note"),""),click(m.id("Save")),dict(do="look")]
        own, read = knobs.own, knobs.text_of
        try:
            if change in ("cleared", "unknown"):
                knobs.own = lambda w, row, kind: 123 if row.get("label") == "Delivery note" else None
                knobs.text_of = lambda handle: "" if change == "cleared" else "Late"
            r,m=job(p,"Set Amber to three units, clear the delivery note and save",p.open(win),plan)
        finally:
            knobs.own, knobs.text_of = own, read
        acts=[t[2] for t in p.log if t[1] in ('set_value','click')]
        expected = ["Amber"]
        if change in ("", "swapped", "cleared", "unknown"):
            expected.extend(["Units", "Delivery note"])
        if change in ("", "cleared"):
            expected.append("Save")
        check(f"edit only the selected record: {change or 'stable'}",
              acts == expected and (change in ("", "cleared") or r["status"] == "unproven"), p.log)


    # A previous record can leave its own dropdown choice in the editor.
    for change in ("stable", "no options", "wrong value", "wrong name", "account", "old mismatch",
                   "both selected", "wrong group", "prefix", "same method stale name", "same method both selected"):
        p = pc = PC(16, restless=False)
        listing = Control("List", "Orders")
        first = Control("ListItem", "Amber, Ground, 8", inside=listing, selected=True)
        other = Control("ListItem", "Blue, Air, 1", inside=listing, selected=False)
        if change.startswith("same method"):
            first.is_["label"] = "Amber, Air, 8"
        name = Control("Edit", "Name", value="Amber")
        method = Control("ComboBox", "Account" if change == "account" else "Method",
                         value="Pickup" if change == "old mismatch" else "Ground",
                         options=[] if change == "no options" else ["Air", "Ground", "Pickup"])
        field = Control("Edit", "Units", value="8")
        if change.startswith("same method"):
            method.is_["value"] = "Air"
        win = Win("Shipping", listing, first, other, name, method, field)
        def load_row():
            first.is_["selected"] = change.endswith("both selected")
            other.is_["selected"] = True
            name.is_["value"] = "Amber" if change in ("wrong name", "same method stale name") else "Blue"
            method.is_["value"] = {"wrong value": "Pickup", "prefix": "Airline"}.get(change, "Air")
            if change == "wrong group":
                listing.is_["label"] = "Other orders"
            field.is_["value"] = "1"
        other.on = load_row
        def select(m, text):
            if m.turn > 1:
                return [dict(do="fail", say="Stopped")]
            return [click(m.id(other.label)), put(m.id("Units"), "3"), dict(do="look")]
        job(p, "Change Blue to three units", p.open(win), select)
        check("loaded another record: " + change,
              [t[2] for t in p.log if t[1] in ("set_value", "click")] ==
              [other.label] + (["Units"] if change in ("stable", "no options") else []), p.log)


def save_edits():
    global pc
    for fault in ("", "reset", "error", "account", "selector", "footer", "radio", "owner", "client"):
        pc = PC(14, restless=False)
        account = Control("Text", "Office", value="A")
        city = Control("Edit", "City", value="")
        quantity = Control("Edit", "Parcels", value="1")
        status = Control("Text", "Ready")
        store = Control("ComboBox", "Store", value="North", options=["North", "South"])
        branch = Control("RadioButton", "Local", selected=True)
        footer = Control("Text", "Client", value="West")
        total = Control("Text", "Total:", value="$0")
        def validate():
            total.is_["value"] = "$46"
            if fault == "owner":
                account.is_["value"] = "B"
            if fault == "client":
                footer.is_["value"] = "East"
            if fault == "selector":
                store.is_["value"] = "South"
            if fault == "radio":
                branch.is_["selected"] = False
            if fault == "footer":
                footer.is_["label"] = "East"
            if fault == "reset":
                city.is_["value"] = ""
            if fault == "error":
                status.is_["label"] = "Error: invalid destination"
            if fault == "account":
                account.is_["label"] = "Home"
        quantity.on = validate
        handle = pc.open(Win("Delivery", account, city, quantity, Control("Button", "Save"), status, store, branch, footer, total))
        def plan(m, text):
            if m.turn > 1:
                return [dict(do="fail", say="No retries.")]
            return [put(m.id("City"), "Dover"), put(m.id("Parcels"), "2"), click(m.id("Save")), dict(do="look")]
        result, _ = job(pc, "Enter Dover for the city and 2 parcels, then save", handle, plan)
        check(f"validate the edits before saving: {fault or 'stable'}",
              [x[2] for x in pc.log if x[1] == "set_value"] == ["City", "Parcels"]
              and [x[2] for x in pc.log if x[1] == "click"] == ([] if fault else ["Save"])
              and (not fault or result["status"] == "unproven"), pc.log)


def record_options():
    global pc
    for role in ("CheckBox", "RadioButton", "ComboBox"):
        for operation in (("set",) if role == "ComboBox" else ("set", "click")):
            for fault in ("normal", "heading", "wrong", "both", "field", "stale", "newtab"):
                p = pc = PC(16, restless=False)
                heading = Control("Text", "Warehouse")
                listing = Control("List", "Orders")
                first = Control("ListItem", "Amber, Ground, 8", inside=listing, selected=True)
                other = Control("ListItem", "Blue, Air, 1", inside=listing, selected=False)
                name = Control("Edit", "Name", value="Amber")
                method = Control("ComboBox", "Shipping", value="Ground", options=["Ground", "Air"])
                flag = Control(role, "Email receipt", selected=False)
                if role == "ComboBox":
                    flag.is_.update(value="off", options=["off", "on"])
                win = Win("Shipments", heading, listing, first, other, name, method, flag)
                def load():
                    first.is_["selected"] = fault in ("both", "wrong")
                    other.is_["selected"] = fault != "wrong"
                    name.is_["value"] = "Amber" if fault == "stale" else "Blue"
                    method.is_["value"] = "Air"
                    if fault == "heading":
                        heading.is_["label"] = "Downtown"
                    if fault == "field":
                        flag.is_["label"] = "Express"
                    if fault == "newtab":
                        win.rows.append(Control("TabItem", "Another customer", selected=True))
                other.on = load
                flag.on = lambda: flag.is_.update(selected=True)
                def plan(m, text):
                    if m.turn > 1:
                        return [dict(do="fail", say="Stop")]
                    at = m.id("Email receipt")
                    return [click(m.id(other.label)), put(at, "on") if operation == "set" else click(at), dict(do="look")]
                job(p, "For Blue, turn Email receipt on", p.open(win), plan)
                calls = [t[2] for t in p.log if t[1] in ("click", "set_value")]
                check(f"load order then {operation} {role}: {fault}",
                      calls == [other.label] + (["Email receipt"] if fault == "normal" else []), p.log)


def repeat_choice():
    global pc
    for start in (True, False):
        for between in ("edit", "nothing", "look"):
            for correction in (True, False):
                for lost in (True, False):
                    p = pc = PC(16, restless=False)
                    box = Control("CheckBox", "Gift wrap", selected=start)
                    field = Control("Edit", "Message", value="")
                    def flip():
                        if not lost:
                            box.is_["selected"] = not box.selected
                    box.on = flip
                    saved = []
                    save = Control("Button", "Save", on=lambda: saved.append(box.selected))
                    win = Win("Shipping", box, field, save)
                    final = start if correction else not start
                    state = "on" if final else "off"
                    def plan(m, text):
                        head = [click(m.id("Gift wrap"))]
                        if between == "edit":
                            head.append(put(m.id("Message"), "Hello"))
                        if between == "look" and m.turn == 1:
                            return head + [dict(do="look")]
                        if m.turn > 1 + (between == "look"):
                            return [dict(do="fail", say="Stop")]
                        return (head if m.turn == 1 else []) + [
                            put(m.id("Gift wrap"), state), click(m.id("Save")), dict(do="look")]
                    job(p, "Toggle gift wrap, then make sure it is " + state + " and save", p.open(win), plan)
                    check(f"wrap from {start} to {state} after {between}, lost {lost}",
                          saved == [final] or lost and not saved, (saved, p.log))


def checkbox_identity():
    for parent in (None, 9):
        rows = {i: dict(role="RadioButton", selected=i in (0, 3), parent_index=parent)
                for i in range(5)}
        rows[2] = dict(role="Text", label="Another group")
        check(f"independent options sharing parent {parent}",
              pilot.radio_change(rows, 1) == {0: False, 1: True}
              and pilot.radio_change(rows, 4) == {3: False, 4: True})
        rows[1]["selected"] = True
        check(f"pressing an active option changes nothing under {parent}", not pilot.radio_change(rows, 1))
        rows[1]["selected"] = False
        caption = dict(role="Text", label="3 days", parent_index=0)
        options = {0: rows[0], 5: caption, 6: dict(caption, label="Free"), 1: rows[1]}
        check(f"the option's own labels stay in the group under {parent}",
              pilot.radio_change(options, 1) == {0: False, 1: True})
        rows[0]["selected"], rows[1]["selected"] = False, True
        check(f"the same labels when switching back under {parent}",
              pilot.radio_change(options, 0) == {0: True, 1: False})
        for divider in (dict(parent_index=parent), dict(parent_index=8), dict(actions=["press"]), dict(url="https://example.invalid")):
            check(f"a separate or interactive label ends the group under {parent}: {divider}",
                  pilot.radio_change({**options, 5: dict(caption, **divider)}, 0) == {0: True})
    w = pilot.Window(None, 1, 1)
    w.title = "Settings"
    def form(*labels, hint="Home", duplicate=False):
        rows = [dict(role="Text", label=text) for text in labels]
        index = len(rows)
        rows.extend([dict(role="CheckBox", label="Send me a receipt", selected=False, hint=hint),
                     dict(role="CheckBox", label="Send me a receipt" if duplicate else "Send me news", selected=False)])
        w.rows = {i: dict(row, element_index=i) for i, row in enumerate(rows)}
        return pilot.checkbox_form(w, index)

    first = form("Mail")
    check("a help notice above Mail only renumbers its boxes", first and first == form("Hint: Open help", "Mail"))
    check("a new heading changes the form", first != form("Another account", "Mail"))
    check("a different section or hint invalidates the choice", first != form("Work") and first != form("Mail", hint="Office"))
    check("duplicate labels cannot follow a changing index", form("Mail", duplicate=True) is None)
    check("the account above a stable section still matters",
          form("Account A", "Mail") != form("Account B", "Mail"))
    def page_form(account=(1, 2), box=(1, 3), ticked=False):
        # A new UI Automation wrapper for each row on every read.
        w.rows = {i: dict(row, id=i, web=True, el=Fake(GetCachedPropertyValue=lambda prop, key=key: key))
                  for i, (row, key) in enumerate([
                      (dict(role="ComboBox", label="Account", value="Home"), account),
                      (dict(role="CheckBox", label="Send me a receipt", selected=ticked), box)])}
        return pilot.checkbox_form(w, 1)

    first = page_form()
    page_form()
    check("the same page controls survive a fresh read", first and pilot.same_checkbox_form(w, 1, first, {}))
    check("a replacement checkbox blocks the press", first != page_form(box=(1, 4)))
    check("a replacement account selector blocks the press", first != page_form(account=(1, 5)))
    check("the same checkbox changed state", first != page_form(ticked=True))
    check("an unidentified page control cannot authorize a press", page_form(box=()) is None)
    check("a missing account identity cannot authorize a press", page_form(account=None) is None)
    w.rows[0]["el"] = None
    check("an unreadable page control blocks the press", pilot.checkbox_form(w, 1) is None)
    page_form()
    w.body = [dict(role="Text", label="Account North"), w.rows[0], w.rows[1]]
    first = pilot.checkbox_form(w, 1)
    check("the same page heading still identifies this form", first and pilot.same_checkbox_form(w, 1, first, {}))
    w.body[0]["label"] = "Account South"
    check("a different account heading blocks the press", not pilot.same_checkbox_form(w, 1, first, {}))
    w.body[0]["label"] = "Account North"
    w.body.append(dict(w.rows[1], label="Another box"))
    check("two browser controls sharing one row id are ambiguous", pilot.checkbox_form(w, 1) is None)
    del w.body
    del w.rows[0]["el"]
    check("a web control without a wrapper has no verified identity", pilot.checkbox_form(w, 1) is None)
    form("Mail")
    w.rows[0] = dict(role="ComboBox", label="Account", value="Alice")
    before = pilot.checkbox_form(w, 1)
    w.rows[0]["value"] = "Bob"
    check("an account selector changing value invalidates the choice", before != pilot.checkbox_form(w, 1))
    w.rows[0] = dict(role="ComboBox", label="Course", value="Math", options=["Math", "Art", "Music"])
    written = {(1, 0): ("set", "Art", "Course")}
    expected = pilot.checkbox_form(w, 1, planned=written, previous=put(0, "Art"))
    stale = pilot.checkbox_form(w, 1, planned=written, previous=put(2, "Art"))
    w.rows[0]["value"] = "Art"
    check("only the last named dropdown edit may land", expected == pilot.checkbox_form(w, 1) != stale)
    w.rows[0]["value"] = "Music"
    check("another dropdown value blocks the click", expected != pilot.checkbox_form(w, 1))
    w.options = {0: w.rows[0].pop("options")}  # native choices are stored alongside the rows
    expected = pilot.checkbox_form(w, 1, planned=written, previous=put(0, "Art"))
    w.rows[0]["value"] = "Art"
    check("the last native choice can arrive before the press", expected == pilot.checkbox_form(w, 1))
    w.rows[0]["value"] = "Math"
    check("a different native choice cannot arrive in its place", expected != pilot.checkbox_form(w, 1))
    w.options = {}
    w.rows[0] = dict(role="DataItem", label="Hours Row 3", value="4.0")
    expected = pilot.checkbox_form(w, 1, planned={(1, 0): ("set", "7.5", "Hours Row 3")})
    w.rows[0]["value"] = "7.5"
    check("the requested table edit reached the cell", expected == pilot.checkbox_form(w, 1))
    w.rows[0]["value"] = "7.6"
    check("another table edit prevents the press", expected != pilot.checkbox_form(w, 1))
    w.rows[0]["value"] = "7.5"
    w.rows[2]["selected"] = True
    check("an unrelated tick changes the form", expected != pilot.checkbox_form(w, 1))

    for label, want, has, ok in (
            ("Weight", "5", "5.00", True), ("Units", "1200", "1,200", True),
            ("Price", "3,5", "3.50", True), ("City", "Port Vale", " Port   Vale ", True),
            ("Weight", "1.500", "1.5", False), ("Weight", "-5", "5", False),
            ("Price", "5", "5%", False), ("Reference", "5", "5.00", False),
            ("Message", "Port Vale", "Port   Vale", False), ("Quantity", "5", "6", False)):
        w.rows[0] = dict(role="Edit", label=label, value="old")
        filled = {(1, 0): ("set", want, label)}
        expected = pilot.checkbox_form(w, 1, planned=filled)
        w.rows[0]["value"] = has
        check(f"verify {label} {want} displayed as {has}",
              pilot.same_checkbox_form(w, 1, expected, filled) == ok
              and not pilot.same_checkbox_form(w, 1, expected, {}))
        w.rows[2]["selected"] = not w.rows[2]["selected"]
        check("formatting never hides another change " + label,
              not pilot.same_checkbox_form(w, 1, expected, filled))

    def reset(*, number=True, moved=False, earlier=False, **changes):
        w = pilot.Window(None, 1, 1)
        w.title, w.options = "Dispatch", {0: ["Bike", "Truck"]}
        w.rows = {0: dict(role="ComboBox", label="Transport", value="Bike"),
                  1: dict(role="Text", label="Warehouse A"),
                  2: dict(role="Edit", label="Boxes", value="4"),
                  3: dict(role="RadioButton", label="Ground", selected=False),
                  4: dict(role="RadioButton", label="Air", selected=True),
                  5: dict(role="CheckBox", label="Insure", selected=True),
                  6: dict(role="Edit", label="Recipient", value="Kay"),
                  7: dict(role="Text", label="Billing"),
                  8: dict(role="CheckBox", label="Use company account", selected=True),
                  9: dict(role="Edit", label="Customer", value="West")}
        def read():
            w.rows = {i: dict(r) for i, r in w.rows.items()}
            w.rows[0]["value"], w.rows[2]["value"] = "Truck", "1"
            w.rows[3]["selected"], w.rows[4]["selected"], w.rows[5]["selected"] = True, False, False
            for key, value in changes.items():
                w.rows[int(key)].update(value)
            if moved:
                w.at = dict(w.at, pid=99)
        w.read = read
        was = knobs.number_edit
        knobs.number_edit = lambda window, row: number and row is w.rows[2]
        try:
            filled = {(1, 0): ("set", "Truck", "Transport")}
            if earlier:
                filled[1, 9] = "set", "East", "Customer"
            return pilot.after_choice(w, 4, put(0, "Truck"), filled)
        finally:
            knobs.number_edit = was
    check("restore a prior radio after the chosen dropdown reset its fields", reset())
    check("ordinary numeric text is not a number picker", not reset(number=False))
    check("a replacement window cannot inherit that reset", not reset(moved=True))
    check("a different section cannot lose its check", not reset(**{"8": dict(selected=False)}))
    check("an older write cannot explain a changed customer", not reset(earlier=True, **{"9": dict(value="East")}))
    for key, drift in enumerate([dict(value="Boat"), dict(label="Warehouse B"), dict(label="Amount"),
                                 dict(selected=False), dict(label="Sea"), dict(enabled=False), dict(value="Lee")]):
        check(f"unrelated change to field {key} blocks restoration", not reset(**{str(key): drift}))


if __name__ == "__main__":
    if len(sys.argv) > 2:
        for bad in CASES[sys.argv[1]][1]:
            r, why, p = run(sys.argv[1], bad, int(sys.argv[2])); print("==", bad, why, *p.log, sep="\n  ")
        sys.exit()
    begun = real.perf_counter()
    checkbox_identity()
    choices_then_press()
    save_edits()
    record_edits()
    record_options()
    repeat_choice()
    mirrored_checks()
    restore_quantity()
    tick_after_edits()
    for name, (do, bads) in CASES.items():
        for bad in bads:
            out, ends = [], {}
            for seed in range(SEEDS):
                r, why, p = run(name, bad, seed); ends[r["status"]] = ends.get(r["status"], 0) + 1; out += [(seed, why, r["status"], r["say"])] if why else []
            harm = [x for x in out if x[1] != [GAVE_UP]]
            check(f"{name} {bad or 'on a good day'}: {ends}", not harm and len(out) <= SEEDS // 5, (len(out), (harm or out)[:3]))
    print(f"{sum(good)} of {len(good)}, {real.perf_counter() - begun:.1f} s"); sys.exit(sum(good) != len(good))
