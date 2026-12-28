"""PDF forms: which blanks there are, what goes into them, the copy, and his signature (pdfform.py, pdfpage.py, pdfink.py). Made-up forms and people only.

    python lab/pdfform_test.py [facts paper form sign bad app]      no model, no window. Windows' own PDF engine draws what was written, and the drawing is looked at
    python lab/aside.py lab/pdfform_test.py chrome                  the form open in a test Chrome on the hidden desktop: filled in, shown, corrected, shown again
    python lab/pdfform_test.py claude                               the real model decides what goes where: two forms, once
"""
import io, json, os, shutil, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as Fake
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
PART = sys.argv[1:] or ["facts", "paper", "form", "sign", "bad", "app"]
if "app" in PART: import forget_test                            # it puts its stand-ins in place before the app is loaded
import desk, host as hosts, pilot, pc, pdf_pages as made, pdfform, pdfpage, pypdf, system, undo
from PIL import Image, ImageChops
OUT = Path(os.environ.get("TERPPILOT_OUT") or desk.SCRATCH) / f"pdfform-test-{os.getpid()}"; good, bad = 0, 0
May, Files = pypdf.constants.UserAccessPermissions, next(c for c in system.System.__mro__ if c.__module__ == "system")          # the real one, also when forget_test has its own in place


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:900]}", flush=True)


def refused(f, *a, **k):
    try: return "NOT REFUSED: " + str(f(*a, **k))
    except (pc.Trouble, PermissionError, pilot.Stop) as e: return f"{type(e).__name__}: {e}"


class Brain:
    """Answers with what it was told to, and keeps the question. say: {words of a blank, or its number: (value, where from)}."""
    def __init__(self): self.say, self.asked, self.raw = {}, [], None
    def ask(self, text, on_text=None, picture=None):
        self.asked.append(text); rows = {r.split("] ", 1)[1].split(": ")[0].split(" / ")[0]: int(r[1:].split("]")[0]) for r in text.split("THE BLANKS:\n")[1].split("\n\nWHAT IS KNOWN")[0].split("\n")}
        return dict(final=self.raw or "Here:\n" + json.dumps([{"n": rows.get(k, k), "value": v, "from": f} for k, (v, f) in self.say.items()], ensure_ascii=False))
    def drop(self): pass
    close = drop


class Room:
    """The real host with this part and the real files part, over a folder of its own."""
    def __init__(self, name):
        self.home, self.asked, self.opened, self.yes, self.turned, self.notes, self.windows = OUT / name, [], [], True, [], [], {}; shutil.rmtree(self.home, ignore_errors=True)
        for f in ("downloads", "documents", "data"): (self.home / f).mkdir(parents=True)
        self.l = pilot.TerpPilot(None, None, lambda *a: False)
        self.s = Fake(push=lambda **k: None, log=lambda *a, **k: None, approve=self.approve, hands=None, desktop=Fake(view=lambda n: self.windows[n], front=None), data=self.home / "data", terppilot=self.l, hush=False, recent=[],
                      notes=Fake(all=lambda: self.notes, fit=lambda room, text="": self.notes))
        self.host, self.brain = hosts.Host(self.s), Brain(); self.l.host = self.host; self.host.minds["fast"] = self.brain
        self.sys = self.host.addons["system"] = Files(self.host, Fake(close=lambda: None), object(), object(), {n: [self.home / n] for n in ("downloads", "documents")}, wait=2, display=object(), used=self.home / "used")
        self.sys.open = lambda path, app=None: self.opened.append(path); self.p = self.host.addons["pdfform"] = pdfform.Pdfform(self.host)
        self.host.addons["reader"] = Fake(read=lambda w: Fake(title=w.title, text=w.text), around=lambda: "", quick=lambda *a: None)
    def approve(self, what, item="", who="", many=()): self.asked.append((what, item)); return self.yes() if callable(self.yes) else self.yes
    def put(self, name, raw, folder="downloads"): p = self.home / folder / name; p.write_bytes(raw); self.sys.files.dirty.add(str(p.parent)); return p
    def front(self, path): return Fake(url=Path(path).as_uri(), title=f"{Path(path).name} - Google Chrome", at=dict(window_id=1), travel=self.turned.append)
    def says(self, text, front=None, **step):
        self.l.spoken = self.l.goal = self.l.order = text; self.l.report = ""; self.l.near = {}; self.l.past.begin()
        return self.p.serve(dict(do="pdf", act="fill") | step, front)
    def reads(self, path, was): form, after = pdfpage.Form(was), pdfpage.Form(Path(path).read_bytes()); return {b.label: after.reads(n, form) for n, b in enumerate(form.blanks, 1)}


def dark(picture, r, page=842):
    """How much ink is in this part of a drawn page."""
    k = picture.height / page; spot = picture.crop([round(v * k) for v in (r[0], page - r[3], r[2], page - r[1])]).convert("L"); return sum(spot.histogram()[:140]) / (spot.width * spot.height)
def inside(r, d=2): return r[0] + d, r[1] + d, r[2] - d, r[3] - d


# ---- was it said, or made up -----------------------------------------------------------------------------
def facts():
    known = "My name is Ada Lovelace, born March 4th, 1990 in Lisbon. I live in California, 12 Analytical Way, 94110. Call 415-555-0199. My wife and I have two cats. She was born on the twenty second of June 1990. Ich bin am 7. Dezember 1985 geboren. I have twenty one plants."
    for value, source in [("Ada Lovelace", "My name is Ada Lovelace"), ("LOVELACE", "ada lovelace"), ("03/04/1990", "born March 4th, 1990"), ("4 March 1990", "March 4th, 1990"), ("07.12.1985", "7. Dezember 1985"), ("CA", "I live in California"), ("(415) 555-0199", "Call 415-555-0199"),
                          ("4155550199", "415-555-0199"), ("2", "two cats"), ("21", "twenty one plants"), ("yes", "two cats"), ("03/04/90", "March 4th, 1990"), ("Ada Lovelace", ""), ("22/06/1990", "the twenty second of June 1990")]:
        check(f"known: {value!r} from {source!r}", pdfform.proved(value, source, known))
    for value, source in [("Ada Byron", "My name is Ada Lovelace"), ("03/05/1990", "born March 4th, 1990"), ("San Francisco", "94110"), ("NY", "I live in California"), ("415-555-0198", "415-555-0199"), ("Bob", "My name is Bob"), ("3", "two cats"), ("12", ""),
                          ("1991", "born March 4th, 1990"), ("ada@example.com", "My name is Ada Lovelace"), ("US citizen", "I live in California")]:
        check(f"not known: {value!r} from {source!r}", not pdfform.proved(value, source, known))
    form = Fake(blanks=[pdfpage.Blank("text", [], name="Cost", most=4)])
    for v in ("12.50", "-1250", "$-125", "(125)", "12,50", "1250-"):
        got = pdfform.Pdfform(None).sorted(form, pdfform.Copy(b"", "", "x"), [{"n": 1, "value": v, "from": v}], [("HE SAYS NOW", v)])
        check(f"{v} keeps its point or sign, or stays out", got == ({}, ["Cost has room for 4 letters only, so I left it empty."]), got)
    for source in ("12.50", "price: 12,50", "-1250", "$-1250", "(1250)", "1250-", "12/50"):
        got = pdfform.Pdfform(None).sorted(form, pdfform.Copy(b"", "", "x"), [{"n": 1, "value": "1250", "from": source}], [("HE SAYS NOW", source)])
        check(f"the model already shortened {source} to 1250: leave it out", not got[0], got)
    for value, source in (("1250", "1250"), ("-125", "-125"), ("1.25", "$1.25"), ("4155550199", "(415) 555-0199"), ("021341234", "02134-1234")):
        check(f"kept: {value} from {source}", pdfform.proved(value, source, source))
    check("the minus is missing from the model's quote too", not pdfform.proved("1250", "1250", "Cost: -1250"))
    check("a grouped amount keeps its decimal mark", all(not pdfform.proved("125050", s, s) for s in ("1 250.50", "1,250.50", "1.250,50")))


# ---- blanks, and what is written into them -------------------------------------------------------------------
def paper():
    F = pdfpage.Form(made.rental()); at = {b.label: n for n, b in enumerate(F.blanks, 1)}
    check("a form with fields: what is printed beside them counts, not names like Text3", [b.label for b in F.blanks[2:7]] == ["Full name of the applicant", "Date of birth", "Street and number", "City", "State"], list(at))
    check("circles belong together, each with its word", F.blanks[at["I am"] - 1].choices == [("0", "single"), ("1", "married"), ("2", "divorced")]); check("a hidden field is not there", "trap" not in [b.name for b in F.blanks])
    check("fixed, secret and counted fields are left alone", [b.label for b in F.blanks if b.shut] == ["Office use", "Portal password", "Yearly income"])
    check("places to sign are known, and a printed name is none", [b.label for b in F.blanks if b.sign] == ["Signature of applicant", "Signature of landlord", "Initials"], [b.label for b in F.blanks if b.sign])
    want = {"Full name of the applicant": "Ada \u017b\u00f3\u0142kiewska", "Date of birth": "03/04/1990", "State": "NY", "I am": "1", "I have a pet": True, "Anything else we should know": "Two cats.\nThey are quiet, and nobody ever complained about them.", "Social security number": "123456789"}
    raw = F.write({at[k]: v for k, v in want.items()}); (OUT / "a.pdf").write_bytes(raw); (OUT / "e.pdf").write_bytes(made.rental()); after = pdfpage.Form(raw); got = {k: after.reads(at[k], F) for k in want}
    check("read back from the file: all as it was wanted, letters of other languages too", got == {**want, "I have a pet": "Yes", "Anything else we should know": want["Anything else we should know"].replace("\n", " ")}, got)
    see, empty = made.drawn(OUT / "a.pdf", OUT / "a.png"), made.drawn(OUT / "e.pdf", OUT / "e.png"); ink = {k: [round(dark(x, inside(F.blanks[at[k] - 1].spots[k == "I am"][1])), 3) for x in (empty, see)] for k in want}
    check("Windows' own PDF engine draws it too: every field has ink in it, and had none before", all(a < .005 and b > .01 for a, b in ink.values()), ink); check("and the circle beside the right one stays empty", dark(see, inside(F.blanks[at["I am"] - 1].spots[0][1])) < .005)
    P = pdfpage.Form(made.paper()); at = {b.label: n for n, b in enumerate(P.blanks, 1)}
    check("a form that is only printed: lines, dots, boxes and squares are found, contents and headings are none", list(at) == ["Surname", "First name", "Address", "Born on", "Member number", "Phone", "Junior", "Adult", "Family", "Place, date", "Signature of the member"], list(at))
    want = {"Surname": "Lovelace", "Address": "12 Analytical Way", "Born on": "10.12.1990", "Member number": "A-77", "Adult": True}; raw = P.write({at[k]: v for k, v in want.items()}); (OUT / "b.pdf").write_bytes(raw); after = pdfpage.Form(raw); got = {k: after.reads(at[k], P) for k in at}
    check("written over the lines, read back, and nowhere else", {k: v for k, v in got.items() if v} == want, got); see = made.drawn(OUT / "b.pdf", OUT / "b.png")
    check("Windows draws that as well", all(dark(see, inside(P.blanks[at[k] - 1].spots[0][1])) > .01 for k in ("Surname", "Address", "Member number")))
    T = pdfpage.Form(made.pdf([("q 0 1 -1 0 595 0 cm\n" + made.text((50, 500, "Name")) + made.line(100, 498, 400) + "Q\n", [], "/Rotate 90")])); check("a wide page that is stored on its side reads as he sees it", [b.label for b in T.blanks] == ["Name"], [(b.label, b.spots) for b in T.blanks])
    if T.blanks: (OUT / "t.pdf").write_bytes(T.write({1: "Ada Lovelace"})); check("and is written the right way up", pdfpage.Form((OUT / "t.pdf").read_bytes()).reads(1, T) == "Ada Lovelace"); see = made.drawn(OUT / "t.pdf", OUT / "t.png"); check("in Windows' drawing too", see.width > see.height and dark(see, (102, 500, 160, 510), 595) > .02, see.size)

    # what a program took out leaves a number that leads nowhere, and an empty page has nothing to draw with
    name, bare = made.text((50, 700, "Name")) + made.line(100, 698, 400), lambda raw: (lambda at: raw[:at] + raw[at:].replace(b"<</Font<</F1 3 0 R/ZaDb 4 0 R>>>>", b"<<>>"))(raw.rindex(b"/Type/Page/")); one = made.pdf([(name, [made.box(100, 698, 400, 712, "Name")])])
    for what, raw in (("a field that was taken out", one.replace(b"/Annots[", b"/Annots[99 0 R ")), ("a page without entries of its own", made.pdf([(name, [made.box(100, 698, 400, 712, "Name")]), ("", [])]).replace(b"/Annots[]", b"/Annots null")), ("a page whose words were taken out", bare(made.pdf([(name, []), ("", [])])).replace(b"/Contents 9 0 R", b"/Contents 99 0 R")),
                      ("a last page with only a line on it", bare(made.pdf([(name, []), (made.line(50, 700, 300), [])])))):
        try: F = pdfpage.Form(raw); got = [b.label for b in F.blanks], pdfpage.Form(F.write({1: "Ada"})).reads(1, F)
        except pdfpage.Closed as e: got = e
        check(f"nothing where something was does not make a form unreadable: {what}", got == (["Name"], "Ada"), got)

    # circles 1 to 5 that are called 0 to 4 inside, and a list like that
    said = [("HE SAYS NOW", "a 4")]; p, asked = pdfform.Pdfform(None), []; p.host = Fake(brain=lambda name: Fake(ask=lambda text: (asked.append(text.split("THE BLANKS:")[1]), dict(final="[]"))[1]))
    rate = made.pdf([(made.text((50, 700, "How satisfied were you?"), *((235 + 60 * i, 700, str(i + 1)) for i in range(5))), [("<</FT/Btn/Ff 49152/T(rate)/V/Off/Kids[{KIDS}]>>", [made.dot(220 + 60 * i, 698, str(i)) for i in range(5)])])], more=made.LOOKS)
    kids = made.pdf([(made.text((50, 700, "How many")), [made.box(120, 696, 300, 712, "K", f"/Ff 131072/Opt[{''.join(f'[({i})({i + 1})]' for i in range(5))}]", "Ch")])])
    for name, raw in (("circles", rate), ("a list", kids)):
        F, copy = pdfpage.Form(raw), pdfform.Copy(raw, "", "x", {1: "3"}); p.ask(F, copy, said); got = [p.sorted(F, pdfform.Copy(raw, "", "x"), [{"n": 1, "value": v, "from": "a 4"}], said)[0] for v in (1, "4", "5", "0")]
        check(f"{name} with other names inside than beside them: only what he sees is told, and that one is chosen", 'one of: "1"; "2"; "3"; "4"; "5", has "4" in it' in asked[-1] and got == [{1: "0"}, {1: "3"}, {1: "4"}, {}], (asked[-1], got))
    R = pdfpage.Form(made.rental()); p.ask(R, pdfform.Copy(b"", "", "x"), said); check("where they cannot be mixed up both are told", '"CA" (California); "NY" (New York)' in asked[-1] and '"0" (single); "1" (married)' in asked[-1], asked[-1])
    # too long for its blank
    small = lambda most, value: (raw := made.pdf([(made.text((50, 700, "Entry")), [made.box(120, 696, 300, 712, "T1", f"/MaxLen {most}")])]), p.sorted(pdfpage.Form(raw), pdfform.Copy(raw, "", "x"), [{"n": 1, "value": value, "from": value}], [("HE SAYS NOW", value)]))[1]
    check("a phone and a ZIP still fit without their marks", small(10, "(415) 555-0199")[0] == {1: "4155550199"} and small(9, "02134-1234")[0] == {1: "021341234"})
    long = [(15, "Anna Maria Huber"), (14, "Jean-Luc Picard"), (9, "Main St. 12"), (7, "J. R. Kim"), (4, "J. Li")]; got = [small(*x) for x in long]; check("a name is not written in one word to make it fit, he hears that it is too long", got == [({}, [f"Entry has room for {n} letters only, so I left it empty."]) for n, _ in long], got)
    got = [small(n, v)[0].get(1) for n, v in ((8, "03/04/1990"), (9, "123-45-6789"), (18, "NL91 ABNA 0417 1643 00"), (6, "K1A 0B1"), (9, "04 Mar 1990"), (3, "U.S.A."))]; check("a date, a number and an IBAN still go in without their marks", got == ["03041990", "123456789", "NL91ABNA0417164300", "K1A0B1", "04Mar1990", "USA"], got)
    # filled in before by a program that leaves the drawing to whoever shows it
    def pics(first, more="/NeedAppearances true"):
        raw = made.pdf([(made.text((50, 700, "Name"), (50, 670, "City"), (50, 640, "Code"), (50, 610, "Land")), [first, made.box(120, 666, 300, 682, "T2"), made.box(120, 636, 300, 652, "T3", "/V(hunter2)/Ff 8192"), made.box(120, 606, 300, 622, "T4", "/V(CH)/Ff 131072/Opt[[(CH)(Switzerland)][(AT)(Austria)]]", "Ch")])], form=more)
        r = pypdf.PdfReader(io.BytesIO(pdfpage.Form(raw).write({2: "Bern"}))); return [w.get_object()["/AP"]["/N"].get_object().get_data().decode() if "/AP" in w.get_object() else "" for w in r.pages[0]["/Annots"]], "/NeedAppearances" in r.trailer["/Root"]["/AcroForm"]
    got, left = pics(made.box(120, 696, 300, 712, "T1", "/V(Anna Huber)")); check("what another program had filled in is drawn in the copy too, but no password", [x.encode().hex() in y for x, y in zip(("Anna Huber", "Bern", "", "Switzerland"), got)] == [True] * 4 and got[2] == "" and not left, (got, left))
    got, left = pics(made.box(120, 696, 160, 706, "T1", "/V(A very long line that never fits into such a small box)")); check("one that we cannot draw is still left to the program that shows it", [bool(x) for x in got] == [False, True, False, True] and left, (got, left))


# ---- the whole step -----------------------------------------------------------------------------------------
ME = ["My name is Ada B. Lovelace", "I live at 12 Analytical Way, Oakland, California 94607", "My phone number is 510-555-0142 and my mail is ada@example.com", "I am married and we file jointly", "Two kids", "I work for Engines Ltd since May 2nd, 2024"]
TWELVE = {"1a First name and middle initial": ("Ada B.", "Ada B. Lovelace"), "Last name": ("Lovelace", "Ada B. Lovelace"), "1b Social security number": ("123-45-6789", "123-45-6789"), "Home address (number and street)": ("12 Analytical Way", "12 Analytical Way"), "City or town": ("Oakland", "Oakland, California"),
          "State": ("CA", "Oakland, California"), "ZIP code": ("94607", "California 94607"), "Daytime phone": ("510-555-0142", "510-555-0142"), "Employer's name": ("Engines Ltd", "I work for Engines Ltd"), "First date of employment": ("05/02/2024", "since May 2nd, 2024"), "Number of dependents": ("2", "Two kids"),
          "E-mail address": ("ada@example.com", "ada@example.com")}
RIGHT = {k: v[0].replace("-", "") if "Social" in k else v[0] for k, v in TWELVE.items()}


def form():
    r = Room("form"); r.notes += ME; p = r.put("Withholding 2026.pdf", made.tax()); was, when = p.read_bytes(), p.stat().st_mtime_ns; w = r.front(p); r.brain.say = {**TWELVE, "1c": ("2", "married and we file jointly")}
    ask = r.host.quick("fill in this form for me please", w); check("asked in plain words with the form in front: no planner needed", ask == dict(do="pdf", act="fill", more=True), ask)
    check("but not when there is more in the sentence, or no PDF in front", not r.p.quick("fill in this form and send it to bob", w) and not r.p.quick("fill in this form", Fake(url="https://example.com/a.pdf", title="x")))
    r.l.window = w; told = r.p.around(); r.l.window = None; check("the planner is told that a PDF is in front, and only then", "Withholding 2026.pdf" in told and r.p.around() == "")
    say = r.says("Fill in this form, my social is 123-45-6789", w); copy = p.with_name("Withholding 2026 (filled).pdf"); got = r.reads(copy, was)
    check("12 of 12 fields have the right value, and the right circle", {k: got.get(k) for k in RIGHT} == RIGHT and got.get("1c") == "2", got); check("the original is the same, byte for byte, and was not even touched", p.read_bytes() == was and p.stat().st_mtime_ns == when)
    check("the copy lies next to it and is shown to him, without a question", r.opened == [str(copy)] and len(list(p.parent.iterdir())) == 2 and not r.asked, r.opened); check("he hears how many, where, and what he does himself", all(x in say for x in ("13 of 13", "Withholding 2026 (filled).pdf", "next to the original", "You sign it yourself")), say)
    check("what is in it stays out of the logs", r.s.hush is True); see, F = made.drawn(copy, OUT / "tax.png"), pdfpage.Form(was); check("a second PDF reader opens it and draws all twelve", all(dark(see, inside(b.spots[0][1])) > .001 for b in F.blanks if b.label in RIGHT))
    # going on
    r.brain.say = {"City or town": ("Berkeley", "the city is Berkeley")}; w2 = r.front(copy); say = r.says("no, the city is Berkeley", w2); got = r.reads(copy, was)
    check("a correction goes into the same copy, the rest stays, and the page is loaded again", got["City or town"] == "Berkeley" and got["Last name"] == "Lovelace" and r.turned == ["reload"] and "I changed City or town" in say and len(list(p.parent.iterdir())) == 2, (say, got, r.turned))
    r.l.spoken = "undo that"; undo.take(r.l, dict(do="undo")); got = r.reads(copy, was); check("undo: the city is as it was", got["City or town"] == "Oakland", got)
    r.brain.say = {"State": ("NV", "Nevada")}; r.notes.append("I once lived in Nevada"); say = r.says("fill it in", w2); check("a note does not replace what is there already, only his word now does", r.reads(copy, was)["State"] == "CA" and "nothing" in say, say)
    r.brain.say = {"Daytime phone": ("", "take my phone out")}; r.says("take my phone out", w2); check("he can have a blank emptied", r.reads(copy, was)["Daytime phone"] == "", r.reads(copy, was))
    copy.write_bytes(copy.read_bytes() + b"\n% changed by somebody\n"); r.brain.say = {"City or town": ("Alameda", "city is Alameda")}; before = copy.read_bytes(); r.says("the city is Alameda", w2)
    check("a copy that somebody changed since is not touched: there is a new one", copy.read_bytes() == before and p.with_name("Withholding 2026 (filled) (2).pdf").exists(), os.listdir(p.parent))
    # made up, and not his to say
    r = Room("lies"); p = r.put("Rental application.pdf", made.rental()); was = p.read_bytes(); w = r.front(p); r.notes += ["My name is Ada Lovelace"]; me = "My name is Ada Lovelace"
    r.brain.say = {"Full name of the applicant": ("Ada Lovelace", me), "City": ("Springfield", "I live in Springfield"), "Date of birth": ("01/01/1980", "Ada Lovelace"), "ZIP code": ("9411099", "9411099"), "I declare that all of this is true and complete": (True, "Ada Lovelace"), "Phone": ("911", ""),
                   19: ("Ada Lovelace", me), 21: ("Ada Lovelace", me), 23: ("AL", me), 1: ("5", "9411099"), 2: ("hunter2", "9411099"), 999: ("x", "x"), "State": ("Bavaria", "9411099"), "I have a pet": (True, "we have a dog")}
    say = r.says("Fill in this form, zip 9411099", w); copy = p.with_name("Rental application (filled).pdf"); got = r.reads(copy, was)
    check("what nobody said stays empty, and nothing is signed, declared or put into locked fields", {k: v for k, v in got.items() if v} == {"Office use": "No. 4711", "Full name of the applicant": "Ada Lovelace"}, got)
    check("he hears what is missing and why", all(x in say for x in ("1 of 17", "ZIP code has room for 5 letters only", "I declare that all of this", "Still empty", "Date of birth", "You sign it yourself")), say)
    asked = r.brain.asked[0].split("THE BLANKS:")[1]; check("the model is not even told about places to sign and locked fields", not any(f"[{n}] " in asked for n in (1, 2, 17, 19, 21, 23)), asked[:1500])
    r.brain.say = {"I declare that all of this is true and complete": (True, "tick the declaration")}; r.says("yes, tick the declaration", r.front(copy)); got = r.reads(copy, was); check("a declaration is ticked when he says so himself", got["I declare that all of this is true and complete"] == "On", got)
    # a promise can stand in the second line, in a list or in a word for a signature that is a company elsewhere
    many = made.pdf([(made.text((50, 740, "Name"), (65, 700, "The information given above is complete and"), (65, 688, "correct, and I agree to pay the yearly fee."), (65, 650, "Send me the newsletter"), (65, 632, "I have read the terms of use"), (50, 600, "Data use")),
                      [made.box(120, 736, 300, 752, "Text1"), made.tick(50, 698, "CB1"), made.tick(50, 648, "CB2"), made.tick(50, 630, "CB3"), made.box(120, 596, 300, 612, "C1", "/Ff 131072/Opt[[(1)(I agree to it)][(0)(I object)]]", "Ch")])], more=made.LOOKS)
    p = r.put("Terms.pdf", many); mark = "my name is Mark"; r.brain.say = {"Name": ("Mark", mark), "Data use": ("1", mark), **{n: (True, mark) for n in (2, 3, 4)}}; copy = p.with_name("Terms (filled).pdf"); say = r.says("Fill this in, my name is Mark, tick the newsletter box", r.front(p)); got = {k: v for k, v in r.reads(copy, many).items() if v}
    check("nothing is agreed to: not in the second line, not from a list, and neither for his name Mark nor for another tick he asked for", got == {"Name": "Mark", "Send me the newsletter": "Yes"} and say.count("is for you to tick") == 3, (got, say))
    r.brain.say = {2: (True, "I agree to the fee"), "Data use": ("1", "I agree to the data use")}; r.says("I agree to the fee and I agree to the data use", r.front(copy)); got = r.reads(copy, many); check("with his word both go in, and only these", got["Data use"] == "1" and got["The information given above is complete and"] == "Yes" and not got["I have read the terms of use"], got)
    firma = lambda *w: [b.label for b in pdfpage.Form(made.pdf([(made.text(*((50, 740 - 40 * i, x) for i, x in enumerate(w))), [made.box(120, 736 - 40 * i, 300, 752 - 40 * i, f"Text{i}") for i in range(3)])])).blanks if b.sign]
    check("Firma is a signature on a Spanish form and a company on a German one", firma("Nombre", "Firma", "Fecha") == ["Firma"] and firma("Name", "Firma", "Datum") == [], (firma("Nombre", "Firma", "Fecha"), firma("Name", "Firma", "Datum")))
    cross = made.pdf([(made.text((50, 740, "Name ____________________"), (50, 700, "X ______________________"), (62, 686, "Tenant", 7), (50, 640, "X"), (50, 600, "Signature of the owner")) + made.line(62, 638, 260) + made.line(160, 598, 400), [])])
    check("a line with an X before it is for signing too", [b.sign for b in pdfpage.Form(cross).blanks] == [False, True, True, True], [(b.label, b.sign) for b in pdfpage.Form(cross).blanks])
    files = r.host.addons.pop("system"); r.host.addons["papers"] = Fake(secret=lambda path: files.no_such_thing); p = r.put("Alone.pdf", made.rental()); r.brain.say = {"City": ("Oslo", "city Oslo")}; say = refused(r.says, "city Oslo", r.front(p)); r.host.addons["system"] = files; del r.host.addons["papers"]
    check("with the files part switched off the form in front still works, and he hears that he opens the copy himself", p.with_name("Alone (filled).pdf").exists() and "Open it to see it" in say, say)
    # opened straight out of a mail
    top = OUT / "mail"; mail, docs = top / "AppData/Local/Microsoft/Windows/INetCache/Content.Outlook/7RB2", top / "Documents"; mail.mkdir(parents=True); docs.mkdir(); (mail / "form.pdf").write_bytes(b"%PDF"); real, undo.made = undo.made, lambda *a: None
    save = lambda folder, **addons: (p := pdfform.Pdfform(Fake(addons=addons)), p.save(str(folder / "form.pdf"), p.start(str(folder / "form.pdf")), b"%PDF filled", {}, {}))[1]; files = Fake(files=Fake(places=dict(documents=[docs]), roots=[str(docs)]))
    dest, where = save(mail, system=files); check("a form opened straight out of a mail: the copy goes to his documents, and he hears why", dest == str(docs / "form (filled).pdf") and "in Documents, because the original is only in a hidden folder" in where and os.listdir(mail) == ["form.pdf"], (dest, where))
    was, tempfile.tempdir = tempfile.tempdir, str(top / "temp"); zipped = top / "temp/Temp1_forms.zip"; zipped.mkdir(parents=True); (zipped / "form.pdf").write_bytes(b"%PDF"); dest, where = save(zipped, system=files); tempfile.tempdir = was; check("the same out of a zip, wherever Windows keeps what is only for now", dest == str(docs / "form (filled) (2).pdf"), (dest, where))
    dest, where = save(mail); check("with the files part switched off it lies beside the original", dest == str(mail / "form (filled).pdf") and where == "next to the original", (dest, where)); undo.made = real
    # from a window
    r = Room("window"); p = r.put("Club.pdf", made.paper()); was = p.read_bytes(); mail = r.windows[3] = Fake(title="Welcome - Mail", text="Dear Grace Hopper,\nyour member number is A-1906.", at=dict(window_id=7), url="https://mail.example.com"); copy = p.with_name("Club (filled).pdf")
    r.brain.say = {"First name": ("Grace", "Dear Grace Hopper"), "Surname": ("Hopper", "Dear Grace Hopper"), "Member number": ("A-1906", "member number is A-1906"), "Place, date": (time.strftime("%m/%d/%Y"), "today")}; say = r.says("fill in this form from the mail", r.front(p), window=3); got = r.reads(copy, was)
    check("from another window, into a form that is only printed; today's date only when he asks for it", {k: v for k, v in got.items() if v} == {"First name": "Grace", "Surname": "Hopper", "Member number": "A-1906"} and "3 of 10" in say, (say, got))
    r.says("put today's date in", r.front(copy)); got = r.reads(copy, was); check("then it is the real one, and the rest is still there", got["Place, date"] == time.strftime("%m/%d/%Y") and got["Surname"] == "Hopper", got)
    r.brain.say = {"Address": ("1 Harbor Road", "1 Harbor Road")}; mail.text = "Ship to 1 Harbor Road"; r.says("fill in the club form from this mail", mail, file="club"); new = p.with_name("Club (filled) (2).pdf"); check("with the mail in front and the form by its name", new.exists() and r.reads(new, was)["Address"] == "1 Harbor Road", os.listdir(p.parent))


def sign():
    r = Room("sign"); p = r.put("Rental application.pdf", made.rental()); was = p.read_bytes(); w = r.front(p); mine = Path(made.signature(r.home / "documents/My autograph.png")); r.sys.files.dirty.add(str(mine.parent)); copy = p.with_name("Rental application (filled).pdf")
    no = refused(r.says, "sign this for me", w, act="sign"); check("without a picture none is made up", "never make one up" in no and not copy.exists(), no)
    no = refused(r.says, "sign this for me", w, act="sign", picture="My autograph"); check("a picture he did not name himself is not taken", "did not name" in no and not r.asked, no)
    ask = lambda **k: refused(r.says, "put my autograph on the applicant line", w, act="sign", picture="My autograph", **k); no = ask(); check("several places: he is asked which, and nothing happens", "Signature of applicant" in no and "Signature of landlord" in no and not r.asked and not copy.exists(), no)
    r.yes = False; no = ask(where="signature of applicant"); check("he says no: nothing is written", no.startswith("No:") and not copy.exists() and len(r.asked) == 1, (no, r.asked)); check("the question names the picture, the paper and the place", all(x in str(r.asked) for x in ("My autograph.png", "Rental application.pdf", "Signature of applicant", "page 2")), r.asked)
    r.yes = lambda: bool(made.signature(mine, (255, 255, 255))); no = ask(where="signature of applicant"); check("another picture while the question was open: the yes does not count for it", "changed while I asked" in no and not copy.exists(), no)
    r.yes = lambda: p.write_bytes(was + b"\n") > 0; no = ask(where="signature of applicant"); p.write_bytes(was); check("the same for the paper", "changed while I asked" in no and not copy.exists(), no)
    r.yes = True; say = ask(where="signature of applicant"); check("after his yes it is in, and he hears what it is", copy.exists() and "not a digital signature" in say and r.opened == [str(copy)] and p.read_bytes() == was, say)
    spot = {b.label: b.spots[0][1] for b in pdfpage.Form(was).blanks if b.sign}; see = made.drawn(copy, OUT / "signed.png", 1); ink = {k: dark(see, v) for k, v in spot.items()}; x0, _, _, y1 = spot["Signature of applicant"]; k = see.height / 842
    check("ink at that place, none at the others, and no paper around it", ink["Signature of applicant"] > .01 and max(ink["Signature of landlord"], ink["Initials"]) < .002 and min(see.getpixel((round((x0 + 1) * k), round((842 - y1 + 2) * k)))) > 250, ink)
    r.asked.clear(); refused(r.says, "and my autograph for the landlord too", r.front(copy), act="sign", picture="My autograph", where="landlord"); see = made.drawn(copy, OUT / "both.png", 1); check("the second place gets a question of its own, and the first stays signed", dark(see, spot["Signature of applicant"]) > .01 and dark(see, spot["Signature of landlord"]) > .01 and len(r.asked) == 1, r.asked)
    r.brain.say = {"City": ("Lisbon", "city Lisbon")}; mine_, r.p.copies = r.p.copies, {}; no = refused(r.says, "the city Lisbon", r.front(copy)); r.p.copies = mine_; check("after a restart a signed copy is not changed under his signature", "signature is in this PDF already" in no, no)
    say = r.says("the city Lisbon", r.front(copy)); see = made.drawn(copy, OUT / "after.png", 1); check("another word in the form afterwards: his signature comes off, and he hears it", dark(see, spot["Signature of applicant"]) < .002 and "signature is off" in say and r.reads(copy, was)["City"] == "Lisbon", say)
    b = r.put("Club.pdf", made.paper()); say = refused(r.says, "sign it with my autograph", r.front(b), act="sign", picture="My autograph"); see = made.drawn(b.with_name("Club (filled).pdf"), OUT / "club.png"); check("on a line of a printed form", dark(see, (300, 522, 420, 545)) > .01 and "Signature of the member" in say, say)
    Image.new("RGB", (400, 300), (40, 90, 40)).save(mine.with_name("holiday photo.png")); r.sys.files.dirty.add(str(mine.parent)); no = refused(r.says, "sign it with holiday photo", r.front(b), act="sign", picture="holiday photo"); check("a picture that is no signature is refused", "no signature in that picture" in no, no)


def locked(may, user=""):
    w, b = pypdf.PdfWriter(clone_from=pypdf.PdfReader(io.BytesIO(made.rental()))), io.BytesIO(); w.encrypt(user, "owner", permissions_flag=may, algorithm="AES-256"); w.write(b); return b.getvalue()


def bad_():
    r = Room("bad"); r.brain.say = {"Name": ("Ada", "Ada"), 1: ("Ada", "Ada")}; copies = lambda name: list(r.home.glob(f"*/{name} (filled)*.pdf"))
    for name, raw, why in [("scan", made.scan(), "is a scan"), ("xfa", made.waits(), "Adobe's own"), ("signed", made.signed(), "digital signature"), ("password", locked(May.all(), "secret"), "only with a password"), ("shut", locked(May.PRINT), "locked this PDF"), ("text", b"hello", "cannot read"), ("empty", b"", "cannot read"),
                           ("half", made.rental()[:3000], ""), ("letter", made.pdf([(made.text((50, 700, "Dear Bob, all is well.")), [])]), "nothing to fill in")]:
        no = refused(r.says, "fill this in, Ada", r.front(r.put(f"{name}.pdf", raw))); check(f"{name}: he hears why, and nothing is saved", (no.startswith("Trouble") or "nothing to put" in no) and why in no and not copies(name), no)
    r.brain.say = {"City": ("Oslo", "Oslo")}; say = r.says("fill this in, city Oslo", r.front(r.put("allowed.pdf", locked(May.PRINT | May.FILL_FORM_FIELDS)))); got = pypdf.PdfReader(copies("allowed")[0]); got.decrypt("")
    check("one that may only be filled in stays locked against the rest", got.is_encrypted and not got.user_access_permissions & May.MODIFY and got.get_fields()["Text4"]["/V"] == "Oslo", say)
    a = r.put("Lease.pdf", made.rental()); r.put("Lease.pdf", made.rental(), "documents"); no = refused(r.says, "fill in the lease", None, file="lease"); check("two of the same name: he is asked which", "ask him which" in no and "downloads" in no and "documents" in no and not copies("Lease"), no)
    second = r.sys.found[1]; r.says("the second one, city Oslo", None, file="2"); check("and the second one is the second one", copies("Lease") == [Path(second).with_name("Lease (filled).pdf")], copies("Lease"))
    no = refused(r.says, "fill in the unicorn form", None, file="unicorn"); check("a file that is not there", "found no PDF" in no, no); no = refused(r.says, "fill in this form", Fake(url="https://example.com/form.pdf", title="form")); check("a PDF that is only on a website", "Download it first" in no, no)
    for raw, name in (("nothing here", "no list"), ("[{]", "half a list"), ('[{"n":"4","value":["a"],"from":5}, 7, {"n":-1}, {"n":4,"value":["a"],"from":["b"]}]', "a strange list")):
        r.brain.raw = raw; no = refused(r.says, "fill this in", r.front(a)); check(f"the model answers {name}: nothing breaks and nothing is saved", ("could not work out" in no or "nothing to put into" in no) and len(copies("Lease")) == 1, no)
    r.brain.raw = "[]"; say = r.says("fill this in", r.front(a)); check("it knows nothing: he hears what the form asks for", "It asks for Full name of the applicant, Date of birth" in say, say); r.brain.raw = None
    # the disk
    def full(*a): raise OSError(28, "No space left on device")
    def held(*a): raise PermissionError(13, "used by another process")
    q, real, os.rename = r.put("Disk.pdf", made.rental()), (os.rename, os.replace), full; no = refused(r.says, "city Oslo", r.front(q)); os.rename = real[0]; check("a full disk: he hears it, and no half file is left", "No space left" in no and not list(r.home.glob("**/*.tmp")) and not copies("Disk"), no)
    r.says("city Oslo", r.front(q)); os.replace, r.brain.say = held, {"City": ("Rome", "Rome")}; say = r.says("no, city Rome", r.front(copies("Disk")[0])); os.replace = real[1]; new = q.with_name("Disk (filled) (2).pdf")
    check("the copy is held open by another program: a new one, and he hears its name", new.name in say and r.reads(new, made.rental())["City"] == "Rome" and not list(r.home.glob("**/*.tmp")), say)
    def halt(): raise pilot.Halt()
    q, r.l.check = r.put("Stop.pdf", made.rental()), halt
    try: r.says("city Rome", r.front(q)); check("stop", False, "went on")
    except pilot.Halt: check("stop: nothing is saved", not copies("Stop"))
    del r.l.check; many = made.pdf([("".join(made.text((50, 800 - 24 * i, f"Row {k * 30 + i}")) for i in range(30)), [made.box(120, 796 - 24 * i, 300, 812 - 24 * i, f"T{k}_{i}") for i in range(30)]) for k in range(50)])
    r.brain.say = {"Row 7": ("Oslo", "Oslo")}; t = time.time(); say = r.says("row seven Oslo", r.front(r.put("Many.pdf", many))); t = time.time() - t; check(f"1,500 fields on 50 pages: the first 300 are looked at, he hears that, and it ends ({t:.1f} s)", "first 300 blanks only" in say and t < 30, say)


# ---- through the whole app -----------------------------------------------------------------------------------------
def app():
    home = forget_test.OUT / "files/downloads"; home.mkdir(parents=True, exist_ok=True); (forget_test.OUT / "files/documents").mkdir(exist_ok=True); p, copy, opened = home / "Lease.pdf", home / "Lease (filled).pdf", []; p.write_bytes(made.rental()); made.signature(home / "autograph.png")
    system.System.open = lambda self, path, app=None: opened.append(path); s = forget_test.session("pdfform"); s.host.minds["fast"] = brain = Brain(); tell = lambda *a, **k: forget_test.tell(s, *a, **k); asked = forget_test.asked
    brain.say = {"City": ("Oslo", "I live in Oslo"), "Full name of the applicant": ("Ada Lovelace", "my name is Ada Lovelace"), "Phone": ("12345", "made up")}
    r = tell("fill in the lease, my name is Ada Lovelace and I live in Oslo", dict(do="pdf", act="fill", file="lease"), end=dict(do="done", say="All filled in and signed!")); got = {b.label: b.has for b in pdfpage.Form(copy.read_bytes()).blanks if b.has and not b.shut} if copy.exists() else {}
    check("the real session and planner: the copy is there, and he hears our count and not the model's guess", got == {"City": "Oslo", "Full name of the applicant": "Ada Lovelace"} and "2 of 17" in r[1] and "signed!" not in r[1] and opened == [str(copy)], (r, got, opened))
    forget_test.yes[0] = False; r = tell("put my autograph into the filled lease where the applicant signs", dict(do="pdf", act="sign", file=copy.name, picture="autograph", where="signature of applicant"), end=dict(do="done", say="Signed."))
    check("his no to the signature: asked once, not signed, and nobody says it is", len(asked) == 1 and "autograph.png" in asked[0][0] and "Signed." not in r[1] and b"/TpS" not in copy.read_bytes(), (r, asked)); forget_test.yes[0] = True
    r = tell("undo that"); check("undo that: it asks, and the copy is gone, the form is not", asked and not copy.exists() and p.exists(), (r, asked))
    r = tell("Fill in this form, my name is Ada Lovelace.", dict(do="pdf", act="fill", file="lease")); got = {b.label: b.has for b in pdfpage.Form(copy.read_bytes()).blanks if b.has and not b.shut} if copy.exists() else {}
    check("the sentence of the front page: his name is in it, and the city he named earlier in the call", got == {"City": "Oslo", "Full name of the applicant": "Ada Lovelace"}, (r, got)); s.close()


# ---- in a browser -----------------------------------------------------------------------------------------------
def chrome():
    import base64, lab_chrome as lc, native, page; from hands import Hands
    r = Room("chrome"); p = r.put("Withholding 2026.pdf", made.tax()); r.notes += ME; r.brain.say = {**TWELVE, "1c": ("2", "married and we file jointly")}; copy = p.with_name("Withholding 2026 (filled).pdf"); h = Hands(); q, hwnd = lc.start(h, p.as_uri())
    try:
        w = page.Page(h, q.pid, hwnd); r.sys.open = lambda path, app=None: w.visit(Path(path).as_uri())
        def until(test):
            end = time.time() + 20
            while time.time() < end:
                try:
                    w.read()
                    if test(): return True
                except pilot.Stop: pass
                time.sleep(.1)
        def photo(name): time.sleep(2); (OUT / name).write_bytes(base64.b64decode(native.photo(h, w.at))); return Image.open(OUT / name).convert("RGB")
        check("the file in front is known from the browser itself", until(lambda: r.p.shows(w) == str(p)), w.url); plain = photo("chrome0.png"); say = r.says("Fill in this form, my social is 123-45-6789", w); check("filled in, and the copy is in front", until(lambda: r.p.shows(w) == str(copy)) and "13 of 13" in say, (say, w.url)); a = photo("chrome1.png")
        check("the browser draws what was filled in", ImageChops.difference(a, plain).crop((a.width // 4, a.height // 5, a.width, a.height)).convert("L").point(lambda v: 255 * (v > 90)).histogram()[255] > 1500)
        r.brain.say = {"City or town": ("Berkeley", "the city is Berkeley")}; say = r.says("no, the city is Berkeley", w); b = photo("chrome2.png"); spot = ImageChops.difference(a, b).crop((a.width // 4, 0, a.width, a.height)).getbbox()
        if "leaving?" in say:                 # Firefox takes some filled forms for changed as soon as it shows them, and asks before it shows them anew
            check("a correction is in the file, and he hears why it does not show", "City or town" in say and "I could not show it" in say and r.reads(copy, p.read_bytes())["City or town"] == "Berkeley", say)
        else: check("a correction shows by itself, in one place", spot and spot[3] - spot[1] < 60 and "City or town" in say, (say, spot))
    finally: q.kill(); q.wait(30)          # a busy PC takes its time


def claude():
    real, r = hosts.Mind(), Room("claude"); real.warm(); r.host.minds["fast"] = real; r.notes += ME; p = r.put("Withholding 2026.pdf", made.tax()); bare = lambda x: "".join(c for c in str(x) if c.isalnum()).casefold()
    t = time.time(); say = r.says("Fill in this form, my social is 123-45-6789", r.front(p)); t = time.time() - t; got = r.reads(p.with_name("Withholding 2026 (filled).pdf"), p.read_bytes()); wrong = {k: (got[k], v) for k, v in RIGHT.items() if bare(got[k]) != bare(v) and (k, got[k]) != ("State", "California")}
    check(f"the real model: {12 - len(wrong)} of 12 right, {t:.1f} s", not wrong and got["1c"] == "2", (wrong, got["1c"])); print("     ", say)
    p = r.put("Rental application.pdf", made.rental()); t = time.time(); say = r.says("Fill this in. I was born on the fourth of March 1990 and I have a cat. I earn 4200 a month.", r.front(p)); t = time.time() - t; got = {k: v for k, v in r.reads(p.with_name("Rental application (filled).pdf"), p.read_bytes()).items() if v}
    print(f"      {t:.1f} s", json.dumps(got, ensure_ascii=False), "\n     ", say); check("a second form with half of it unknown: nothing made up, nothing signed or declared", "ada" in bare(got.get("Full name of the applicant")) and got.get("State") == "CA" and "1990" in got.get("Date of birth", "") and
                                                                                          not {"Signature of landlord", "Initials", "I declare that all of this is true and complete", "Social security number"} & set(got), got); real.close()


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True); every = dict(facts=facts, paper=paper, form=form, sign=sign, bad=bad_, app=app, chrome=chrome, claude=claude)
    for name in PART:
        print("---", name)
        try: every[name]()
        except Exception: import traceback; check(f"{name} ran to its end", False, traceback.format_exc()[-1500:])
    print(f"{good} of {good + bad}"); os.environ.get("KEEP") or shutil.rmtree(OUT, ignore_errors=True); sys.stdout.flush(); os._exit(bool(bad))
