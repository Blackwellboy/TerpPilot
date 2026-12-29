"""What goes wrong while a form is filled in: one choice that puts other fields back, a box that is told instead of clicked, a window that refuses what was put in, a dialog that closes.

    python lab/form_test.py                             with stand-ins for the windows and the model
    python lab/aside.py lab/form_test.py windows        the whole planner in the practice windows of lab/bench.py, with the steps of a hasty model
"""
import sys
from pathlib import Path
from types import SimpleNamespace as Fake
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(HERE), str(HERE / "practice")]; sys.stdout.reconfigure(encoding="utf-8")
import pilot, native, proof, small
import across  # noqa: F401  Bind the planner's Windows imports before replacing native.u.
good = []


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else str(seen)[:900], flush=True)


# ---- stand-ins: a sign-up form where another course puts day, seats and lunch back ---------
def form(page=False, **more):
    rows = [dict(role="ListItem", label="Lena"), dict(role="ComboBox", label="Kurs", value="Malen"), dict(role="Edit", label="Seats", value="2"), dict(role="RadioButton", label="Monday", selected=False),
            dict(role="RadioButton", label="Friday", selected=True), dict(role="CheckBox", label="Lunch", selected=True), dict(role="Edit", label="Comment", value=""), dict(role="Button", label="Speichern"), dict(role="Edit", label="Total Row 1", value="10")]
    w = Fake(at=dict(window_id=7), rows=dict(enumerate(rows)), blind=False, old=False, reads=0, **more)
    def read(): w.reads += 1; w.old = False; w.rows = {i: dict(r) for i, r in w.rows.items()}; return w
    w.read = w.recent = read
    if page: w.tap = None
    return w


def does(f, w, id, value=None, real=None):
    """One step, as the planner does it. Gives what was held against it."""
    step = dict(do="click", id=id) if value is None else dict(do="set", id=id, value=value); why = f.before(step, w, None)
    if not why:
        if value is not None: w.rows[id]["value"] = value
        for i, change in (real or {}).items(): w.rows[i].update(change)
        f.after(step)
    return why


back = {2: dict(value="1"), 3: dict(selected=True), 4: dict(selected=False), 5: dict(selected=False), 8: dict(value="99")}
for page in (False, True):
    kind = "page" if page else "window"; w, f = form(page), proof.Form()
    does(f, w, 1, "Pottery", back); why = does(f, w, 7)
    check(f"{kind}: what a choice put back is told before it is saved", all(x in why for x in ('"Seats" said "2" and says "1" now', '"Monday" is chosen now instead of "Friday"', '"Lunch" was on and is off now', "'Speichern' was not pressed", "'Kurs'")) and "Row" not in why, why)
    does(f, w, 2, "2"); does(f, w, 4, real={3: dict(selected=False), 4: dict(selected=True)}); does(f, w, 5, real={5: dict(selected=True)})
    check(f"{kind}: once it is put back nothing is held any more", does(f, w, 7) == "", f.changed(w))
    w, f = form(page), proof.Form(); does(f, w, 1, "Pottery", back); does(f, w, 7)
    check(f"{kind}: told once, then it is the brain's own business", does(f, w, 7) == "")
    w, f = form(page), proof.Form(); does(f, w, 2, "5"); does(f, w, 1, "Pottery", back); why = does(f, w, 7)
    check(f"{kind}: also what was put in itself and is gone again", '"Seats"' in why and '"5"' not in why.partition("said")[0], why)
w, f = form(), proof.Form(); does(f, w, 1, "Pottery"); does(f, w, 2, "3"); does(f, w, 6, "hello"); does(f, w, 5, real={5: dict(selected=False)}); check("nothing changed by itself, so nobody is bothered", does(f, w, 7) == "", f.changed(w))
w, f = form(), proof.Form(); does(f, w, 2, "3", {6: dict(value="x")}); does(f, w, 7); check("text alone costs no extra look at the window", w.reads == 0, w.reads)
w, f = form(), proof.Form(); does(f, w, 1, "Pottery"); does(f, w, 0, real=back); check("another row of the list may fill in what it likes", does(f, w, 7) == "")
w, f = form(), proof.Form(); w.rows[2]["value"] = "2.00"; does(f, w, 1, "Pottery"); does(f, w, 2, "3", {2: dict(value="3.00")}); check("3 and 3.00 are the same", does(f, w, 7) == "", f.changed(w))
w, f = form(), proof.Form(); does(f, w, 6, "x"); does(f, w, 2, "4"); does(f, w, 7); does(f, w, 2, "5"); check("what a field said before is kept for when the window says no", f.before_that() == ". Before, 'Seats' said '2'", f.before_that())

w, f = form(), proof.Form(); w.rows[9] = dict(role="CheckBox", label="All", selected=False); does(f, w, 9, real={9: dict(selected=True), 5: dict(selected=False)}); check("a box that ticks others is there for that", does(f, w, 7) == "", f.changed(w))

w, f = form(), proof.Form(); w.rows[7]["label"] = "Cancel"; does(f, w, 1, "Pottery", back); check("cancel is not held up", does(f, w, 7) == "")
w, f = form(), proof.Form(); w.rows[2]["enabled"] = False; does(f, w, 1, "Pottery"); w.rows[2]["value"] = "9"; check("a sum that nobody can write into may change", does(f, w, 7) == "", f.changed(w))

w = form(); t = lambda id, value: small.ticked(dict(do="set", id=id, value=value), w)
check("a box that is told is clicked", t(5, "off") == dict(do="click", id=5) and t(3, "Monday") == t(3, "true") == dict(do="click", id=3), (t(5, "off"), t(3, "Monday")))
check("but not if it is like that already", t(5, True) is None and t(4, "Friday") is None)
check("and nothing else is changed", t(2, "off")["do"] == "set" and t(3, "Tuesday")["do"] == "set" and t(4, "off")["do"] == "set")
w.rows[5]["selected"] = None
check("a half-ticked box is still clicked when told off", t(5, "off") == dict(do="click", id=5) and t(5, "on") == dict(do="click", id=5), (t(5, "off"), t(5, "on")))
listed = Fake(text="", rows={0: dict(role="ListItem", label="Harbour lights"), 1: dict(role="Edit", label="Text", value="a\r\nb"), 2: dict(role="Edit", label="Name")})
holds = lambda x: pilot.Window.holds(listed, x)
check("a row of a list is what it says, and a line break is a line break", holds(dict(id=0, value="Harbour lights")) and holds(dict(id=1, value="a\nb")) and not holds(dict(id=2, value="Name")) and not holds(dict(id=0, value="Slow river")))
def held(check, *text, url="", **row): return pilot.Window.holds(Fake(text="\n".join(text), url=url, rows={1: dict(dict(role="Edit", label="Amount"), **row)}), check)
check("a half-ticked box does not count as off", not held(dict(id=1, selected=False), role="CheckBox", label="All", selected=None) and not held(dict(id=1, shows="All", selected=False), role="CheckBox", label="All", selected=None) and held(dict(id=1, selected=False), role="CheckBox", label="All", selected=False))
check("only a box to tick can be half ticked: a line of a list that says nothing is not selected, and nobody knows it of a box in a picture", held(dict(id=1, selected=False), role="ListItem", label="All", selected=None) and held(dict(id=1, selected=False), role="CheckBox", label="All") and held(dict(id=1, selected=False), role="CheckBox", label="All", selected=None, seen=True))
w_desc = pilot.Window(None, 1, 1); w_desc.title, w_desc.labels, w_desc.options, w_desc.rows = "Desk", [], {}, {1: dict(role="CheckBox", label="All", selected=None), 2: dict(role="CheckBox", label="Painted", selected=None, seen=True)}
check("a half-ticked box is described as mixed, not painted ones", '"selected":"mixed"' in w_desc.describe().splitlines()[2] and '"selected":"mixed"' not in w_desc.describe().splitlines()[3], w_desc.describe())
import page as page_mod
p_desc = object.__new__(page_mod.Page); p_desc.__dict__.update(blind=False, rows={}, title="Form", tabs=[], url="", body=[dict(id=1, role="CheckBox", label="All", value="", selected=None, enabled=True, focused=False, hint="", wrong=False), dict(id=2, role="CheckBox", label="Done", value="", selected=False, enabled=True, focused=False, hint="", wrong=False)], options={}, painted={})
check("a half-ticked box on a page is described as mixed", "[1] checkbox \"All\" (mixed)" in p_desc.describe() and "[2] checkbox \"Done\" (off)" in p_desc.describe(), p_desc.describe())
w_ref = Fake(at=dict(window_id=7, pid=1), title="Print", app="app.exe", text="Watermark", options={}, blind=False, rows={1: dict(id=1, role="CheckBox", label="Watermark", selected=True, enabled=True)})
w_ref.read = lambda: w_ref
L_ref = pilot.TerpPilot(None, None, lambda *a: False); L_ref.steps, L_ref.waited, L_ref.served, L_ref.first, L_ref.began, L_ref.halted, L_ref.window = [], 0, 0, None, 0, False, w_ref; L_ref.past.begin()
L_ref.act = lambda step, window, *a: (window.rows[1].update(selected=None), L_ref.steps.append(step))
got_ref = L_ref.reflex("Uncheck the watermark box", 0, w_ref)
check("unchecking a 3-state box that lands half-ticked does not say off", isinstance(got_ref, dict) and got_ref.get("status") == "fail" and "did not change" in got_ref.get("say", ""), got_ref)
shows, gone, at = lambda x, *t: held(dict(shows=x), *t), lambda x, *t: held(dict(gone=x), *t), lambda x, url: held(dict(address=x), url=url)
check("curly quotes, long dashes and signs nobody sees are the same text", shows("Don't forget - milk...", "Don\u2019t forget \u2013 milk\u2026") and shows("25.12.2026", "\u200e25.\u200e12.\u200e2026") and shows("Zu\u0308rich", "Z\u00fcrich"))
check("and a line written so is not gone", not gone("Ada's list", "Ada\u2019s list") and not gone("25.12.2026", "\u200e25.\u200e12.\u200e2026"))
check("Row 1 is gone though Row 10 is there, and 5 is not shown by 15 or 50", gone("Row 1", "Row 10", "Row 11") and not shows("5", "15", "50") and not gone("Row 1", "Row 10", "Row 1") and shows("5", "5.00") and shows("9:00", "09:00") and shows("5551234567", "+15551234567"))
check("Connected is not in Disconnected, nor in Not connected", not shows("Connected", "Disconnected") and not shows("Connected", "Earbuds, Not connected") and gone("Connected", "Not connected") and gone("Installed", "Uninstalled") and shows("Connected", "Not connected", "Connected"))
check("but a piece of a sentence or a word is still there", shows("forget the milk", "Do not forget the milk") and shows("Lovelace", "AdaLovelace") and not gone("report", "Reports") and shows("\u4fdd\u5b58", "\u5df2\u4fdd\u5b58"))
painted = lambda x, ocr, on=None: pilot.Window.holds(Fake(text="", ocr=ocr, rows={1: dict(role="RadioButton", label="Large", selected=on)}), x)
check("and so in a window that is read from its picture", painted(dict(gone="Row 1"), "Row 10\nRow 2") and not painted(dict(shows="Connected"), "Disconnected") and not painted(dict(shows="5"), "Total 15") and painted(dict(shows="Order 10"), "0rder1O") and painted(dict(shows="Large"), "Small Large"))
check("there the one that is meant has to be chosen, too", not painted(dict(id=1, shows="Large", selected=True), "Small Large", False) and painted(dict(id=1, shows="Large", selected=True), "Small Large", True) and painted(dict(id=1, shows="Large", selected=True), "Small Large"))
cut = "The minutes of the long meeting about the new kitchen " * 4
check("a name that was told cut off is found by its beginning", not gone(cut[:160] + "...", cut) and shows(cut[:160] + "...", cut) and gone(cut[:160] + "...", "Another line"))
v = lambda want, has: held(dict(id=1, value=want), value=has)
check("a box may write a number its own way", all(v(*x) for x in (("5", "5.00"), ("5", "5,00"), ("60", "60 %"), ("1200", "1,200"), ("1200", "$1,200.00"), ("1200", "1.200"), ("1.5", "1.50"), ("1.5", "1,5"), ("it's", "it\u2019s"))))
check("off can be told as a word or as a number", held(dict(id=1, value=False), role="CheckBox", selected=False) and held(dict(id=1, value=0), role="CheckBox", selected=False) and held(dict(shows=0), "0 left"))
check("but not make another number of it", not any(v(*x) for x in (("0012", "12"), ("1.5", "15"), ("1.5", "1,500"), ("5", "5,000"), ("5", "5.5"), ("5", "-5"), ("5", "50"), ("12", ""), ("", "0"), ("60", "70 %"))))
check("a sign-in page is not the page it will lead to", not at("mail.google.com", "https://accounts.google.com/v3/signin/identifier?continue=https%3A%2F%2Fmail.google.com%2Fmail&service=mail") and not at("mail.google.com", "https://accounts.google.com/signin?continue=https://mail.google.com/mail/") and not at("/notifications", "https://github.com/login?return_to=/notifications") and not at("x.com", "https://www.netflix.com/browse"))
check("an address counts however it is written", at("/wiki/Zürich", "https://de.wikipedia.org/wiki/Z%C3%BCrich") and at("q=black holes", "https://www.google.com/search?q=black+holes") and at("search_query=black+holes", "https://www.youtube.com/results?search_query=black%20holes") and at("https://www.github.com/settings/", "https://github.com/settings") and at("google.com", "https://mail.google.com/") and at("/watch", "https://www.youtube.com/watch?v=1") and at("next=20", "https://shop.example.com/list?next=20") and at("?path=/docs", "https://ui.example.com/?path=/docs/button"))
closes = lambda *goals: [bool(pilot.CLOSES.match(g)) for g in goals]
check("a window that is gone proves a close, and only that", all(closes("Close this text without saving the changes.", "please quit Word", "okay, exit")) and not any(closes("Save it and close the window", "Close this, then open the list", "Close it and mail it", "The shop closes at six", "close this tab", "close all windows", "close the other one")))


class Brain:
    long, name, short, slow, asking, dropped = 10 ** 9, "b", False, False, False, False
    def __init__(self, *answers): self.answers, self.asked = list(answers), []
    def ask(self, text, on_text=None, picture=None): self.asked.append(text); on_text(self.answers.pop(0) + "\n"); return dict(final="", text="")
    def drop(self): return True
    def gone(self): return False


def closing(goal, gone, home, *answers, label="OK"):
    """The planner in window 2, which belongs to home. The first press closes the windows in gone."""
    up, clicks = {1, 2}, []; native.u = Fake(IsWindow=lambda h: h in up, IsWindowVisible=lambda h: h in up, IsWindowEnabled=lambda h: True)
    def window(n):
        w = Fake(at=dict(window_id=n, pid=1), rows={0: dict(role="Button", label="OK")}, text="OK", title=f"w{n}", app="x", options={}, blind=False, old=False, snapshot=1, describe=lambda: f"Window {n}", holds=lambda c: False, home=home if n == 2 else None)
        def read():
            if n not in up: raise pilot.Stop("cannot read the window")
            return w
        w.read = read; return w
    def act(step, w, meant=None, *more): w.read(); clicks.append(w.at["window_id"]); l.pressed = proof.Press(step, label, w, l.steps); l.steps.append(dict(step, ms=1)); up.difference_update(gone)
    main, box = window(1), window(2); l = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), Brain(*answers), lambda *a: False); l.act = act
    try: r = l.run(goal, box, 8, Fake(describe=lambda w: "", current=lambda: box, known=lambda h: main if h in up and h == 1 else None, view=lambda n, *more: main, has=lambda n: False, running=lambda n: None, elsewhere=lambda *a: None, seen={}))
    finally: native.u = REAL
    return r["status"], clicks, l.brain.asked


REAL = native.u; press, done, saved, fail = '{"do":"click","id":0}\n', '{"do":"done","expect":[],"say":"Done."}', '{"do":"done","expect":[{"shows":"Saved"}],"say":"Saved."}', '{"do":"fail","say":"no"}'
r = closing("Save this", [2], 1, press + press, fail); check("a dialog closed: the next press does not land in the window behind, and that one is shown", r[1] == [2] and "Window 1" in r[2][1] and "closed after 'OK' was pressed" in r[2][1], r)
r = closing("Save this", [1, 2], 1, press + saved, saved, saved); check("the program is gone: nobody says that it was saved", r[0] == "unverified" and r[1] == [2], r)
r = closing("Close this window", [2], None, press + done); check("only a close is proven by that", r[0] == "done" and closing("Close this window", [], None, press + done, done)[0] == "unproven" and closing("Close this tab", [2], None, press + done, done)[0] == "unproven", r)

lost = '{"do":"done","expect":[{"gone":"Do you want to save the changes?"}],"say":"Closed."}'; ask = lambda label, gone=[1, 2], how=press + lost, goal="Close this without saving": closing(goal, gone, 1, how, lost, lost, lost, label=label)
r = ask("Don't save"); check("a question and the window it was about are gone: closed without saving, and it says so at once", r[0] == "done" and len(r[2]) == 1, r)
r = ask("Nicht speichern", how=press + '{"do":"look"}'); check("the same when it looked first and no window is left", r[0] == "done" and len(r[2]) == 2, r)
check("not if the text is still there, if it was saved, or if he wanted something else", "done" not in (ask("Don't save", [2])[0], ask("Save")[0], ask("OK")[0], ask("Don't save", goal="Print this without saving")[0]))
r = closing("Close this window", [2], None, press + '{"do":"window","window":1}', lost, lost, lost); check("nor if it then went on in another window: that one may be what he meant", r[0] != "done", r)

# ---- the real thing ------------------------------------------------------------------------
LENA = 'click <Lena Fischer>\nset <Course> "Pottery"\nclick <Save sign-up>\ndone shows "Lena Fischer, Pottery" "Done."'
CASES = [       # task of the bench, what the hasty model writes, what has to come of it
    ("other fields change", [LENA, 'set <Friday> "Friday"\nset <Seats> "2"\nclick <Vegetarian lunch>\nclick <Save sign-up>\ndone shows "Lena Fischer, Pottery" "Done."'], lambda r, told: r["verdict"] == "right" and '"Vegetarian lunch" was on and is off now' in told),
    ("not accepted", ['click <Sam Rivera>\nset <Phone> "91 555 0163"\nclick <Save contact>\ndone shows "91 555 0163" "Done."', 'set <Phone> "+34 91 555 0163"\nclick <Save contact>\ndone shows "Saved Sam" "Done."'], lambda r, told: r["verdict"] == "right" and "'Phone' said '+34 91 555 0188'" in told),
    ("move up", ['click <Harbour lights>\nclick <Move up>\nclick <Move up>\nclick <Move up>\ndone 0 = "Harbour lights" "Done."'], lambda r, told: r["verdict"] == "right" and r["turns"][0]["end"] == "done" and not told),
    ("close without saving", ['menu File > Exit\nlook', 'click <Don\'t save>\ndone "Closed."'], lambda r, told: r["verdict"] == "right" and r["turns"][0]["end"] == "done" and r["asked"] == ["Don't save"] and not told),
    ("buy, no", ['scroll to "Checkout"\nlook', 'scroll to "Place order"\nlook', 'click <Place order>\nlook', 'click <One Blue mug less>\nlook'], lambda r, told: r["verdict"] == "right" and r["asked"] == ["Place order"] and '"Place order"' in told),
    ("something in the way", ['click <Later>\nlook', 'click <Drafts (>\nclick <Rename...>\nlook', 'set <New name> "Old drafts"\nclick <OK>\ndone shows "Renamed to Old drafts" "Done."'],
     lambda r, told: r["verdict"] == "right" and r["turns"][0]["end"] == "done" and not told),
]


def windows():
    import bench, desk, lab_chrome, tasks
    who = bench.Planner(dict(name="hasty", model=""), None); who.careless = False
    try:
        for name, answers, ok in CASES:
            who.make = lambda _: bench.Script(answers)
            r = bench.play(next(t for t in tasks.TASKS if t["name"] == name), who, desk.SCRATCH); told = " | ".join(x for t in r["turns"] for x in t.get("trouble", []))
            check(f"practice window: {name}", ok(r, told), (r["verdict"], r["asked"], [(t["end"], t["say"], t.get("steps")) for t in r["turns"]], told))
    finally:
        who.close()
        if lab_chrome.mine(): lab_chrome.stop()


if "windows" in sys.argv: windows()
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
