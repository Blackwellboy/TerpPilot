"""What he does and says on the way through a guide: another button, everything at once, "nothing happened", "just do it for me".

    TERPPILOT_LAB=guide python lab/aside.py lab/guide_words_test.py [-v]
    TERPPILOT_LAB=guide python lab/aside.py lab/guide_words_test.py claude [-v]       the real brains instead, and what they say to print

Without "claude" there is no model: the guide's brain and the lead's brain are scripts that read the same text the real ones get. The page, the guide, the lead with its
rules about what needs a yes, and the way from his words to a press are the real ones. What counts is what the page itself says afterwards.
"""
from here import LAB, ROOT, SCRATCH
import functools, http.server, json, queue, re, sys, threading, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import guide, guide_test as gt, host as hosts, lab_chrome as lc, page
from desktop import Desktop; from draw import Draw; from hands import Hands; from pilot import TerpPilot

P, V, good, bad = time.perf_counter, "-v" in sys.argv, 0, 0
HOME = Path(SCRATCH + "/words"); HOME.mkdir(parents=True, exist_ok=True)


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:900]}", flush=True)


class Brain:
    """Answers with what a script makes of the text."""
    long, name, short, slow, dropped = 10 ** 9, "script", True, False, False

    def __init__(self, think, wait=.3): self.think, self.wait, self.asked, self.gave = think, wait, [], []
    def ask(self, text, on_text=None, picture=None):
        self.asked.append(text); V and print("      asked:", text[-700:].replace("\n", " / ")); time.sleep(self.wait)
        out = self.think(text) + "\n"; V and print("      answers:", out)
        self.gave.append(out); on_text and on_text(out); return dict(text=out, final=out, first=0, total=0)
    def gone(self): return False
    def drop(self): return False
    def close(self): pass


def rows(text): return [(int(i), role, label) for i, role, label in re.findall(r'(?m)^\[(\d+)\] (\w+) "([^"]*)"', text)]
def one(text, label, nth=0): return [i for i, _, x in rows(text) if x.startswith(label)][nth]
def lines(*steps): return "\n".join(json.dumps(s) for s in steps)
def aside(text): return dict(tell="Nothing is broken, that takes a second.") if "He says" in text else dict(tell="That is Log in, it needs an account first.") if "He did something else" in text else {}


def harbor(text):
    """The sign-up, as the real brain gives it: the step for now, and those it foresees."""
    then, form = lambda **s: dict(then=s), "First name" in text
    mail, word = then(on="Email", role="edit", act="type", text="maya@harbor.example", say="Type your email."), then(on="Password", role="edit", act="type", say="Make up a password.")
    land = then(on="Country: not chosen", act="choose", text="Portugal", say="Choose Portugal.")
    if not form: return lines(dict(on=one(text, "Sign up"), act="click", say="Click Sign up.", **aside(text)), dict(why="It makes your account."), then(on="First name", role="edit", act="type", text="Maya", say="Type Maya."), mail, word, land)
    if 'edit "First name" = "Maya"' not in text: return lines(dict(on=one(text, "First name"), act="type", text="Maya", say="Type Maya.", **aside(text)), {}, mail, word, land)
    if 'edit "Email" = "maya' not in text: return lines(dict(on=one(text, "Email"), act="type", text="maya@harbor.example", say="Type your email.", **aside(text)), {}, word, land)
    if '"Password" (empty)' in text: return lines(dict(on=one(text, "Password"), act="type", say="Make up a password.", **aside(text)), {}, land)
    if "Country: Portugal" not in text: return lines(dict(on=one(text, "Country"), act="choose", text="Portugal", say="Choose Portugal.", **aside(text)))
    return lines(dict(act="scroll", way="down", say="Scroll down."))


def team(text):
    theo, names = [i for i, _, x in rows(text) if x == "Edit"], [x for _, _, x in rows(text)]
    if "Save and close" not in names:
        return lines(dict(end="Theo is an editor now.")) if re.search(r"Theo Brandt\b.{0,45}\bEditor\b", text, re.S) else lines(dict(on=theo[1], act="click", say="Press Edit, next to Theo."), dict(seen=[dict(shows="Role")]), dict(then=dict(on="Role", role="combobox", act="choose", text="Editor", say="Set Role to Editor.")))
    if "Priya Nair Role" in text: return lines(dict(on=one(text, "Cancel"), act="click", say="Press Cancel.", **(dict(tell="That is Priya's, not Theo's.") if "something else" in text else {})))
    if 'Goal: "remove' in text: return lines(dict(on=one(text, "Remove person"), act="click", say="Press Remove person."))
    if 'combobox "Role" = "Editor"' not in text: return lines(dict(on=one(text, "Role"), act="choose", text="Editor", say="Set Role to Editor."), {}, dict(then=dict(on=one(text, "Save and close"), act="click", say="Press Save and close.")))
    return lines(dict(on=one(text, "Save and close"), act="click", say="Press Save and close."))


def lead(text):
    """The planner, which does what the guide's line about its step says, and nothing it was not told."""
    m = re.findall(r"wants you to do its step \d+ for him: (\w+) \w+ \"([^\"]*)\"(?: \[(\d+)\])?(?: \"([^\"]*)\")?", text)
    if "the guide has gone on" in text: return "done"
    if not m: return "fail \"nobody told me which step\""
    act, label, i, value = m[-1]
    i = i or re.search(rf'"id": (\d+), "role": "(?:Edit|Button)", "name": "{label}"', text)[1]          # a classic window has other numbers for the lead
    return f"click {i}\ndone changed {i}" if act == "click" else f'set {i} "{value}"\ndone' if value else 'ask "What should I type there?"'


class Drawn(Draw):
    """The real drawing add-on. What it was asked to point at is written down."""
    def __init__(self, host): super().__init__(host); self.points = []
    def show(self, shapes, window):
        on = next((s["on"] for s in shapes if s["k"] == "ring"), None)
        if on is not None: self.points.append((P(), window.rows[on]["label"], window.rows[on]["at"]))
        return super().show(shapes, window)


class Session:
    """What the host and the lead need of the app: a queue of requests, a card for the yes, a voice that is only written down."""
    def __init__(self, hands, desktop, brain):
        self.hands, self.desktop, self.data, self.recent, self.state, self.jobs = hands, desktop, HOME, [], "live", queue.Queue()
        self.said, self.held, self.did, self.yes, self.asking = [], [], [], False, threading.Lock()
        self.voice = type("Voice", (), dict(know=lambda self, x: None))()
        self.terppilot = TerpPilot(hands, brain, self.approve, lambda kind, **f: V and print("      lead", kind, str(f)[:200]))
        self.host = self.terppilot.host = hosts.Host(self); self.host.draw_ = Drawn(self.host)
        self.host.addons.update(draw=self.host.draw_, guide=guide.Guide(self.host)); desktop.more = lambda: "\n" + self.host.around()
        threading.Thread(target=self.work, daemon=True).start()
    def push(self, **d): pass
    def log(self, kind, **d): V and print("      log", kind, d)
    def speak(self, text): self.said.append(text.removeprefix("[read] ")); V and print("      says:", text)
    def approve(self, what, chosen): self.held.append(what); return self.yes
    def errand(self, text, wait=60, window=None, **more):
        back = queue.Queue(); back.window = window; self.did.append(text); self.jobs.put((text, back)); return back.get(timeout=wait)
    def work(self):
        page.client()
        while True:
            text, back = self.jobs.get()
            try: r = self.terppilot.run(text, self.desktop.known(back.window) if back.window else self.desktop.current(), 4, self.desktop, [])
            except Exception as e: r = dict(status="error", say=repr(e))
            V and print("      result", text, r["status"], r["say"]); back.put(r)


def main():
    for n, x in dict(harbor=gt.HARBOR, team=gt.TEAM).items(): (HOME / f"{n}.html").write_text(x, "utf-8")
    quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=str(HOME)))
    threading.Thread(target=server.serve_forever, daemon=True).start(); site = f"http://127.0.0.1:{server.server_port}"
    real = Hands("guidewords"); real.call("set_agent_cursor_enabled", enabled=False)
    web = gt.Web(real, site + "/harbor.html"); d = Desktop(real, only={web.pid}); d.front = web.hwnd
    leads = Brain(lead); s = Session(real, d, leads); g, S = s.host.guide, s
    stuck, offer, tab = guide.STUCK, guide.OFFER, guide.tabbed

    def start(where, goal, think):
        g.stop(); web.go(f"{site}/{where}.html", 1); S.said, S.held, S.did, S.yes = [], [], [], False; S.host.draw_.points = []; leads.asked = []
        S.host.minds = {k: Brain(think, t) for k, t in (("deep", .5), ("fast", .3))}
        g.serve(dict(do="guide", goal=goal), d.current()); return S.host.minds["deep"]

    def until(ok, wait=6):
        end = P() + wait
        while P() < end:
            if ok(): return True
            time.sleep(.02)
        return False
    points = lambda: [x for _, x, _ in S.host.draw_.points]
    at = lambda label, wait=6: until(lambda: points()[-1:] == [label] and g.lesson.step, wait) and not time.sleep(.05)     # the line comes right after the pointer
    window = lambda: page.Page(None, 0, web.hwnd)
    def tap(label, nth=0): r = [r for r in window().steady().body if r["label"].startswith(label) and r["role"] not in ("Text", "DataItem")][nth]; window().tap((r["at"][0] + r["at"][2]) // 2, (r["at"][1] + r["at"][3]) // 2)
    def fill(i, text): web.js(f"$('{i}').focus();1"); window().chars(text); time.sleep(.15)

    def live():
        """The real brains: what does he hear, and does the lead do the one step he hands over?"""
        import brain as brains; from pilot import DESK, SYSTEM
        S.terppilot.brain = brains.make("brain", SYSTEM + DESK + S.host.prompt()).warm('Warm up. Reply with {"do":"look"} only.')
        start("team", "change Theo's role to Editor", team); g.stop(); S.said.clear(); S.host.minds = minds = dict(fast=hosts.Mind(), deep=hosts.Mind("thinker")); [m.warm() for m in minds.values()]
        heard = lambda n, wait=9: until(lambda: len(S.said) > n, wait) and (time.sleep(1.5) or S.said[n:])
        g.serve(dict(do="guide", goal="change Theo's role to Editor"), d.current()); print("start:", heard(0)); n = len(S.said)
        tap("Edit", 2); print("he opened Priya instead:", heard(n)); check("the way back to Theo", points()[-1] in ("Cancel", "Edit"), points()); n = len(S.said)
        S.errand("is that right?"); print("is that right?", heard(n)); n = len(S.said)
        S.errand("I have no idea what this window wants from me"); print("(through the lead) no idea what this window wants:", heard(n, 14)); n = len(S.said)
        for _ in range(5):
            if not g.going(): break
            k, was = len(S.said), g.lesson.n; t = P(); S.errand("ugh, just do it for me"); ok = until(lambda: not g.going() or g.lesson.n > was, 25); print(f"do it for me: {ok}, {P() - t:.1f} s, crew {web.js('S.crew')}"); until(lambda: not g.going() or g.lesson.step, 9)
        check("every step handed over, one at a time: Theo is an editor, the others are as they were", web.js("S.crew") == {"Ada Lindt": "Viewer", "Theo Brandt": "Editor", "Priya Nair": "Editor"} and not web.js("S.gone.length"), web.js("S.crew"))
        print("all he heard:", S.said, "| clicks:", web.js("S.clicks"), "| asked for a yes:", S.held)

    try:
        if "claude" in sys.argv: return live()
        # he presses something else, and hears why that is not it
        start("harbor", "sign up as Maya, maya@harbor.example, from Portugal", harbor); at("Sign up"); time.sleep(1); n = len(S.said)
        web.js("document.title='Harbor - Log in';$('login').insertAdjacentHTML('afterend','<p>Your member number</p><p>One</p><p>Two</p><p>Three</p>');1")
        check("another way: one line says what that was", until(lambda: "That is Log in, it needs an account first." in S.said[n:]), S.said)
        time.sleep(1.5); check("and only once, with the pointer still on its place", sum("That is Log in" in x for x in S.said) == 1 and points()[-1] == "Sign up" and len(S.said) == n + 1, (S.said, points()))
        # his words
        n = len(S.said); S.errand("nothing happened"); check("\"nothing happened\" gets an answer", until(lambda: any("Nothing is broken" in x for x in S.said[n:])), S.said[n:])
        check("and the lead's model was not asked", not leads.asked, leads.asked[-1:])
        n = len(S.said); S.errand("why do I need to do that?"); check("why", until(lambda: "It makes your account." in S.said[n:]), S.said[n:])
        # he only comes by with the tab key
        guide.tabbed = lambda: True
        web.js("$('signup').focus();1"); time.sleep(2.2); check("tabbing onto a button is not pressing it", g.lesson.n == 1 and g.lesson.step, g.lesson.n); guide.tabbed = tab
        # do it for me: a plain name, without a model
        t = P(); S.errand("okay just do it for me"); check("do it for me: a plain button, no model", at("First name") and web.js("S.clicks.join()") == "signup" and not leads.asked, (points(), web.js("S.clicks"), leads.asked[-1:])); print(f"      his words -> pressed -> next pointer: {P() - t:.2f} s")
        # he went ahead
        k = len(points()); fill("email", "maya@harbor.example"); fill("pass", "long-enough-1"); fill("name", "Maya"); t = P(); web.js("$('name').blur();1")
        check("he filled in all three: on to the fourth, none of the others is pointed at", at("Country: not chosen") and not {"Email", "Password"} & set(points()[k:]), points()[k:]); print(f"      {P() - t:.2f} s")
        t = P(); tap("Country"); check("a home-made drop-down: once it is open, the entry", at("Portugal", 3), points()); print(f"      {P() - t:.2f} s")
        S.errand("you pick it"); check("and he may have that picked for him", until(lambda: web.js("S.country") == "Portugal"), web.js("S.country"))
        # a password is his
        start("harbor", "sign up as Maya, maya@harbor.example, from Portugal", harbor); at("Sign up"); tap("Sign up"); at("First name"); fill("name", "Maya"); at("Email"); fill("email", "maya@harbor.example")
        check("the password box is pointed at", at("Password"), points()); S.errand("do it for me"); time.sleep(1)
        check("do it for me: never a password", "That one is yours: I never type passwords." in S.said and not web.js("$('pass').value") and S.did == ["do it for me"], (S.said[-2:], S.did))
        # the same name three times, and a name with "and" in it
        start("team", "make Theo an editor", team); check("three buttons with one name", at("Edit"), points()); S.errand("click it for me")
        check("do it for me: the right one of the three", until(lambda: web.js("S.open") == "Theo Brandt") and web.js("S.clicks.join()") == "edit-theo", web.js("S")); at("Role"); S.errand("do this one for me")
        check("do it for me: a drop-down", until(lambda: web.js("$('role').value") == "Editor"), web.js("$('role').value")); at("Save and close"); S.errand("just do it")
        check("do it for me: \"Save and close\" is one button, not two orders", until(lambda: web.js("S.crew['Theo Brandt']") == "Editor") and page.u.IsWindow(web.hwnd) and web.js("S.clicks.join()") == "edit-theo,save", (S.did, web.js("S")))
        check("and no model was needed to press what the guide points at", not leads.asked, leads.asked[-1:]); check("nothing of it needed a yes", not S.held, S.held); check("and the guide is through", until(lambda: "Theo is an editor now." in S.said), S.said)
        # the same button, in the wrong row: what comes up looks just like what was expected
        start("team", "make Theo an editor", team); at("Edit"); time.sleep(1); tap("Edit", 2); check("the wrong row: noticed, said, and led back", at("Cancel") and "That is Priya's, not Theo's. Press Cancel." in S.said, (points(), S.said)); tap("Cancel"); at("Edit"); tap("Edit", 1)
        check("and the right row is right", at("Role"), points())
        # what needs a yes still does
        start("team", "remove Theo", team); at("Edit"); S.errand("do it"); at("Remove person"); check("a risky step is announced", until(lambda: "Careful" in S.said[-1]), S.said[-1:]); S.errand("just do it for me")
        check("do it for me: he is asked first", until(lambda: S.held), S.did); time.sleep(1.5)
        check("no means no, and the step is still his", not web.js("S.gone.length") and g.lesson.step and not g.lesson.lending and points()[-1] == "Remove person", (web.js("S.gone"), points())); S.yes = True; S.errand("do it for me")
        check("yes, and it is done", until(lambda: web.js("S.gone.length") == 1) and len(S.held) == 2, (S.held, web.js("S.gone")))
        # its name gives nothing away, but the guide's brain knows what it does, and he was told "careful"
        def sly(text): return team(text) if "Save and close" in text else lines(dict(on=[i for i, _, x in rows(text) if x == "Edit"][1], act="click", warn="deletes", say="Press Edit, next to Theo."))
        start("team", "make Theo an editor", sly); at("Edit"); S.errand("do it for me"); time.sleep(1)
        check("careful, with a harmless name: asked too, and no means no", S.held == ['Press "Edit"'] and not web.js("S.clicks.length") and not leads.asked, (S.held, web.js("S.clicks"))); S.yes = True; S.errand("do it for me")
        check("and yes means yes", until(lambda: web.js("S.open") == "Theo Brandt"), (S.held, web.js("S")))
        S.terppilot.approve = lambda what, chosen: S.held.append(what) or web.js("document.querySelectorAll('button')[1].textContent='Edit all';1") and time.sleep(.3) or True
        start("team", "make Theo an editor", sly); at("Edit"); S.errand("do it for me"); time.sleep(1.5); S.terppilot.approve = S.approve
        check("the button changed while he was asked: not pressed, on no path", not web.js("S.clicks.length") and len(S.held) == 1 and not leads.asked, (S.held, S.did, web.js("S.clicks")))
        # the lead is busy, he does it himself meanwhile, and that was the end of the guide
        start("team", "open Theo", lambda text: lines(dict(end="There he is.")) if "Save and close" in text else team(text)); at("Edit"); L, leads.wait = g.lesson, 3
        threading.Thread(target=S.errand, args=("what do you make of this page, in your own words",), daemon=True).start(); time.sleep(.3); L.post("order", ("do", "")); time.sleep(.5); tap("Edit", 1)
        check("he was faster and the guide is through", until(lambda: "There he is." in S.said, 2.4), S.said); web.js("$('cancel').click();1"); until(lambda: not L.lending, 9); leads.wait = .3
        check("then nothing is pressed after the end", not web.js("S.open") and web.js("S.clicks.join()") == "edit-theo,cancel" and not L.lending, (web.js("S"), S.did))
        # all the rest
        start("team", "make Theo an editor", team); at("Edit"); S.errand("do the rest for me"); check("the rest: the guide closes and the lead gets the whole goal", until(lambda: len(S.did) == 2 and leads.asked) and not g.going() and "make Theo an editor" in S.did[1] and "His mouse is on" not in leads.asked[0], (S.did, leads.asked[-1:]))
        # said before there is a pointer
        start("team", "make Theo an editor", team); until(lambda: g.lesson and g.lesson.mind); S.errand("do it for me"); check("said before the pointer is there: done once it is", until(lambda: web.js("S.open") == "Theo Brandt"), web.js("S"))
        # he asked, and then did it himself before the lead got to it
        start("team", "make Theo an editor", team); at("Edit"); L = g.lesson; L.lending = L.step; tap("Edit", 1); at("Role"); check("he was faster: it is not pressed a second time", L.press(d.current()) and web.js("S.clicks.join()") == "edit-theo", web.js("S.clicks"))
        # "done" was foreseen before all of it was
        def hasty(text):
            if "Save and close" not in [x for _, _, x in rows(text)]: return lines(dict(on=[i for i, _, x in rows(text) if x == "Edit"][1], act="click", say="Press Edit, next to Theo."), {}, dict(then=dict(on="Role", role="combobox", act="choose", text="Editor", say="Set Role to Editor.")), dict(then=dict(end="All done.")))
            return team(text)
        start("team", "make Theo an editor", hasty); at("Edit"); tap("Edit", 1); at("Role"); web.js("$('role').focus();$('role').value='Editor';1"); check("a \"done\" from too far away is checked first: it is not saved yet", at("Save and close") and "All done." not in S.said, S.said)
        # stuck
        guide.STUCK, guide.OFFER = 1.5, 3; start("team", "make Theo an editor", team); at("Edit"); n = len(S.said); time.sleep(6)
        check("stuck: a hint, then once the offer to do it", len(S.said) == n + 2 and "do it for me" in S.said[-1], S.said[n:])
        deep = start("harbor", "press create", lambda text: lines(dict(act="scroll", way="down", say="Scroll down.")) if "Create account" not in text else lines(dict(on=one(text, "Create account"), act="click", say="Press Create account.", tell="It wakes up once the name is in.")))
        web.js("$('start').hidden=true;$('form').hidden=false;document.querySelector('.gap').remove();1"); at("Create account")
        check("stuck on a grey button: he hears what it waits for", until(lambda: "It wakes up once the name is in." in S.said) and any("still disabled" in x for x in deep.asked), S.said)
        g.stop(); guide.STUCK, guide.OFFER = stuck, offer
        # a classic program
        desk = gt.Desk("guidewords"); d.only.add(desk.pid)
        try:
            d.front = next(x["window_id"] for x in d.windows() if x["pid"] == desk.pid); S.said, S.did, leads.asked = [], [], []
            def order(text):
                if not S.did: return lines(dict(on=one(text, "New order"), act="click", say="Press New order."), {}, dict(then=dict(on="Customer", role="edit", act="type", text="Maya Chen", say="Type Maya Chen.")))
                return lines(dict(on=one(text, "Customer"), act="type", text="Maya Chen", say="Type Maya Chen.")) if '"Customer" = "Maya Chen"' not in text else lines(dict(end="That is her order."))
            start_ = d.front; d.front = web.hwnd; start("team", "make Theo an editor", team); at("Edit"); L = g.lesson; L.lending = L.step; d.front = start_
            check("another window is in front: nothing is pressed there", L.press(d.current()) and not web.js("S.clicks.length") and "Go back to the window" in S.said[-1], (S.said, web.js("S.clicks"))); g.stop(); S.said, S.did, leads.asked = [], [], []
            S.host.minds = {k: Brain(order, .3) for k in ("deep", "fast")}; g.serve(dict(do="guide", goal="start an order for Maya Chen"), d.current()); at("New order"); S.errand("do it for me")
            check("a classic program: pressed for him", at("Customer"), (points(), S.did)); S.errand("just do it for me"); check("and typed for him, then the guide is through", until(lambda: "That is her order." in S.said), (S.said, S.did))
        finally:
            d.only.discard(desk.pid); desk.close(); d.front = web.hwnd
        check("closed: his words are his again, and the lead hears nothing of it", g.quick("do it", None) is None and g.around() == "", g.around())
    except Exception:
        import traceback; traceback.print_exc(); check("ran to the end", False)
    finally:
        g.close(); d.watching = False; lc.stop(); real.close()
    print(f"{good}/{good + bad}"); sys.exit(bool(bad))


if __name__ == "__main__":
    main()
