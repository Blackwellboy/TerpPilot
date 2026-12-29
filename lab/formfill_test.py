"""A form, field by field (formfill.py): what the words mean, what is said about each field, what is filled in and read back, and the way through a whole form.

    python lab/fields_test.py       with stand-ins for the page, the classic window and the voice. What fills in is the real TerpPilot.act, down to the last step before the page
"""
from here import LAB, ROOT
import sys, threading, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import formfill, gaming, page, reflex
from pc import Trouble
from pilot import No, TerpPilot, Unsure
bad = []
formfill.page.client = lambda: Fake(ControlViewWalker=Fake(GetParentElement=lambda el: None))
gaming.closed = lambda hwnd, *a, **k: None


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else str(more)[:700], flush=True); ok or bad.append(what)


# ---- stand-ins ------------------------------------------------------------------------
class El:
    """A control as Windows gives it. It counts who asks for what."""
    def __init__(self, page_, id, **knows): self.page, self.id, self.knows = page_, id, knows
    def GetCurrentPropertyValue(self, what): return self.knows.get({formfill.REQUIRED: "must", formfill.ERRORS: "about", formfill.POSITION: "nth", page.VALUE: "value"}.get(what))
    def GetCachedPropertyValue(self, what): return self.knows.get("shut", False)
    def SetFocus(self): self.page.focus = self.id
    CurrentHasKeyboardFocus = property(lambda self: self.page.focus == self.id)


class Page:
    """A form in a browser. slips: ids that take nothing; steps: what was done to it."""
    app, painted, blind, canvas, title, asks, doc, hasty, cleared, labels = "chrome.exe", {}, False, None, "Sign up", "", None, False, "", []
    def __init__(self, *rows, url="https://forms.example/a", options=None):
        self.at, self.url, self.options, self.focus, self.done, self.slips, self.after, self.tabs, self.snapshot, self.reads = dict(window_id=7, pid=0), url, options or {}, None, [], set(), None, [], True, []
        self.body = []
        for n, r in enumerate(rows, 1):
            role, label, more = (*r, {})[:3]; more = dict(more); own = {k: more.pop(k) for k in ("must", "about", "nth", "shut") if k in more}; y = 40 * n
            self.body.append({**dict(id=n, role=role, label=label, value="", enabled=True, selected=False if role in ("CheckBox", "RadioButton") else None, web=True, hint="", at=(300, y, 600, y + 24), is_password=False, filled=False, wrong=False, el=El(self, n, **own)), **more})
    def tap(self, *a): raise AssertionError("pressed by hand")
    def read(self):
        for r in self.body: r["focused"] = r["id"] == self.focus
        self.rows = {r["id"]: r for r in self.body if r["role"] != "Text"}; self.text = "\n".join(f"{r['label']}\n{r['value']}" for r in self.body); return self
    recent = steady = lambda self, *a: self.read()
    def value_of(self, r): self.reads.append(r["label"]); return next((x["value"] for x in self.body if x["id"] == r["id"]), "")
    def stir(self): pass
    def cursor(self): return next((r for r in self.body if r["focused"]), None)
    his = staticmethod(page.Page.his)
    def around(self, id): return "", False
    def whose(self, id, alone=True): return ""
    def signature(self, step): return self.url, step.get("id")
    def row(self, label): return next(r for r in self.body if r["label"] == label)
    def play(self, me, step, window, row):
        """What the browser would do."""
        r = next(x for x in self.body if x["id"] == step["id"]); self.done.append((step["do"], r["label"], step.get("value")))
        if r["id"] not in self.slips:
            if step["do"] == "set": r["value"] = step["value"]
            elif r["role"] == "RadioButton":
                for x in self.body: x["selected"] = x is r if x["role"] == "RadioButton" and x["enabled"] and abs(x["id"] - r["id"]) < 4 else x["selected"]
            else: r["selected"] = not r["selected"]
        self.after and self.after(r); return dict(ok=True, ms=1, text="")


class Mouth:
    def __init__(self): self.said, self.saying = [], []
    def say(self, text): self.said.append(text)
    def hush(self): self.saying = []
    def go_on(self): self.said.append("(goes on)")


class Thread:                                           # the walk is told line by line here, so nothing runs beside it
    def __init__(self, target=None, args=(), daemon=None): self.go = target, args
    def start(self): self.go[0].__name__ == "work" or self.go[0](*self.go[1])


formfill.threading = Fake(Thread=Thread, RLock=threading.RLock)


def desk(window, yes=True):
    asked, modes = [], []
    s = Fake(state="live", alone=True, mouth=None, mode="", pending=None, stilled=0.0, no_ears=lambda: None, ears=Fake(whole=False, longest=5, apart=None, peak=.1, talking=False), voice=Mouth(), stops=0)
    def approve(what, chosen="", *a): asked.append((what, s.mode)); return yes
    L = TerpPilot(None, None, approve); L.window = window; L.spoken = "go through this form with me"; L.on_page = lambda step, w, row: window.play(L, step, w, row); L.steps, L.waited, L.focus_ms = [], 0, 0; L.past.begin()
    s.terppilot, s.set_mode = L, lambda to, line="", sub=None: (setattr(s, "mode", to), modes.append((to, line)))
    host = Fake(s=s, terppilot=L, private=lambda: setattr(s, "hush", True), push=lambda **m: None, log=lambda *a, **k: print("      log", a, k), said="", asked="", draw=Fake(touch=lambda *a, **k: None, untouch=lambda: None)); L.host = host
    host.addons = {}; f = formfill.Fields(host); s.stop = lambda: (setattr(s, "stops", s.stops + 1), setattr(L, "halted", True), f.stop()); f.asked_, f.modes = asked, modes; return f, s, L


def ask(f, window, text):
    """One request, as it comes from him. Gives what he is told."""
    step = f.quick(reflex.plain(text), window)
    if not step: return "(nothing)"
    try: return f.serve(step, window) or f.outcome
    except (Trouble, Unsure, No) as e: return f"{type(e).__name__}: {e}"


def tell(f, *lines):
    out = []
    for text in lines: n = len(f.walk.voice.said); f.walk.take(text); out += f.walk.voice.said[n:]
    return out


T, E, C, D, R, B = "Text", "Edit", "CheckBox", "ComboBox", "RadioButton", "Button"
def signup(**more):
    return Page((E, "Search this site"), (E, "Full name *"), (E, "E-mail address", dict(must=True)), (E, "Mobile number"), (D, "Country", dict(value="Please select")), (T, "Size"), (R, "Small", dict(nth=1)), (R, "Medium", dict(nth=2)), (R, "Large", dict(nth=3)),
                (C, "Newsletter"), (E, "Password", dict(is_password=True, must=True)), (E, "Comments (optional)"), (B, "Submit"), options={5: ["Please select", "Chile", "Peru", "New Zealand"]}, **more)


def meanings():
    f, s, L = desk(signup()); w = signup(); q = lambda t: f.quick(reflex.plain(t), w) or {}
    for act, lines in dict(next="Next field.|go to the next field|the next field please", previous="previous field|go back to the previous field|the field before that|back one field", what="what's in this field|What is in this field?|read this field|what does this field say",
                           clear="clear this field|empty this field|Clear the field, please", tick="tick it|Tick that box|check this box|tick the newsletter box", untick="untick it|uncheck the newsletter checkbox", choices="what are the choices|What are my options?|what can I choose here|read me the options",
                           empty="what is still empty|what's still empty|which fields are empty|what do I still have to fill in", wrong="what's wrong with the form|what is wrong with this form|why won't the form go through|read me the errors",
                           go="go to the phone number field|jump to the email box|put the cursor in the name field", walk="Go through this form with me|walk me through this form|help me fill in this form|fill out this form with me", first="first field|go to the first field", last="go to the last field").items():
        for t in lines.split("|"): check(f"{act}: {t}", q(t).get("act") == act, q(t))
    check("the name of the field", q("go to the phone number field").get("name") == "phone number" and q("tick the newsletter box").get("name") == "newsletter")
    f.host.asked = "Let's fill in this form"; check("let's fill in this form", q("Let's fill in this form").get("act") == "walk"); f.host.asked = ""
    for t in ("next", "next song", "the next field trip is on Monday", "previous", "field", "fields", "tick", "tick tock", "tick it off my list", "check it", "check the weather", "check it out", "clear", "clear the screen", "clear this up", "empty the recycle bin", "empty the dishwasher", "what is empty about it",
              "what are the choices I made in life", "what's wrong with you", "what's wrong with the printer", "why won't it print", "fill in this form", "fill in the form with my address", "go to youtube", "go to the shop", "choose the third one", "the third one", "option two", "choose blue", "the second one please", "last", "back",
              "send the form", "submit the form", "go through this mail with me", "walk me through this", "what is in the box", "what's in this folder", "I still have to fill in the form", "don't clear this field", "don't tick it", "she said tick it and", "write next field", "what is still open", "go to the field and", "skip", "yes", "Ada Lovelace"):
        check(f"left alone: {t}", not q(t), q(t))
    f.walk.on = True; check("on the way through a form its own words are nobody's request", not q("next field")); f.walk.on = False


def names():
    has = ["Full name", "E-mail address", "Mobile number", "Work e-mail", "Date of birth", "Postcode", "Last name", "Company name"]; get = lambda t: [has[i] for i in formfill.fits(t, has)]
    for t, want in {"email": ["E-mail address"], "phone number": ["Mobile number"], "telephone": ["Mobile number"], "birthday": ["Date of birth"], "zip code": ["Postcode"], "surname": ["Last name"], "work email": ["Work e-mail"], "company": ["Company name"], "name": ["Full name", "Last name", "Company name"], "colour": [], "the": []}.items(): check(f"which field: {t}", get(t) == want, get(t))
    some = ["First class", "Second class", "New Zealand", "Yes", "No"]
    for said in ("option 0", "choice zero", "pick option number zero", "select choice 0"):
        check(f"zero is outside the choices: {said}", formfill.chosen(said, some) == [])
    check("a real option zero label", formfill.chosen("option 0", ["Option 0", "Other"]) == ["Option 0"])
    check("a real option zero label with a verb", formfill.chosen("choose option 0", ["Option 0", "Option 1", "Other"]) == ["Option 0"])
    check("option one is the first", formfill.chosen("option 1", some) == some[:1])
    for t, want in {"first class": ["First class"], "the third one": ["New Zealand"], "option two": ["Second class"], "the last one": ["No"], "new zealand please": ["New Zealand"], "class": ["First class", "Second class"], "yes please": ["Yes"], "nope": ["No"], "the tenth one": [], "Peru": []}.items(): check(f"which choice: {t}", formfill.chosen(t, some) == want, formfill.chosen(t, some))
    colours = ["Blue", "Red", "Not applicable"]
    for text in ("not the blue one", "anything but blue", "neither red nor blue", "don't choose red", "except red", "skip the blue one", "can't choose blue", "don't pick the not applicable one", "not applicable, blue"):
        check(f"no guess from an exclusion: {text}", formfill.chosen(text, colours) == [], formfill.chosen(text, colours))
    for text, answer in (("the blue one please", "Blue"), ("not applicable", "Not applicable"), ("choose not applicable", "Not applicable"), ("not applicable please", "Not applicable"), ("the not applicable one", "Not applicable"), ("no the blue one", "Blue")):
        check(f"still a choice: {text}", formfill.chosen(text, colours) == [answer])
    as_ = lambda label, text, role="Edit": formfill.shape(text, Fake(name=label, row=dict(role=role, hint="")))
    for (label, text), want in {("E-mail address", "Ada at home dot example."): "ada@home.example", ("Email", "ada_l@home.example"): "ada_l@home.example", ("Email", "ada underscore l at my dash home dot example"): "ada_l@my-home.example", ("Email", "the same as before"): "the same as before", ("Phone", "555 12 34."): "5551234", ("Mobile number", "plus four four seven seven"): "+4477",
                                ("Mobile number", "five five five oh one"): "55501", ("Phone", "ask my office"): "ask my office", ("House number", "12 b"): "12 b", ("Full name", "Ada Lovelace."): "Ada Lovelace", ("Comments", "I like it. Thank you."): "I like it. Thank you.", ("Website", "www dot terp dot example"): "www.terp.example", ("Company", "Terp and Sons Ltd."): "Terp and Sons Ltd"}.items():
        check(f"{label}: {text}", as_(label, text) == want, as_(label, text))
    check("a number box", as_("Guests", "a hundred and five", "Spinner") == "105" and as_("Guests", "three people", "Spinner") == "3")


def one_by_one():
    w = signup(); f, s, L = desk(w)
    said = ask(f, w, "next field"); check("the first one: name, kind, required, empty; and the page's own search is no part of it", said == "Full name, text box, required, empty." and w.focus == 2, said)
    said = ask(f, w, "next field"); check("required as the page's code says it", said == "E-mail address, text box, required, empty.", said)
    said = ask(f, w, "previous field"), ask(f, w, "previous field"); check("back, and not further than the first", said[0].startswith("Full name") and said[1].startswith("That was the first field."), said)
    w.focus = 4; said = ask(f, w, "what's in this field"); check("he went on by himself: this field is where the keyboard is", said == "Mobile number, text box, empty.", said)
    said = ask(f, w, "go to the phone number field"), ask(f, w, "next field"); check("a drop-down with nothing chosen", said[1] == "Country, drop-down, nothing chosen.", said)
    check("the third one means nothing yet", ask(f, w, "choose the third one") == "(nothing)")
    said = ask(f, w, "what are the choices"); check("its choices, without Please select", said == "Country: The choices are: Chile, Peru and New Zealand.", said)
    said = ask(f, w, "choose the third one"); check("the third of what he heard", said == "Country: New Zealand." and w.done == [("set", "Country", "New Zealand")], (said, w.done))
    said = ask(f, w, "take Peru"); check("or by its name", said == "Country: Peru.", said); check("there is no ninth", "The choices are" in ask(f, w, "the ninth one"))
    said = ask(f, w, "next field"); check("a group of choices is one field, called by the words over it", said == "Size, 3 choices, nothing chosen. The choices are: Small, Medium and Large.", said)
    said = ask(f, w, "the second one"); check("chosen and read back", said == "Size: Medium." and w.row("Medium")["selected"], said); check("then it says so", "now Medium" in ask(f, w, "what's in this field"))
    said = ask(f, w, "next field"), ask(f, w, "tick it"), ask(f, w, "tick it"), ask(f, w, "untick it"); check("a tick box", said == ("Newsletter, tick box, not ticked.", "Newsletter is ticked now.", "Newsletter was ticked already.", "Newsletter is not ticked now."), said)
    said = ask(f, w, "tick the newsletter box"); check("by its name", said == "Newsletter is ticked now.", said); check("a box that is not there goes to the planner", ask(f, w, "check the lunch box").startswith("Unsure") and ask(f, w, "go to the football field").startswith("Unsure"))
    w.row("Mobile number")["value"] = "555"; ask(f, w, "go to the phone field"); said = ask(f, w, "clear this field"), ask(f, w, "clear this field"); check("emptied, and seen to be", said == ("Mobile number is empty now.", "Mobile number is empty already.") and w.done[-1] == ("set", "Mobile number", ""), said)
    said = ask(f, w, "what is still empty"); check("what is empty, the required ones first", said == "Still empty: Full name, E-mail address and Password, which are required, and also Mobile number and Comments.", said)
    w.slips = {4}; w.row("Mobile number")["value"] = "555"; said = ask(f, w, "clear this field"); check("one that keeps its text is never said to be empty", "did not take it" in said and "555" in said, said)
    check("undo knows what was filled in", len(L.past.done) > 4, len(L.past.done))
    p = Page((B, "Buy"), (T, "Hello")); g, *_ = desk(p); check("no form", ask(g, p, "next field") == "Trouble: I see no form here that can be filled in" and ask(g, p, "tick it").startswith("Unsure"))
    for t in ("what are the errors", "what's in this box", "which boxes are empty"): check(f"no form, so {t!r} is about something else", ask(g, p, t).startswith("Unsure"), ask(g, p, t))
    p = Page((E, "Email"), (E, "Name"), (E, "Email")); g, *_ = desk(p); a = ask(g, p, "go to the email field"), p.focus, ask(g, p, "go to the email field"), p.focus; check("two of one name: the second time the next one", (a[1], a[3]) == (1, 3), a)
    p = Page((R, "Yes", dict(nth=1)), (R, "No", dict(nth=2)), (R, "Car", dict(nth=1)), (R, "Bus", dict(nth=2))); g, *_ = desk(p); check("two groups behind each other", [len(x.rows) for x in formfill.Form(p).all] == [2, 2])
    p = Page((E, "Total", dict(shut=True)), (E, "Name", dict(enabled=False)), (E, "City")); check("what cannot be written in is no field", [x.name for x in formfill.Form(p).all] == ["City"])


def tick_recheck():
    # The site can reuse ids when replacing the whole list.
    for change in ("unchanged", "name", "list", "page", "tab", "hint", "unknown", "new receipt"):
        w = Page((C, "Lunch", dict(selected=True)), (C, "Apples"))
        w.tabs = [dict(id=9, selected=True)]
        def update(r):
            if len(w.done) != 1:
                r["selected"] = False
                return
            r["selected"] = None
            if change == "name": r["label"] = "Dinner"
            if change == "list": w.body[1]["label"] = "Pears"
            if change == "page": w.url += "#other"
            if change == "tab": w.tabs[0]["id"] += 1
            if change == "hint": r["hint"] = "for the other group"
            if change == "unknown": r.pop("selected")
            if change == "new receipt": r.update(label="Dinner", selected=False)
        w.after = update
        f, s, L = desk(w)
        said = ask(f, w, "untick the lunch box")
        ok = len(w.done) == 2 and said == "Lunch is not ticked now." if change == "unchanged" else len(w.done) == 1 and said.startswith("Trouble:")
        check(f"second press and proof need the original tick box: {change}", ok, (w.done, said))
    for answer in ("yes", "no"):
        w = Page((C, "Lunch", dict(selected=None)), (C, "Apples"))
        f, s, L = desk(w)
        ask(f, w, "go through this form with me")
        w.url += "#other"
        said = tell(f, answer)
        check(f"don't apply {answer} to a replacement form", not w.done and any("form" in x.lower() for x in said), (w.done, said))
        f.stop()
    for yes in (True, False):
        w = Page((C, "Accept the terms", dict(selected=None)), (E, "Name"))
        f, s, L = desk(w, yes)
        ask(f, w, "go through this form with me")
        said = tell(f, "yes")
        check(f"half tick still requires approval: {yes}", len(f.asked_) == 1 and len(w.done) == int(yes) and w.body[0]["selected"] is (True if yes else None), (w.done, said))
        f.stop()


def misheard():
    """The answer went in wrong, he hears it, and says so at the next field."""
    for t in ("undo", "undo it", "take that back", "change it back", "that's wrong", "no, that's wrong", "wrong", "that's not what I said", "that isn't right", "you got that wrong", "undo that"):
        for role in (E, C, D):
            w = Page((E, "Street"), (role, "Next one", dict(value="Please select") if role == D else {}), (E, "City"), options={2: ["Red", "Blue"]}); f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "Main Treat"); said = tell(f, t)
            check(f"{t!r} at the next field ({role}): back to the one before, and nothing goes into this one", w.done == [("set", "Street", "Main Treat")] and said and "It says: Main Treat." in said[-1], (said, w.done))
    w = Page((E, "Street", dict(value="Old Road")), (E, "City")); f, s, L = desk(w); ask(f, w, "go through this form with me"); said = tell(f, "that's wrong", "Main Street"); check("said about what stands in this one: it asks for the right words", said[0] == "What should it say?" and w.done == [("set", "Street", "Main Street")], (said, w.done))
    w = Page((E, "Comments"), (E, "City")); f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "The price is wrong"); check("a sentence with the word in it is an answer", w.done == [("set", "Comments", "The price is wrong")], w.done)
    w = Page((E, "Comments"), (E, "City")); f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "type that's wrong"); check("and with type in front it is one as well", w.done == [("set", "Comments", "that's wrong")], w.done)


def correction_context():
    # No Undo is needed for the page to switch while waiting for the answer.
    for role, label, answer, effect in ((E, "Street", "Main Street", ("set", "Street", "Main Street")),
                                        (C, "Receipt", "yes", ("click", "Receipt", None)),
                                        (D, "Period", "the second one", ("set", "Period", "Monthly"))):
        for change in ("account", "title", "choices", "same"):
            if change == "choices" and role != D: continue
            w = Page((T, "Account Alice"), (T, "Mail"), (role, label), (E, "City"), options={3: ["Weekly", "Monthly"]})
            w.title = "Account Alice"
            w.tabs = [dict(id=1, selected=True)]
            f, s, L = desk(w); ask(f, w, "go through this form with me")
            if change == "account": w.body[0]["label"] = "Account Bob"
            if change == "title": w.title = "Account Bob"
            if change == "choices": w.options[3][1] = "Daily"
            tell(f, answer)
            check(f"{label} answer stays with its prompt ({change})",
                  w.done == ([effect] if change == "same" else []) and f.busy() == (change == "same"), w.done)
            f.stop()
    for change in ("Text", "Heading", "title", "same"):
        for when in ("before", "after"):
            w = Page(("Heading" if change == "Heading" else "Text", "Account Alice"), ("Text", "Mail"), (E, "Street"), (E, "City"))
            w.title = "Account Alice"
            w.tabs = [dict(id=1, selected=True)]
            f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "Main Treat")
            for phase in ("before", "after"):
                if when == phase:
                    if change == "title": w.title = "Account Bob"
                    elif change != "same": w.body[0]["label"] = "Account Bob"
                if phase == "before": tell(f, "undo")
            if f.busy(): tell(f, "Main Street")
            expected = [("set", "Street", "Main Treat")]
            if change == "same": expected.append(("set", "Street", "Main Street"))
            check(f"same fields, account {change} {when} undo", w.done == expected and f.busy() == (change == "same"), w.done)
            f.stop()
    for instruction in ("undo", "that's wrong"):
        for change in ("same", "previous field", "page", "later tab", "later hint"):
            w = Page((E, "Street"), (E, "City")); w.tabs = [dict(id=4, selected=True)]
            f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "Main Treat")
            if change == "previous field": w.body[0]["label"] = "Company"
            if change == "page": w.url += "#other"
            tell(f, instruction)
            if change == "later tab": w.tabs[0]["id"] = 5
            if change == "later hint": w.body[0]["hint"] = "Billing address"
            if f.busy(): tell(f, "Main Street")
            expected = [("set", "Street", "Main Treat")]
            if change == "same": expected.append(("set", "Street", "Main Street"))
            check(f"{instruction}: correction stays with the original field ({change})",
                  w.done == expected and (f.busy() if change == "same" else not f.busy() and "form changed" in s.voice.said[-1]), (w.done, s.voice.said))
            f.stop()
    w = Page((D, "Frequency", dict(value="Weekly")), (E, "Name"), options={1: ["Weekly", "Monthly"]})
    f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "that's wrong", "Monthly")
    check("correcting the filled drop-down stays there", w.done == [("set", "Frequency", "Monthly")], w.done); f.stop()
    for cmd in ("that's wrong", "undo"):
        w = Page((D, "Frequency", dict(value="Weekly")), (E, "Name"), options={1: ["Weekly", "Monthly"]})
        f, s, L = desk(w); ask(f, w, "go through this form with me")
        if cmd == "undo": tell(f, "skip")
        tell(f, cmd)
        w.options[1][1] = "Daily"
        tell(f, "the second one")
        check(f"{cmd}: a number cannot pick a replacement choice", not w.done and w.body[0]["value"] == "Weekly", (w.done, s.voice.said))
        f.stop()
    w = Page((C, "News", dict(selected=None)), (E, "Name"))
    f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "yes", "undo")
    check("undo revisits a partly ticked box without another press", f.walk.now.name == "News" and len(w.done) == 1 and w.body[0]["selected"] is True, w.done)
    tell(f, "no"); check("an explicit correction changes just that box", len(w.done) == 2 and w.body[0]["selected"] is False and not w.body[1]["value"], w.done); f.stop()


def classic():
    """A normal window: its controls get new numbers with every look, and nothing in it says what is required but the name."""
    class Window:
        app, title, blind, painted, options, text = "app.exe", "Order", False, {}, {}, ""; at = dict(window_id=9, pid=0)
        def __init__(self): self.n, self.kept, self.done = 0, [dict(role="Group", label="Size"), dict(role=R, label="Small", selected=False, up=0), dict(role=R, label="Large", selected=True, up=0), dict(role=E, label="Name:", value="Ada"), dict(role=D, label="Course", value="Art"), dict(role=E, label="", value="Art", up=4), dict(role=C, label="Lunch", selected=False)], []
        def read(self):
            self.n += 10; self.rows = {self.n + i: dict({k: v for k, v in r.items() if k != "up"}, enabled=True, **(dict(parent_index=self.n + r["up"]) if "up" in r else {})) for i, r in enumerate(self.kept)}; return self
    w = Window(); form = formfill.Form(w); check("a classic window: groups by their frame, no part of a drop-down by itself", [(x.name, x.kind) for x in form.all] == [("Size", "choice"), ("Name", "text"), ("Course", "list"), ("Lunch", "tick")], [(x.name, x.kind) for x in form.all])
    key = form.all[1].key; check("the same field after another look", form.read().find(key).name == "Name" and form.find(key).row["id"] == 23, form.find(key))
    f, s, L = desk(w); L.act = lambda step, window: w.done.append((step["do"], window.rows[step["id"]]["label"]))
    said = ask(f, w, "next field"), ask(f, w, "next field"), ask(f, w, "next field"); check("it remembers where he is when the window does not say", [x.split(",")[0] for x in said] == ["Size", "Name", "Course"] and "It says: Ada." in said[1], said); check("only a text box is clicked for it", w.done == [("click", "Name:")], w.done)
    w.kept[-1]["selected"] = None
    said = ask(f, w, "next field"); check("a half-ticked box in a classic window says partly ticked", "partly ticked" in said, said)
    w.done.clear()
    def flip_classic(step, window):
        r = window.rows[step["id"]]; w.done.append((step["do"], r["label"]))
        for k in w.kept:
            if k["label"] == r["label"]: k["selected"] = {None: True, True: False, False: None}[k["selected"]]
    L.act = flip_classic
    said = ask(f, w, "untick the lunch box"); check("a half-ticked box in a classic window is clicked off, not skipped", said == "Lunch is not ticked now." and w.kept[-1]["selected"] is False and len(w.done) == 2, (said, w.kept[-1]["selected"], w.done))
    w.kept[-1]["selected"] = True; w.done.clear()
    def flip_three(step, window):
        r = window.rows[step["id"]]; w.done.append((step["do"], r["label"]))
        for k in w.kept:
            if k["label"] == r["label"]: k["selected"] = {True: None, None: False, False: True}[k["selected"]]
    L.act = flip_three
    said = ask(f, w, "untick the lunch box"); check("a 3-state box going through partly ticked finishes unticking", said == "Lunch is not ticked now." and w.kept[-1]["selected"] is False and len(w.done) == 2, (said, w.kept[-1]["selected"], w.done))
    w.kept[-1].pop("selected"); w.done.clear()
    said = ask(f, w, "untick the lunch box")
    check("an unreadable classic box is not confirmed off", not w.done and said.startswith("Trouble:"), (w.done, said))


def his_alone():
    w = Page((E, "Card number", dict(value="4111 1111 1111 1111")), (E, "Expiry date", dict(value="09/31")), (E, "Security code"), (E, "PIN", dict(value="0420")), (E, "Password", dict(is_password=True, filled=True)), (E, "Account", dict(value="99", hint="cc-number")), (C, "I'm not a robot"), (E, "Name on card", dict(value="Ada")))
    f, s, L = desk(w); told = [ask(f, w, "next field")] + [ask(f, w, "next field") for _ in range(7)]
    check("a card, a code and a password: only whether something is in there", all("box for you alone" in x for x in told[:7]) and "box for you alone" not in told[7] and not any(re_ in " ".join(told) for re_ in ("4111", "09/31", "0420", "99")), told)
    check("and it was not even read", set(w.reads) <= {"Name on card"}, w.reads); check("filled or empty", "Something is in it" in told[0] and "It is empty" in told[2] and "Something is in it" in told[4], told)
    ask(f, w, "go to the card number field"); check("not emptied for him", ask(f, w, "clear this field").startswith("Trouble: that one is yours") and not w.done)
    ask(f, w, "go to the robot field"); check("nor is that he is human ticked for him", not w.done and ask(f, w, "tick it")[:6] in ("Unsure", "Troubl") and not w.done, w.done)
    p = Page((E, "Passport number", dict(value="X1")), (E, "Expiry date", dict(value="2031"))); g, *_ = desk(p); check("a passport has an expiry date too, and that is no secret", "2031" in ask(g, p, "last field"))
    f, s, L = desk(w); L.host = f.host; f.serve(dict(do="field", act="walk"), w); said = tell(f, "4111 1111 1111 1111", "my code is 0420", "skip"); check("on the way: what he says there is not typed, not repeated", not w.done and not any("4111" in x or "0420" in x for x in said[:2]) and "yours" in said[0], said); check("and stands in no log", f.walk.held)


def faults():
    w = Page((T, "There were 2 errors"), (E, "Name", dict(wrong=True, about="Please enter your name")), (E, "Email", dict(value="ada")), (T, "This is not a valid email address"), (E, "Nickname"), (T, "At least 8 characters"), (E, "City", dict(wrong=True)))
    f, s, L = desk(w); said = ask(f, w, "what's wrong with the form"); check("what the page says about each field, and hints are none of it", said == "There were 2 errors. Name: Please enter your name. Email: This is not a valid email address.", said)
    check("and he is at the first one", ask(f, w, "what's in this field").startswith("Name"))
    w = signup(); f, *_ = desk(w); said = ask(f, w, "what's wrong with the form"); check("no complaint: then what is empty", said.startswith("I see no complaint on this page. Still empty: Full name"), said)


def through():
    w = signup(); f, s, L = desk(w); ask(f, w, "go through this form with me"); v = s.voice.said
    check("it begins with how many, and the first", v[-1] == "8 fields. Say the answer, skip, back or stop. Full name, text box, required, empty." and s.mode == "count" and f.busy() and s.ears.whole, v)
    said = tell(f, "Ada Lovelace."); check("the answer goes in, is said back, and the next one comes", w.row("Full name *")["value"] == "Ada Lovelace" and said == ["Ada Lovelace. E-mail address, text box, required, empty."], said)
    said = tell(f, "ada at home dot example", "555 123 456"); check("an address and a number as they are written", w.row("E-mail address")["value"] == "ada@home.example" and w.row("Mobile number")["value"] == "555123456" and said[1].startswith("5 5 5 1 2 3 4 5 6. Country, drop-down"), said)
    check("a drop-down says its choices", "The choices are: Chile, Peru and New Zealand." in said[1], said); said = tell(f, "Spain", "the third one"); check("one that is not there, then one that is", said[0].startswith("That is not one of them.") and w.row("Country")["value"] == "New Zealand" and said[1].startswith("New Zealand. Size, 3 choices"), said)
    said = tell(f, "medium", "back", "leave it"); check("a choice; back says what is chosen; leave it goes on", w.row("Medium")["selected"] and "now Medium" in said[1] and said[2].startswith("Newsletter"), said)
    said = tell(f, "maybe later", "yes please"); check("a tick box wants yes or no", said[0] == "Yes or no?" and w.row("Newsletter")["selected"] and "yours to fill in" in said[1], said)
    n = len(w.done); said = tell(f, "back", "no"); check("no takes the tick away", not w.row("Newsletter")["selected"] and len(w.done) == n + 1, said)
    said = tell(f, "next", "what is still empty"); check("in the middle: what is empty", said[1].startswith("Still empty: Password, which is required"), said)
    said = tell(f, "type skip"); check("the word itself, after type", w.row("Comments (optional)")["value"] == "skip", w.done[-1]); check("the end: what is empty, and that nothing was sent", "That was the form. Still empty: Password, which is required. It is not sent." in said[0] and s.mode == "" and not f.busy(), said)
    check("Submit was not pressed, nor Enter", {x[0] for x in w.done} <= {"set", "click"} and all(x[1] != "Submit" for x in w.done), w.done); check("the ears are given back", s.ears.whole is False and s.ears.longest == 5)
    w.row("Full name *")["value"] = "Ada"; f, s, L = desk(w); ask(f, w, "walk me through this form"); said = [s.voice.said[-1]] + tell(f, "no", "Grace Hopper", "back", "that's right"); check("one that is filled in: it says what stands there. No asks for another", "It says: Ada." in said[0] and said[1] == "What should it say?" and w.row("Full name *")["value"] == "Grace Hopper" and said[4].startswith("E-mail"), said)
    said = tell(f, "go to the comments field", "Submit the form"); check("submit is no order here: it is what he says in that field", all(x[1] != "Submit" for x in w.done) and w.row("Comments (optional)")["value"] == "Submit the form", w.done[-1])
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); f.walk.listen("Stop.", time.perf_counter()); check("stop ends it at once", s.stops == 1 and not f.busy() and s.mode == "" and "nothing was sent" in f.modes[-1][1], f.modes); tell(f)
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); w.slips = {2}; said = tell(f, "Ada"); check("a box that takes nothing: told, and it stays there", said[0].startswith("That did not go in") and f.walk.now.name == "Full name", said)
    said = tell(f, "hold on", "Ada Lovelace", "I'm back"); check("on hold nothing is filled in", len(w.done) == 1 and said[-1].startswith("Full name"), (w.done, said))
    w.after = lambda r: setattr(w, "body", Page((B, "Home"),).body); w.slips = set(); said = tell(f, "Ada"); said += tell(f, "Ada") if f.busy() else []; check("another page: it stops and says so", not f.busy() and "did not send" in said[-1], said)
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); s.voice.saying = ["x"]; f.walk.loud = .1; s.ears.peak = .02; f.walk.listen("text box required", 0); check("its own voice in the microphone is no answer", f.walk.phrases.empty() and s.voice.said[-1] == "(goes on)", s.voice.said)
    s.ears.peak = .1; f.walk.listen("Ada", 0); f.walk.phrases.put(("Lovelace.", 0)); text, _ = f.walk.phrases.get(); check("a breath in the middle of a name", f.walk.rest(text, f.walk.phrases, .05) == ("Ada Lovelace.", None)); f.walk.phrases.put(("skip", 0)); check("and an order behind it stays one", f.walk.rest("Ada", f.walk.phrases, .05) == ("Ada", ("skip", 0))); f.stop()
    f, s, L = desk(w := signup()); s.state = "idle"; check("without a call it cannot hear him", "press Talk first" in ask(f, w, "go through this form with me"))
    f, s, L = desk(w := signup()); L.risk = lambda step, window: "Type it in PowerShell"; check("not where each line needs a yes", "asking each time" in ask(f, w, "go through this form with me") and not f.busy())


def asks():
    for yes in (True, False):
        w = Page((C, "Accept the terms"), (R, "Keep my account", dict(nth=1)), (R, "Delete my account", dict(nth=2)), (E, "Name")); f, s, L = desk(w, yes)
        said = ask(f, w, "tick the terms box"); check(f"agreeing to something asks: {yes}", len(f.asked_) == 1 and "Accept" in f.asked_[0][0] and w.row("Accept the terms")["selected"] == yes and (yes or said.startswith("No")), (said, f.asked_))
        w = Page((C, "Accept the terms"), (R, "Keep my account", dict(nth=1)), (R, "Delete my account", dict(nth=2)), (E, "Name")); f, s, L = desk(w, yes); ask(f, w, "go through this form with me"); said = tell(f, "yes")
        check(f"on the way too, and his answer goes where it always goes: {yes}", len(f.asked_) == 1 and f.asked_[0][1] == "" and s.mode == "count" and s.ears.whole and w.row("Accept the terms")["selected"] == yes, (said, f.asked_)); check("and it goes on from there", ("choices" in said[-1]) == yes and ("left that one" in said[-1]) != yes, said)
        yes or tell(f, "skip"); said = tell(f, "delete my account"); check(f"a choice that deletes asks: {yes}", len(f.asked_) == 2 and "Delete" in f.asked_[1][0] and w.row("Delete my account")["selected"] == yes, (said, f.asked_)); f.stop()


def way_out():
    """He gets out of it however he says so, and nothing goes where he did not hear that it goes."""
    for t in ("I'm done", "quit", "exit", "that's enough", "stop the form", "stop filling in the form", "cancel the form", "leave the form", "let me out of here", "I want to stop"):
        f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); tell(f, t); check(f"out: {t}", not f.busy() and not w.done and s.mode == "", w.done)
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); s.stop = lambda: None; f.walk.listen("stop", time.perf_counter()); check("a stop that a job took for itself ends it as well", not f.busy())
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); L.halted = True; tell(f, "Ada"); check("hands that were stopped: it does not go on asking for nothing", not f.busy() and not w.done)
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); wrote = []; s.written, s.settled, s.pending = wrote.append, lambda *a: wrote.append("settled"), dict(x=1); f.walk.listen("yes", time.perf_counter(), typed=True); check("a yes in writing is no spoken one: it goes the way of all that is typed", wrote == ["yes"] and s.mode == "", wrote); s.pending = None; f.stop()
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); gaming.closed = lambda *a, **k: "That one is private"; n = len(w.reads); said = tell(f, "Ada"); gaming.closed = lambda *a, **k: None; check("private by now: not read, nothing in it", not f.busy() and not w.done and len(w.reads) == n and "private" in said[0], said)
    w = Page((E, "First name"), (E, "Email")); f, s, L = desk(w); ask(f, w, "go through this form with me"); w.body[0]["label"] = "Name of your bank"; said = tell(f, "Ada"); check("the same box is another field by now: asked anew", not w.done and said[0].startswith("The form changed. Name of your bank"), (w.done, said)); said = tell(f, "None"); check("and then it takes the answer", w.done == [("set", "Name of your bank", "None")], w.done); f.stop()
    w = Page((E, "First name"), (E, "Email")); f, s, L = desk(w); ask(f, w, "go through this form with me"); w.body[0]["label"] = "Card number"; said = tell(f, "4111 1111"); check("nor is a card number taken there", not w.done and "4111" not in said[0], said); f.stop()
    w = Page((D, "Status", dict(value="Open")), (D, "Colour"), (E, "Name"), options={1: ["Open", "Done"], 2: ["Red", "Green", "Blue"]}); f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "done", "the last one"); check("a choice that is called Done, and the last one of the choices", f.busy() and w.done == [("set", "Status", "Done"), ("set", "Colour", "Blue")], w.done); f.stop()
    w = signup(); w.row("Mobile number")["value"] = "555"; w.row("Full name *")["value"] = "Ada"; f, s, L = desk(w); ask(f, w, "go through this form with me"); said = tell(f, "clear the phone number field", "777 888"); check("clear another field: that one, not this one", w.row("Full name *")["value"] == "Ada" and w.done == [("set", "Mobile number", ""), ("set", "Mobile number", "777888")], (w.done, said)); f.stop()
    w = Page((E, "First name", dict(value="Ada")), (E, "Last name", dict(value="L")), (C, "News")); f, s, L = desk(w); said = ask(f, w, "clear the name field"); check("clear the name field, and there are two: neither", not w.done and "First name and Last name" in said, said)
    ask(f, w, "go to the first name field"); said = ask(f, w, "clear the name field"); check("  and at one of them it is that one, not the next", w.done == [("set", "First name", "")] and w.row("Last name")["value"] == "L", (w.done, said))
    w = Page((E, "Name", dict(value="Ada")), (E, "Name", dict(value="L")), (C, "News")); f, s, L = desk(w); said = ask(f, w, "clear the name field"); check("two of the very same name: neither", not w.done and "2 fields called Name" in said, (w.done, said))
    for on in (False, True):
        w = Page((C, "News", dict(selected=on)), (E, "Name")); f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "clear this field"); check(f"clear a box that is {'on: off' if on else 'off: it stays off'}", w.row("News")["selected"] is False and len(w.done) == on, w.done)
    for stuck in (False, True):
        w = Page((C, "All news", dict(selected=None)), (E, "Name")); f, s, L = desk(w)
        if stuck: w.after = lambda r: r.update(selected=None)
        said = ask(f, w, "go through this form with me"), tell(f, "clear this field"); on = w.row("All news")["selected"]
        check(f"a box that is partly ticked: {'it stays so, and he is told' if stuck else 'cleared, and that is seen'}", (on is None and f.walk.at == 0 and "did not take it" in " ".join(said[1])) if stuck else on is False and f.walk.at == 1, (said, on, f.walk.at, w.done)); f.stop()
    w = Page((C, "All news", dict(selected=None)), (E, "Name")); w.after = lambda r: r.update(selected=len(w.done) > 1); f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "the answer is no"); check("the answer is no, at one that is partly ticked and goes off at once: one press", w.row("All news")["selected"] is False and len(w.done) == 1 and f.walk.at == 1, (w.done, f.walk.at)); f.stop()
    for more in ((), ((C, "All news"),)):
        w = Page((C, "All news", dict(selected=None)), (E, "Name"), *more); w.after = lambda r: r.update(id=r["id"] + 50); f, s, L = desk(w); ask(f, w, "go through this form with me"); said = tell(f, "clear this field")
        check(f"the page draws it anew at every press{': and there are two of that name, so none is guessed' if more else ''}", len(w.done) == 1 if more else w.row("All news")["selected"] is False and len(w.done) == 2 and f.walk.at == 1, (said, w.done, f.walk.at)); f.stop()
    w = Page((C, "Select all", dict(selected=None)), (C, "Apples")); w.after = lambda r: (r.update(id=r["id"] + 50, selected=True), w.body[1].update(label="Pears")); f, s, L = desk(w); ask(f, w, "go through this form with me"); said = tell(f, "clear this field")
    check("another list with a box of the same name came up: that one is left alone", len(w.done) == 1 and w.row("Select all")["selected"] is True, (said, w.done)); f.stop()
    w = Page((E, "Email"), (E, "Name"), (E, "Email")); f, s, L = desk(w); ask(f, w, "go through this form with me"); tell(f, "go to the email field"); check("two of one name on the way: the next one", f.walk.at == 2, f.walk.at); f.stop()
    w = signup(); f, s, L = desk(w); ask(f, w, "go to the country field"); ask(f, w, "what are the choices"); f.noted("what are the choices", {}); check("the third one is of the choices", (f.quick("the third one", w) or {}).get("name") == "New Zealand"); f.noted("find me a restaurant", dict(steps=[dict(do="answer")])); check("something else was told since: the third one is of that", f.quick("the third one", w) is None)
    p = Page((R, "Yes", dict(nth=0)), (R, "No", dict(nth=0)), (R, "Yes", dict(nth=0)), (R, "No", dict(nth=0))); g, *_ = desk(p); ask(g, p, "next field"); said = ask(g, p, "the third one"); check("two choices of one name: none is guessed", not p.done and "2 choices called Yes" in said, (p.done, said))
    for n in ("Passwort", "Mot de passe", "Contrase\u00f1a", "Kartennummer", "Secret answer", "Mother's maiden name", "Enter the code we sent"): check(f"his alone: {n}", formfill.Form(Page((E, n), (E, "Name"))).all[0].his)
    for n in ("Postcode", "Promo code", "Country code", "Name", "Question"): check(f"not his alone: {n}", not formfill.Form(Page((E, n), (E, "Name"))).all[0].his)
    f, s, L = desk(w := signup()); ask(f, w, "go to the email field"); check("what stands in a form stays out of the logs", s.hush)


def in_the_app():
    """Through the program's own door: app.Session gives his words to whoever is on, and gets him out when that one is broken."""
    import io, app
    class Call(app.Session):
        def __init__(self, host): self.host, self.mode, self.alone, self.hush, self.lane, self.turn, self.file, self.sent, self.voice = host, "count", True, False, threading.RLock(), [], io.StringIO(), [], Fake(hush=lambda: None, know=lambda t: None)
        def push(self, **m): self.sent.append(m)
        def no_head(self): pass
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); got = []; f.host.formfill, f.host.broken = f, lambda *a: None; f.host.count = Fake(held=False, on=False, listen=lambda text, began, **k: got.append((text, k)), hush=lambda: got.append("hush"), stop=lambda: got.append("stop"))
    c = Call(f.host); c.counts("Ada", 5.0); c.counts("Grace", 6.0, typed=True); check("his words go to the walk", [f.walk.phrases.get(timeout=2) for _ in range(2)] == [("Ada", 5.0), ("Grace", 6.0)] and not got, got)
    c.log("here", text="Ada Lovelace"); c.log("said", text="Ada Lovelace. E-mail"); check("nothing of it stands in the log, nor does what is said back", "Ada" not in c.file.getvalue() and "(not kept)" in c.file.getvalue(), c.file.getvalue())
    c.log("step", text="Set Address to 12 Elm Street", ok=True, ms=5); check("nor the step that fills it in", "Elm" not in c.file.getvalue() and '"ok": true' in c.file.getvalue(), c.file.getvalue())
    c.before_it, c.dictation = "count", Fake(on=False); c.quiet_till = None; c.dictated("x"); check("he dictated in the middle: back to the form", c.mode == "count", c.mode)
    f.walk.listen = lambda *a, **k: 1 / 0; c.mode = "count"; c.counts("Ada", 7.0); check("a broken walk lets him go, and gives the ears back", not f.busy() and c.mode == "" and s.ears.whole is False and s.ears.longest == 5, (f.busy(), c.mode))
    c.mode = "count"; c.dictated("x"); check("it ended while he dictated: not back into it", c.mode == "", c.mode)
    c.mode = "count"; c.counts("mugs six", 8.0); check("without a walk they go to the count", got == [("mugs six", {})] and c.mode == "count", got); c.log("here", text="mugs six"); check("which may stand in the log", "mugs six" in c.file.getvalue())
    f.host.count.on = True; c.dictated("x"); check("back to the count too", c.mode == "count"); f.host.count.listen = lambda *a, **k: 1 / 0; c.counts("mugs", 9.0); check("a broken count lets him go as well", got[-1] == "stop" and c.mode == "", got)


def until(test, wait=6):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.01)
    return r


def by_itself():
    """The way it runs in the program: phrases come in, a thread takes them, and somebody else's question comes in between."""
    f, s, L = desk(w := signup()); ask(f, w, "go through this form with me"); threading.Thread(target=f.walk.work, args=(f.walk.phrases,), daemon=True).start()
    f.walk.listen("Ada", time.perf_counter()); f.walk.listen("Lovelace.", time.perf_counter()); check("two phrases, one name", until(lambda: w.row("Full name *")["value"] == "Ada Lovelace") and until(lambda: s.voice.said[-1].startswith("Ada Lovelace. E-mail")), (w.done, s.voice.said))
    s.pending = dict(x=1); check("a question of somebody else: his words go to it", until(lambda: s.mode == "") and f.walk.on, s.mode); n = len(s.voice.said); s.pending = None; check("and then the field is asked again", until(lambda: s.mode == "count" and len(s.voice.said) > n) and s.voice.said[-1].startswith("E-mail"), s.voice.said[-2:])
    said = []; s.pending, s.settled = dict(x=1), lambda text, began: said.append(text); f.walk.listen("yes", time.perf_counter()); check("nor is a yes to it ever written into the form", said == ["yes"] and not w.row("E-mail address")["value"], said); s.pending = None; f.stop(); check("over", s.mode == "" and not f.walk.on)


if __name__ == "__main__":
    meanings(); names(); misheard(); correction_context(); one_by_one(); classic(); tick_recheck(); his_alone(); faults(); through(); asks(); way_out(); by_itself(); in_the_app()
    print("all good" if not bad else f"{len(bad)} wrong: {bad}"); sys.stdout.flush(); __import__("os")._exit(bool(bad))
