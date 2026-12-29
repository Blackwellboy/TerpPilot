"""One thing done to a whole list, on practice pages in the hidden test browser. What was really pressed is read from the page itself.

    python lab/aside.py lab/bulk_test.py            a planner with the answers written down
    python lab/aside.py lab/bulk_test.py claude     the real planner (his plan and time)
"""
from here import LAB, ROOT, SCRATCH
import functools, http.server, json, os, sys, tempfile, threading, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc, page, bulk
from hands import Hands; from desktop import Desktop; from pilot import TerpPilot
from desk import Desk
good = bad = 0
SITE = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None)), directory=LAB))
ROOT = f"http://127.0.0.1:{SITE.server_port}/bulk.html"


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


class Planner:
    """Gives the steps that a test wrote down. {like:Text} stands for the number of the control with that name."""
    slow = short = False; long = 10 ** 9; dropped = False
    def __init__(s): s.plan, s.asked = [], []
    def drop(s): return False
    def ask(s, prompt, on_text=None, picture=None):
        s.asked.append(prompt); out = s.plan.pop(0) if s.plan else '{"do":"fail","say":"no plan left"}'
        text = out() if callable(out) else out
        if on_text: on_text(text + "\n")
        return dict(text=text)


class Mind:
    """Which items fit, by word. It is asked once for a whole list."""
    n = 0
    def ask(s, text, on_text=None, picture=None):
        s.n += 1; s.last = text; rows = [l for l in text.splitlines() if l.split(".")[0].isdigit()]
        return dict(text=", ".join(l.split(".")[0] for l in rows if any(w in l.casefold() for w in ("cat", "kitten", "tabby", "purring"))) or "none")


class Lab:
    def __init__(s):
        s.tab, s.n = None, 0; s.h = Hands("bulklab"); s.h.call("set_agent_cursor_enabled", enabled=False)
        threading.Thread(target=SITE.serve_forever, daemon=True).start()
        lc.PORT += 1000                     # the usual number comes from the letters of the lane's name, and two lanes can come out the same
        s.p, s.hwnd = lc.start(s.h, ROOT + "#feed"); time.sleep(3)
        s.d = Desktop(s.h, only={s.p.pid}); s.d.front = s.hwnd; s.d.front_of = lambda x: s.d.at(x)
        s.brain, s.mind, s.asked, s.bar, s.yes = Planner(), Mind(), [], [], True
        s.L = TerpPilot(s.h, s.brain, lambda what, chosen: s.approve(what, chosen), lambda k, **f: k == "repair" and (setattr(s, "why", f["why"]), print("    ", f["why"][:300])))
        s.host = Fake(terppilot=s.L, hands=s.h, push=lambda **m: s.bar.append(m), approve=s.approve, brain=lambda kind="fast": s.mind, private=lambda: None, quick=lambda *a: None, stop=lambda extra: extra.stop(), shown=0,
                      draw=Fake(touch=lambda *a, **k: None), system=Fake(clip=Fake(look=lambda: ("text", s.copied)), selected=lambda w: s.copied))
        s.add = bulk.Bulk(s.host); s.host.owner = lambda do: s.add if do in s.add.DO else None; s.L.host = s.host; s.copied = ""
    def approve(s, what, item="", who="", many=()):
        s.asked.append((what, list(many))); return s.yes(len(s.asked), what, many) if callable(s.yes) else s.yes
    def open(s, name):
        if s.tab: s.tab.close()
        s.tab = lc.Tab(lc.pages()[0]["webSocketDebuggerUrl"]); s.n += 1; s.tab.js(f"location.href='{ROOT}?{s.n}#{name}'"); time.sleep(.6); end = time.time() + 8
        while time.time() < end and not ((w := s.d.current().read()).url.endswith(f"?{s.n}#{name}") and len(w.body) > 4): time.sleep(.1)
        s.w = s.d.current(); s.w.filled(); s.asked.clear(); s.bar.clear(); s.mind.n = 0; s.yes = True; s.brain.asked.clear()
    def id(s, label, n=0):
        for _ in range(30):
            hits = [r["id"] for r in s.w.steady().body if r["label"] == label and r["role"] != "Text"]
            if len(hits) > n: return hits[n]
            time.sleep(.1)
        raise LookupError(f"{label}: {s.w.url} {s.js('location.href')} {[r['label'] for r in s.w.body][:9]}")
    def run(s, goal, *plan):
        s.brain.plan = [p if isinstance(p, str) or callable(p) else json.dumps(p) + '\n{"do":"done","say":"All of it is done."}' for p in plan]; t = time.perf_counter()
        s.r = s.L.run(goal, s.d.current(), 5, s.d); s.ms = round(1000 * (time.perf_counter() - t)); print(f"     {s.ms} ms, {s.r['status']}: {s.r['say']}"); return s.r
    js = lambda s, x: s.tab.js(x)
    log = property(lambda s: s.js("S.log"))


CATS = ["Maya", "Priya", "Omar", "Rosa", "Tom"]


def words(T):
    """What a form says about a row, without a page."""
    who = "ada@example.com"; field = dict(id=1, role="Edit", label="E-mail", value=who)
    b = bulk.Bulk(None); b.terppilot = Fake(check=lambda: None)
    b.web = False                           # a native edit reports its current contents in value
    b.whole = lambda: [field]
    def told(line): b.seen = lambda: {1: field, 9: dict(id=9, role="Text", label=line)}; return b.saved([(field, who)], dict(parts=[who]), {1: 0})
    no = [f"{who} is already registered", f"A user with {who} already exists", f"{who} has already been invited", f"Duplicate entry '{who}' for key", f"The invitation to {who} was not sent", f"{who} ist bereits registriert"]; check("a form that says it has that one already did not take it", [told(x) for x in no] == no, [told(x) for x in no])
    yes = [f"Saved: {who}", f"{who} has been added", f"{who} Graz Edit Duplicate Delete", f"{who} Invoice: not sent"]; check("and a row that it took is saved", [told(x) for x in yes] == [None] * 4, [told(x) for x in yes])
    def drawn(*rounds):
        """A form that empties itself and is drawn anew: for each row what it said before the press, and what it says after."""
        b.whole, b.stood, out = lambda: [dict(field, value="")], None, []
        for was, now in rounds: b.seen = lambda: {9: dict(id=9, role="Text", label=now)}; out.append(b.saved([(field, who)], dict(parts=[who]), {1: field, 8: dict(id=8, role="Text", label=was)}))
        b.whole, b.stood = lambda: [field], None; return out
    got = [drawn((x, x), (x, x)) for x in ("Name * Pflichtfeld", "Nombre (obligatorio)", "Name * required")]; check("a mark that stood in the form all along is no refusal, in any language", got == [[None, None]] * 3, got)
    got = [drawn(("Name", x)) for x in ("Gespeichert. Keine Fehler", "Guardado. No hay errores", "Enregistr\u00e9. Aucune erreur", "Salvato. Nessun errore", "Saved. No error")]; check("nor is a line that says there was no error", got == [[None]] * 5, got)
    no = ["Fehler", "Keine Verbindung. Fehler", "Error: no hay sitio", "10 errors, invalid"]; got = [drawn(("Name", x), (x, x)) for x in no]; check("and a refusal is one, also when it stands there still from the row before", got == [[x, x] for x in no], got)
    shown = lambda cells, *said: bulk.Bulk.listed(dict(parts=cells), said); ben, al = ("2", "Ben Nair"), ("Al", "al@x.example")
    got = [shown(al, "Please enter a valid email address"), shown(ben, "step 2 of 3"), shown(ben, "2"), shown(al, "al@x.example is no address"), shown(("Max", "max@x.example"), "Max 20 letters")]; check("a short name or a number that is only a part of what is said does not show that row", not any(got), got)
    got = [shown(al, "Al", "al@x.example"), shown(al, "Al al@x.example Edit"), shown(al, "Al"), shown(ben, "2", "Ben Nair"), shown(("4711023",), "Customer 4711023 was created"), shown(("\u674e\u660e",), "\u5df2\u6dfb\u52a0\u674e\u660e")]; check("and a list that has it does", all(got), got)
    field["value"] = who = "al"; got = told("Please enter a valid email address"), told("Hello, and welcome to step 1"); check("he hears what the form wants, or that it did not react", got == ("Please enter a valid email address", "the form did not react"), got)


def alone(T):
    """A form in memory, with a list to choose from. What is said about it comes from the rows alone."""
    class Form:
        app = title = "Members"; breaks = None; blind, painted, text = False, None, ""
        def __init__(s, now, clears): s.now, s.clears, s.saved, s.at, s.snapshot = now, clears, [], dict(window_id=0), 0; s.read()
        def read(s): s.labels, s.rows = [], {i: dict(role="ComboBox" if k == "Diet" else "Edit", label=k, value=v) for i, (k, v) in enumerate(s.now.items(), 1)} | {9: dict(role="Button", label="Register", value=None)}; return s
        def call(s, what, element_token, value=None, **at):
            row = s.rows[int(element_token.split(":")[1])]
            if what == "set_value" and value == s.breaks: s.breaks = None; raise bulk.Trouble("the form is not there any more")
            if what == "set_value": s.now[row["label"]] = value
            else: s.saved.append(tuple(s.now.values())); s.now = {k: s.now[k] if k == "Diet" and not s.clears else "No preference" if k == "Diet" else "" for k in s.now}
            return dict(ok=True, text="")
    def fill(now, rows, goal="put these into the form", clears=True, yes=lambda what: True, options=None, breaks=None, beyond="", **more):
        form, asked, L, sheet = Form(now, clears), [], object.__new__(TerpPilot), [["Name", "Email", "Diet"], *rows]
        vars(L).update(guest=None, host=None, brain=Fake(knows="ben.nair@x.example"), spoken=goal, order=goal, goal=goal, steps=[], warned=set(), out=["", ""], lately=[], waited=0, began=1, first=0, report="", draft=None, check=lambda: None)
        form.options, form.breaks = options or {}, breaks; host = Fake(terppilot=L, hands=Fake(call=form.call), push=lambda **m: None, approve=lambda what, item="", many=(): (asked.append((what, list(many))), yes(what))[1], private=lambda: None, shown=0, addons={}, said=goal, system=None, gdocs=Fake(beyond=beyond, rows=lambda name: (list(enumerate(sheet)), "Members")))
        hand, step = bulk.Bulk(host), dict(do="each", rows="sheet Members", then=[9], **more)
        try:
            if breaks:
                try: hand.serve(step, form)
                except bulk.Trouble: pass                # and the planner tries once more
            said = hand.serve(step, form)
        except bulk.Trouble as e: said = f"{type(e).__name__}: {e}"
        return form.saved, asked, said
    ada, ben, cy = ("Ada Ort", "ada@x.example", "Vegan"), ("Ben Nair", "ben@x.example", ""), ("Cy Lund", "cy@x.example", "Halal"); heads = ("Name", "Email", "Diet")
    typed, empty, bens = (lambda: dict(zip(heads, ada))), (lambda: dict(Name="", Email="", Diet="No preference")), ben[:2] + ("No preference",)
    r = fill(typed(), [ada, ben, cy]); check("what he chose for the first one is not given to the next: that one gets what the form has by itself", r[0] == [ada, bens, cy], r); check("and the card says so", "2. Ben Nair, ben@x.example, Diet: as the form has it" in r[1][-1][1], r[1])
    r = fill(typed(), [ada, ben, cy], clears=False); check("a form that keeps the choice: the row without one is not saved, and named", r[0] == [ada, cy] and "Ben Nair: Diet is empty in this row, and the form still says Vegan" in r[2], r)
    r = fill(typed(), [ada[:2] + ("",), ben, cy], clears=False); check("nor when the sheet is empty for the first one as well: he chose it by hand", r[0] == [ada, cy] and "Ben Nair: Diet is empty in this row, and the form still says Vegan" in r[2], r)
    r = fill(typed(), [ada, ben, cy], options={3: []}); check("a list that shows none of its choices stops nothing", r[0] == [ada, bens, cy], r)
    r = fill(empty(), [ada, ben, cy]); check("in a form that nobody has begun it is what stands there", r[0] == [ada, bens, cy] and "2. Ben Nair, ben@x.example, No preference" in r[1][-1][1], r)
    r = fill(typed(), [cy, ("Ada Ort", "ada@x.example", ""), ben]); check("the row that stands in the form goes first and keeps what he chose", r[0] == [ada, cy, bens], r)
    every, no = "Do this for everybody in that sheet.", lambda what: "for this row" not in what
    r = fill(empty(), [ada, ben, cy], every, yes=no); check("he did the first one and saved it: he is asked about that one, and it is left out", r[0] == [bens, cy] and len(r[1]) == 2 and "1. Ada Ort, ada@x.example, Vegan" in r[1][0][1] and "Left out: Ada Ort." in r[1][1][1] and "Left out: Ada Ort." in r[2], r)
    di = ("Di Marsh", "di@x.example", "Vegan"); r = fill(empty(), [ada, ben, cy, di], every, yes=no, breaks="Halal"); check("the try breaks while a later row is typed in: the next one still leaves out the row he did himself", r[0] == [bens, cy, di] and "Left out: Ada Ort." in r[1][-1][1] and "Left out: Ada Ort." in r[2], r)
    other = ("Ada Ort", "", "Halal"); r = fill(typed(), [other, ada], every); check("two with the same name: the one whose email is there goes first, and the other gets none", r[0] == [ada, other], r)
    r = fill(typed(), [ada, ben, cy], every, yes=no); check("it still stands in the form: it is saved with the others, without a question", r[0] == [ada, bens, cy] and len(r[1]) == 1, r)
    r = fill(empty(), [ada, ben, cy], "I did Ada and the third one, do the others", skip=["Ada", 3]); check("he says which ones he did", r[0] == [bens] and len(r[1]) == 1 and "Left out: Ada Ort, Cy Lund." in r[1][0][1], r)
    r = fill(empty(), [ada, cy], beyond="The sheet has 2 more rows"); check("the sheet has more than this list: the card says so, and so does he hear at the end", "The sheet has 2 more rows." in r[1][0][1] and r[2].endswith("The sheet has 2 more rows."), r)
    r = fill(empty(), [ada, ben, cy], skip=["Zoe"]); check("a name that is in no row: nothing is saved", r[0] == [] and not r[1] and "Zoe" in r[2], r)
    his = ("Ben Nair", "ben.nair@x.example", "None"); r = fill(empty(), [ada, his, cy]); check("the address of his own account stood on the card and had its yes: that row goes in like any other", r[0] == [ada, his, cy] and len(r[1]) == 1, r)
    r = fill(empty(), [ada, ("Ben Nair " * 20, *his[1:]), cy]); check("one that the card had no room for is left out, and the others go in", r[0] == [ada, cy] and "address of your Claude account" in r[2], r)


def lists(T):
    T.open("feed"); T.run("like every post about cats on this page", dict(do="each", id=T.id("Like Maya's post"), only="about cats"))
    check("only the ones that fit are liked, also far down, and what was liked already stays", T.log == ["like " + w for w in CATS], T.log)
    check("one question for the whole list, and no yes for likes", T.mind.n == 1 and not T.asked and len(T.brain.asked) == 1, (T.mind.n, T.asked, len(T.brain.asked)))
    check("the bar says how far it is", [m["text"] for m in T.bar] == [f"{n} of 5" for n in range(1, 6)], T.bar)
    check("what is told is what was counted", T.r["report"] and "all 5" in T.r["say"] and "did not fit" in T.r["say"] and "already" in T.r["say"], T.r)
    T.run("undo that"); check("undo takes all of them back", T.log[5:] == ["unlike " + w for w in reversed(CATS)], T.log)
    T.open("plain"); T.run("like all of them", dict(do="each", id=T.id("Like")))
    check("buttons that are all called the same: every one once, the one that is on stays on", len(T.log) == 15 and len(set(T.log)) == 15 and "unlike Hugo" not in T.log, T.log)
    T.open("todo"); T.run("mark all of these as done", dict(do="each", id=T.id("Task number 1 for the shop")))
    check("27 boxes ticked, nothing unticked, and the newsletter is no task", T.log == [f"tick {i}" for i in range(1, 31) if i % 10] and "all 27" in T.r["say"], (T.log, T.r["say"])); print(f"     {T.ms / 27:.0f} ms for each")
    T.open("todo"); T.run("just the first two and the fourth", dict(do="each", id=[T.id("Task number 1 for the shop"), T.id("Task number 2 for home"), T.id("Task number 4 for the shop")]))
    check("certain ones: exactly these", T.log == ["tick 1", "tick 2", "tick 4"], T.log)
    T.open("window"); T.run("archive the first 25", dict(do="each", id=T.id("Archive"), most=25))
    check("a list that uses its rows again: 25 different ones, in order", T.js("S.done") == list(range(1, 26)), T.js("S.done"))


def yes(T):
    T.open("mail"); T.yes = lambda n, what, many: T.js("S.add('Grandma');1") or True if n == 1 else True
    T.run("unsubscribe from all of these", dict(do="each", id=T.id("Unsubscribe")))
    first, second = T.asked[0], T.asked[1] if len(T.asked) > 1 else ("", [])
    check("the yes shows every item", len(first[1]) == 7 and "Shop A" in first[1][0] and "Old Forum" in first[1][6] and '"Unsubscribe"' in first[0], first)
    check("the question after the press is asked too, with what it says, once for the list", len(T.asked) == 2 and "Yes, unsubscribe" in second[0] and "Stop all mail" in second[1][0] and len(second[1]) == 8, T.asked)
    check("one that came onto the page after the yes is left alone, and that is told", "off Grandma" not in T.log and len(T.log) == 7 and "1 more came up" in T.r["say"], (T.log, T.r["say"]))
    T.open("mail"); T.yes = lambda n, what, many: T.js("S.swap('Travel Club','Your Pension');1") or True if n == 1 else True
    T.run("unsubscribe from all of these", dict(do="each", id=T.id("Unsubscribe")))
    check("one that says something else after the yes is not pressed", "off Your Pension" not in T.log and len(T.log) == 6 and "Travel Club" in T.r["say"], (T.log, T.r["say"]))
    T.open("mail"); T.js("S.extra=n=>' You can come back.'.repeat(40)+(n==='Daily Deals'?' This costs 50 dollars.':'');1"); T.yes = lambda n, what, many: n < 3
    T.run("unsubscribe from all of these", dict(do="each", id=T.id("Unsubscribe")))
    check("a question that says something else only far down in a long text is asked again", len(T.asked) == 3 and T.log == ["off Shop A"] and "more characters" in T.asked[2][1][-1], (T.log, T.asked))
    T.open("orders"); T.yes = lambda n, what, many: T.js("S.first();1") or True
    T.run("delete all of these orders", dict(do="each", id=T.id("Delete")))
    check("the list moves down by one after the yes: the new one on top is not deleted", len(T.log) == 5 and "delete Wedding ring" not in T.log and len(T.asked) == 1, (T.log, T.asked))
    T.open("orders"); T.yes = False; T.run("delete all of these orders", dict(do="each", id=T.id("Delete")))
    check("no is no", T.log == [] and T.r["status"] == "declined" and len(T.asked) == 1 and len(T.brain.asked) == 1, (T.log, T.r))


    T.open("mail"); T.yes = lambda n, what, many: n == 1; T.run("unsubscribe from all of these", dict(do="each", id=T.id("Unsubscribe")))
    check("yes to the list and no to the question behind it: nothing is confirmed, and it says where it stands", T.log == [] and len(T.asked) == 2 and "0 of 7" in T.r["say"] and "Shop A" in T.r["say"], (T.log, T.r["say"]))
    import app, words; what, many = T.asked[0]; s = app.Session.__new__(app.Session); out, said = [], []
    def speak(question):
        said.append(question)
        s.answer(True, "click", s.pending)
    # The simulated voice answers synchronously. An exception reaches the runner instead of stranding a waiting thread.
    s.__dict__.update(asking=threading.Lock(), showing=threading.Lock(), mode="", state="idle", alone=True, worker=None,
                      terppilot=None, pending=None, lastly="", push=lambda **m: out.append(m), log=lambda *a, **k: None, speak=speak)
    got = s.approve(what, "", many=many)
    check("in the app: every item on the card, the first three and how many more in the voice, and it is known as that question", got is True and out[0]["many"] and out[0]["item"].split("\n") == many and
          "Travel Club" in said[0] and "Your Bank" not in said[0] and "4 more" in said[0] and "each of these 7" in said[0] and words.puts(said[0], what), (said, out))


def stops(T):
    T.open("todo"); T.host.push = lambda **m: (T.bar.append(m), m.get("text") == "6 of 27" and setattr(T.L, "halted", True))
    T.run("mark all of these as done", dict(do="each", id=T.id("Task number 1 for the shop"))); time.sleep(.3)
    check("stop: nothing more is pressed, and it says how far it got", T.log == [f"tick {i}" for i in range(1, 6)] and T.r["status"] == "stopped" and "5 of 27" in T.r["say"], (T.log, T.r))
    rows = [m for m in T.bar if m.get("t") == "bulk"]; check("the bar gets the count as numbers too, the same as in the words", len(rows) > 5 and all(m["text"] == f"{m['n']} of {m['of']}" for m in rows[-6:]), rows[-6:])
    T.host.push = lambda **m: T.bar.append(m); T.run("undo that"); check("undo works after a stop as well", T.log[5:] == [f"untick {i}" for i in (5, 4, 3, 2, 1)], T.log)
    T.open("todo"); T.run("just the first two", dict(do="each", id=[T.id("Task number 1 for the shop"), T.id("Task number 2 for home")])); T.js("document.querySelectorAll('input')[0].click();S.log.length=0"); T.run("undo that")
    check("undo leaves what he changed himself, and says so", T.log == ["untick 2"] and "1 of 2" in T.r["say"], (T.log, T.r["say"]))
    T.open("dead"); T.run("pin all of them", dict(do="each", id=T.id("Pin")), '{"do":"fail","say":"Pinning does nothing here."}')
    check("buttons that do nothing: it gives up after two and claims nothing", len(T.log) == 2 and T.r["status"] == "fail", (T.log, T.r))
    T.open("todo"); lc.tab(ROOT + "#orders"); back = []
    def other(**m):
        if m.get("text") == "4 of 27" and not back:
            back.append(1); w = T.d.current(); w.click(next(t for t in page.tabs(T.hwnd) if not t["selected"])); time.sleep(.6)
    T.host.push = other; T.run("mark all of these as done", dict(do="each", id=T.id("Task number 1 for the shop")), '{"do":"fail","say":"Another tab."}')
    check("another tab comes to the front: nothing is pressed there", T.log == ["tick 1", "tick 2", "tick 3"] and T.r["status"] == "fail" and "another page" in T.why, (T.log, T.r, T.why)); T.host.push = lambda **m: T.bar.append(m)
    T.tab.close(); lc.reuse(T.h, ROOT + "#feed"); T.tab = None


def forms(T):
    T.open("form"); names = [f"Person {i}" for i in range(1, 31)]; T.copied = "Name\tE-mail\tPlan\tPaid\n" + "\n".join(f"{n}\tp{i}@example.com\t{['Free', 'Plus', 'Pro'][i % 3]}\t{'yes' if i % 2 else 'no'}" for i, n in enumerate(names, 1))
    T.copied = T.copied.replace("E-mail", "Email"); T.run("put these thirty rows into the form", dict(do="each", rows="clipboard", then=[T.id("Add customer")]))
    want = [[n, f"p{i}@example.com", ["Free", "Plus", "Pro"][i % 3], bool(i % 2)] for i, n in enumerate(names, 1)]
    check("thirty rows, every field right, in order", T.js("S.rows") == want, T.js("S.rows")); print(f"     {T.ms / 30:.0f} ms for each row")
    check("one yes, with every row on it", len(T.asked) == 1 and len(T.asked[0][1]) == 31 and "Person 30" in T.asked[0][1][30] and "p30@example.com" in T.asked[0][1][30], T.asked[0][1][-1])
    T.open("form"); T.copied = "Ada,ada@example.com,Pro\nBo,not-an-email,Free\nCy,cy@example.com,Gold\nDee,dee@example.com,Plus"
    T.run("put these into the form", dict(do="each", rows="clipboard", then="Add customer"), lambda: json.dumps(dict(do="each", rows="clipboard", then="Add customer", fill={str(T.id("Name")): 1, str(T.id("Email")): 2, str(T.id("Plan")): 3})) + '\n{"do":"done"}')
    check("no names over the columns: the planner is told and says which is which", "no field of the same name" in T.brain.asked[1] and [r[0] for r in T.js("S.rows")] == ["Ada", "Dee"], (T.js("S.rows"), T.r))
    check("rows the form does not take are named, with why", "Bo" in T.r["say"] and "not complete" in T.r["say"] and "Cy" in T.r["say"] and "options" in T.r["say"], T.r["say"])
    T.open("form"); T.yes = False; T.run("put these into the form", dict(do="each", rows=[["Name", "Email"], ["Ada", "a@b.c"]], then="Add customer"))
    check("no: the form stays empty", T.js("S.rows") == [] and T.js("document.querySelector('input').value") == "" and T.r["status"] == "declined", T.r)
    T.open("form"); push, grey, rows = T.host.push, lambda off: T.js(f"document.querySelector('button').disabled={off}"), [["Name", "Email"]] + [[f"P{n}", f"p{n}@example.com"] for n in range(1, 7)]; each = json.dumps(dict(do="each", rows=rows, then="Add customer"))
    T.host.push = lambda **m: (T.bar.append(m), m.get("text") == "2 of 6" and len(T.brain.asked) == 1 and grey("true")); T.run("put these six people into the form", each, *[lambda: grey("false") or each + '\n{"do":"done"}'] * 2); T.host.push = push         # twice: the page changes as it answers, and then it can be asked again
    check("the button is grey for three of six, so it stops; at the second try all six are in once, and it says six", sorted(r[0] for r in T.js("S.rows")) == [f"P{n}" for n in range(1, 7)] and "1 of 6 done" in T.brain.asked[1] and T.r["say"] == "Done, all 6.", (T.js("S.rows"), T.r, T.bar[-1:]))


def odd(T):
    """What goes wrong on real pages."""
    push = T.host.push
    for sign in ("いいね", "♥", "Gefällt mir"):
        T.open("signs"); T.run("like all of them", dict(do="each", id=T.id(sign))); check(f"{sign}: only that very button, not the one that deletes", T.log == [f"{sign} {x}" for x in ("Berg", "See", "Wald")], T.log)
    T.open("popup"); T.run("star all", dict(do="each", id=T.id("Star")))
    check("something with a button of its own comes up over the list: it is not pressed, and named", T.log == ["star 1", "star 2"] and "Get Premium" in T.r["say"], (T.log, T.r["say"]))
    T.open("bars"); T.run("like all of them", dict(do="each", id=T.id("Like")))
    check("bars at the top and the bottom are never pressed, and only the last one stays under them", len(T.log) == 14 and not any(x.startswith("bar") for x in T.log) and "lies over it" in T.r["say"], (T.log, T.r["say"]))
    T.open("plain"); T.run("like three and answer two", json.dumps(dict(do="each", id=T.id("Like"), most=3)) + "\n" + json.dumps(dict(do="each", id=T.id("Reply"), most=2)) + '\n{"do":"done"}')
    check("two lists in one request: each has its own number", T.log[:3] == ["like Maya", "like Theo", "like Priya"] and [len(m) for _, m in T.asked] == [2] and len(T.log) == 5, (T.log, T.asked))
    T.open("plain"); once, first = [], T.id("Like")
    def hiccup(**m):
        if m.get("text") == "3 of 15" and not once: once.append(1); raise bulk.Trouble("a hiccup")
    T.host.push = hiccup; T.run("like all of them", *[dict(do="each", id=first)] * 2); T.host.push = push
    check("it breaks off and is tried again: it goes on, takes nothing back and counts right", len(T.log) == 15 and not any(x.startswith("unlike") for x in T.log) and "all 15" in T.r["say"], (T.log, T.r["say"]))
    T.open("endless"); T.run("like five posts about cats", dict(do="each", id=T.id("Like"), only="about cats", most=5)); check("a page without an end and nothing that fits: it gives up by itself", T.log == [] and 1 < T.mind.n < 9 and T.r["status"] == "done", (T.mind.n, T.r))
    T.open("big"); i = T.id("Star"); threading.Timer(1, lambda: setattr(T.L, "halted", True)).start(); T.run("star all", dict(do="each", id=i)); check("1500 of them: stop is heard while it still looks for them", T.ms < 3500 and T.r["status"] == "stopped" and len(T.log) < 5, (T.ms, T.log))
    T.open("form"); T.yes = False; name = os.path.join(tempfile.mkdtemp(), "new people.csv"); open(name, "w", encoding="utf-8").write("Name,Email\nAda,a@b.c\n"); T.run("put the file in", dict(do="each", rows=name, then="Add customer"))
    check("rows from a file: the card says which file", T.asked and T.asked[0][1][0] == "From new people.csv:" and "a@b.c" in T.asked[0][1][-1], T.asked); os.remove(name); os.rmdir(os.path.dirname(name))
    T.open("wide"); rows = [[f"Field {k}" for k in range(1, 41)], *([f"{a}{k}" for k in range(1, 41)] for a in "ab")]; T.run("put both in", dict(do="each", rows=rows, then="Save"))
    check("a form with forty fields has the time it needs", T.js("S.rows") == rows[1:], (T.r, T.js("S.rows")))
    looked, real = [], bulk.Path.is_file; bulk.Path.is_file = lambda s: looked.append(str(s)) or real(s); T.host.system.files = Fake(find=lambda *a: ([], 0, []))
    T.run("put the file in", dict(do="each", rows="//somewhere.invalid/x/people.csv", then="Add customer"), '{"do":"fail","say":"No such file."}'); bulk.Path.is_file = real; check("another PC's folder is not even asked for", looked == [] and "no file" in T.why, (looked, T.why))
    said = lambda n: [x["label"] for x in page.tidy([dict(id=0, role="Group", label=" ".join(n) + " loose words", at=(0, 0, 1000, 50), selected=None)] + [dict(id=k + 1, role="Button", label=x, at=(k * 50, 5, k * 50 + 40, 45), selected=None) for k, x in enumerate(n)]) if x["role"] == "Text"]
    names = "Alpha Bravo Charlie Delta Echo Foxtrot Golf Hotel India Juliet Kilo Lima".split(); check("of a row with many buttons only its loose words are added", said(names) == ["loose words"], said(names))


def tongues(T):
    """Buttons in other languages: a list of them waits for a yes, a single one too if he did not say it himself."""
    names = "Unsubscribe|Block|Leave group|Report|Unfollow|Decline|Cancel|Abbestellen|Blockieren|Gruppe verlassen|Melden|Nicht mehr folgen|Ablehnen|Kündigen|Archivieren|Se désabonner|Bloquer|Quitter le groupe|Signaler|Ne plus suivre|Refuser|Résilier|Cancelar suscripción|Bloquear|Salir del grupo|Denunciar|Dejar de seguir|Rechazar|" \
            "Annulla iscrizione|Blocca|Esci dal gruppo|Segnala|Non seguire più|Rifiuta|Cancelar inscrição|Sair do grupo|Deixar de seguir|Recusar|Zablokuj|Opuść grupę|Odrzuć|Uitschrijven|Blokkeren|Afwijzen|Engelle|Gruptan ayrıl|Reddet".split("|")
    show = lambda label, n=12, ask=None: (T.js(f"S.draw({json.dumps(label)},{n},{json.dumps(ask)});1"), T.asked.clear(), time.sleep(.15))
    T.open("ends"); T.yes = False; early = []
    for x in names:
        show(x); T.run("do that for all of these", dict(do="each", id=T.id(x)))
        if T.log or len(T.asked) != 1 or len(T.asked[0][1]) != 12: early.append((x, T.log, T.asked))
    check(f"{len(names)} names in nine languages, twelve of each: nothing is pressed before the yes, and one card shows all twelve", not early, early)
    T.yes = True; show("Blockieren"); T.run("blockier sie alle", dict(do="each", id=T.id("Blockieren"))); check("with the yes all twelve are done", len(T.log) == 12 and len(T.asked) == 1, (T.log, T.asked))
    show("Blockieren", 4, ["Tom wirklich blockieren?", "Nicht blockieren", "Blockieren"]); T.run("blockier sie alle", dict(do="each", id=T.id("Blockieren")))
    check("the question behind it: the button that does it, never Nicht blockieren", T.log and len(T.log) == 4 and not any(x.startswith("NO") for x in T.log), (T.log, T.asked))
    show("Ne plus suivre", 3, ["Ne plus suivre ?", "Annuler", "Ne plus suivre"]); T.run("ne les suis plus", dict(do="each", id=T.id("Ne plus suivre"))); check("a button with a no in its own name", len(T.log) == 3 and not any(x.startswith("NO") for x in T.log), (T.log, T.r))
    show("Zapfeln"); T.yes = False; T.run("do that for all of these", dict(do="each", id=T.id("Zapfeln"))); check("a word nobody knows: twelve ask", T.log == [] and len(T.asked) == 1, (T.log, T.asked))
    show("Zapfeln", 5); T.run("do that for all of these", dict(do="each", id=T.id("Zapfeln"))); check("five of them do not", len(T.log) == 5 and not T.asked, (T.log, T.asked))
    show("Gefällt mir"); T.run("like all of these", dict(do="each", id=T.id("Gefällt mir"))); check("twelve likes do not ask", len(T.log) == 12 and not T.asked, (T.log, T.asked))
    for said, x, presses, asks in (("have a look at this page", "Block", 0, 1), ("have a look at this page", "Gruppe verlassen", 0, 1), ("block the first one", "Block", 1, 0), ("blockier den ersten", "Block", 1, 0), ("don't block anybody", "Block", 0, 1), ("press the second button", "Unsubscribe", 0, 1)):
        show(x, 3); T.run(said, dict(do="click", id=T.id(x, "second" in said))); check(f"{said!r} and a press on {x}: {asks} question", len(T.log) == presses and len(T.asked) == asks, (T.log, T.asked, T.r))


def native(T):
    """The same in a program of its own, not a web page."""
    desk = Desk("bulk"); T.asked.clear(); T.yes = True
    try:
        time.sleep(1); w = next(x for x in T.h.call("list_windows", pid=desk.pid)["data"]["windows"] if x.get("title") == "Order Desk"); front, only = T.d.front, T.d.only
        T.d.only = only | {desk.pid}; T.d.front = w["window_id"]; T.w = T.d.current()
        T.run("put these orders in", dict(do="each", rows=[["Customer", "Item", "Quantity", "Priority", "Gift wrap"], ["Ada", "Lamp", "2", "High", "yes"], ["Bo", "", "1", "Low", "no"], ["Cy", "Mat", "5", "Low", "no"]], then=["Save order", "New order"]),
              '{"do":"fail","say":"no plan"}')
        new = [[o["customer"], o["item"], o["qty"], o["priority"], o["gift"]] for o in desk.state()["orders"][4:]]
        check("a program's form: the rows that can be saved are, the other one is named with why", new == [["Ada", "Lamp", 2, "High", True], ["Cy", "Mat", 5, "Low", False]] and "Bo" in T.r["say"] and "required" in T.r["say"], (desk.state(), T.r))
        check("with one yes", len(T.asked) == 1 and len(T.asked[0][1]) == 4, T.asked); print("     asked:", *T.asked[0][1], sep="\n       ")
    finally: desk.close(); T.d.front, T.d.only = front, only


def claude(T):
    """The real planner with everything it is told in the app: does it take the one step for it, and the right items?"""
    import importlib, inspect, brain, host
    from pilot import DESK, SYSTEM
    ways = [getattr(importlib.import_module(n), c).PROMPT for n, c in host.ADDONS.items()]
    T.L.brain = brain.make("brain", SYSTEM + DESK + "".join("\n\n" + inspect.cleandoc(p) for p in ways) + "\n\nWhich step fits:\n" + "\n".join("- " + line for _, line in host.FITS)).warm()
    T.mind = host.Mind(); T.mind.warm(); T.copied = "Name\tEmail\tPlan\tPaid\nAda\tada@example.com\tPro\tyes\nBo\tbo@example.com\tFree\tno\nCy\tcy@example.com\tPlus\tyes"
    for page_, goal, right in (("feed", "like every post about cats on this page", lambda: T.log == ["like " + w for w in CATS]),
                               ("todo", "mark all of these as done", lambda: T.log == [f"tick {i}" for i in range(1, 31) if i % 10]),
                               ("mail", "unsubscribe from all of these except my bank and the old forum", lambda: sorted(T.log) == ["off " + x for x in ("Daily Deals", "Game Store", "Garden Weekly", "Shop A", "Travel Club")] and len(T.asked) == 2),
                               ("form", "put the rows I copied into this form", lambda: [r[0] for r in T.js("S.rows")] == ["Ada", "Bo", "Cy"] and T.js("S.rows")[0][2:] == ["Pro", True]),
                               ("orders", "delete the first three orders", lambda: len(T.log) == 3 and T.asked)):
        T.open(page_); T.run(goal); ok = right(); check(goal, ok, (T.log, T.r, T.asked)); print("     ", [{k: v for k, v in s.items() if k != "ms"} for s in T.r["steps"]], T.r["calls"], "answers from the planner, first press after", T.r["first_action_ms"], "ms")


def main():
    T = Lab(); only = sys.argv[1:] or ["words", "alone", "lists", "yes", "stops", "forms", "odd", "tongues", "native"]
    passed = False
    try:
        for part in only: print("--", part); globals()[part](T)
        print(f"{good}/{good + bad}", flush=True)
        passed = good > 0 and not bad
    except Exception:
        import traceback; traceback.print_exc(); sys.stderr.flush()
    finally: T.d.watching = False; lc.stop(); T.h.close()
    os._exit(int(not passed))


if __name__ == "__main__":
    main()
