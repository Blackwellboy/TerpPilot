"""Controls of a page that move, that a site draws anew, and boxes that write a thing their own way: the real hands on stand-ins for what Windows tells. No window, no model.

    python lab/grip_test.py
"""
import os, sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import page, knobs, pilot
bad = []


def check(name, ok, more=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {more!r}"[:500]), flush=True); ok or bad.append(name)


def said(do):
    """What it raised, or nothing."""
    try: do(); return ""
    except (pilot.Stop, ValueError) as e: return str(e)


class Any:
    """Names of interfaces, which mean nothing here."""
    def __getattr__(self, name): return name


page.U = Any(); knobs.uia = lambda: (page.client(), page.U)
page.gecko.ours = lambda _: False
row = lambda i, role, label, value="", **more: dict(dict(id=i, role=role, label=label, value=value, hint="", plain=False, enabled=True, selected=None, is_password=False, focused=False, web=True, at=(0, 0, 200, 20)), **more)


def bare(**more):
    P = page.Page.__new__(page.Page); P.at, P.body, P.options, P.rows, P.did, P.stir = dict(window_id=5, pid=os.getpid()), [], {}, {}, [], lambda: None
    P.__dict__.update(more); return P


def gliding():
    """scroll-behavior: smooth, as half of all sites have it: what is brought into view is on its way for half a second."""
    class Button:
        begun, top, end, takes, step = None, 1400, 300, .5, 0
        CurrentIsOffscreen = property(lambda s: s.begun is None)
        def GetCurrentPattern(s, n): return Fake(QueryInterface=lambda _: s)
        def ScrollIntoView(s): s.begun = s.begun or time.perf_counter()
        @property
        def CurrentBoundingRectangle(s):
            gone = 0 if s.begun is None else min(1, (time.perf_counter() - s.begun) / s.takes) if s.takes else 1
            y = round(s.top + gone * (s.end - s.top)); return Fake(left=100, top=y, right=200, bottom=y + 20)
    doc = Fake(CurrentBoundingRectangle=Fake(left=0, top=0, right=1000, bottom=800), GetCurrentPattern=lambda _: Fake(QueryInterface=lambda _: Fake(ScrollIntoView=lambda: None)))
    b = Button(); at = bare(doc=doc).point(row(1, "Button", "Next", el=b)); check("a button that glides into view is pressed where it comes to rest", at == (150, 310), at)
    b = Button(); b.takes = 0; t = time.perf_counter(); at = bare(doc=doc).point(row(1, "Button", "Next", el=b)); check("  one that is there at once is not waited for any longer than before", at == (150, 310) and time.perf_counter() - t < .3, (at, time.perf_counter() - t))
    b = Button(); b.takes = 60; t = time.perf_counter(); told = said(lambda: bare(doc=doc).point(row(1, "Button", "Next", el=b))); check("  and one that never rests holds nobody up, and is not pressed where it cannot be seen", "outside the part of the page" in told); check("  and that is soon known", time.perf_counter() - t < 4, time.perf_counter() - t)


def masks():
    """Boxes for phone numbers, sums and post codes write what is typed in their own way."""
    for want, now in (("5551234567", "(555) 123-4567"), ("555-123-4567", "(555) 123-4567"), ("555 123 4567", "5551234567"), ("1250", "1,250"), ("1250", "1.250"), ("1250", "$1,250.00"), ("50", "50.00"), ("50", "50%"), ("12.50", "$12.50"), ("4111111111111111", "4111 1111 1111 1111"),
                      ("1228", "12 / 28"), ("sw1a1aa", "SW1A 1AA"), ("1234567", "1,234,567"), ("12,5", "12.5"), ("+491701234567", "+49 170 1234567"), ("1.500", "1.500,00 \u20ac"), ("1,500", "$1,500.00")):
        check(f"{want} is still that as {now}", pilot.reshaped(want, now))
    for want, now in (("1250", "12.50"), ("12.50", "1250"), ("12.50", "1,250"), ("-5", "5"), ("5", "-5"), ("5", "(5)"), ("5", "$-5"), ("5", "$(5)"), ("5-10", "510"), ("5 10", "510"), ("60", "70"), ("5551234567", "(555) 123-456"), ("5551234567", "5551234567 5551234567"), ("2020-2025", "20202025"), ("+491701234567", "491701234567"),
                      ("", "5"), ("5", ""), ("50", "500"), ("5", "5.5"), ("1.5", "15"), ("1500", "15.00"), ("Ada", "A-da"), ("ada1@x.com", "ada1@xcom"), ("Room 12", "Room12"), ("50", "50 kg"), ("100000", "1000.00"), ("123456", "1234.56"), ("1250", "1,25,0"), ("5", ".5"), ("50", "$.50"), ("1.500", "15.00")):
        check(f"{want!r} is not {now!r}", not pilot.reshaped(want, now))
    import proof
    for want, now, same in (("1.500", "1.5", False), ("5.000", "5", False), ("5.000", "5.00", False), ("0.500", "0.5", True), ("1.50", "1.5", True), ("1,5", "1.50", True), ("12,50", "12.5", True), ("1,5", "15", False), ("1,500", "1.5", False)):
        check(f"{want} {'is still that' if same else 'can have been thousands, so it is not proved by a box'} that says {now}", proof.same_value(want, now) == same)

    def box(shape, first=""):
        at, typed = [first], []
        el = Fake(CurrentHasKeyboardFocus=True, CurrentAriaProperties="", GetCurrentPattern=lambda _: Fake(QueryInterface=lambda _: Fake(DocumentRange=Fake(Select=lambda: at.__setitem__(0, "")))))
        P = bare(value_of=lambda r: at[0], pictures=lambda r: 0, reach=lambda r: (1, 1), point=lambda r: (1, 1), aim=lambda r, spot=None: el, elsewhere=lambda r: False, got_it=lambda r: False, tap=lambda *_: None, chord=lambda keys: at.__setitem__(0, ""), chars=lambda x, sure=False, stay=None: (typed.append(x), at.__setitem__(0, shape(x))))
        return P, row(1, "Edit", "Phone", first, el=el), typed
    page.knobs.page_put, was = lambda *_: False, page.knobs.page_put
    try:
        P, r, typed = box(lambda x: f"({x[:3]}) {x[3:6]}-{x[6:]}"); got = said(lambda: P.set(r, "5551234567")); check("a phone number that the box puts in brackets is set, and typed once", not got and typed == ["5551234567"], (got, typed))
        P, r, typed = box(lambda x: f"{x[:-2]}.{x[-2:]}"); got = said(lambda: P.set(r, "1250")); check("a box that makes 12.50 of 1250 is not called right", "12.50" in got, got)

        for when in ("press", "first letter"):          # Wikipedia puts another box in the place of the one that was pressed
            on, one = [when != "press"], lambda: Fake(CurrentControlType=50004, CurrentHasKeyboardFocus=True, CurrentAriaProperties="", GetCurrentPattern=lambda _: Fake(QueryInterface=lambda _: Fake(DocumentRange=Fake(Select=lambda: None)))); held = {1: "", 2: ""}
            class Old:
                CurrentHasKeyboardFocus, CurrentAriaProperties = True, ""
                @property
                def CurrentControlType(s):
                    if P.now == 1: return 50004
                    raise page.comtypes.COMError(-2147220991, "gone", ())
            def tap(*_): P.now = 2 if when == "press" else 1
            def chars(x, sure=False, stay=None): P.now = 2; held[2] += x
            P = bare(now=1, pictures=lambda r: 0, reach=lambda r: (1, 1), point=lambda r: (1, 1), tap=tap, aim=lambda r, spot=None: (tap(), r["el"])[1], elsewhere=lambda r: False, got_it=lambda r: False, chord=lambda keys: held.update({P.now: ""}), chars=chars, value_of=lambda r: held[r["id"]] if r["id"] == P.now else "")
            boxes = {1: row(1, "Edit", "Search", el=Old()), 2: row(2, "Edit", "Search", el=one())}; P.steady = lambda: P.__dict__.update(body=[boxes[P.now]]) or P
            got = said(lambda: P.set(boxes[1], "tides")); check(f"a box that is replaced with the {when} is filled all the same", not got and held[2] == "tides" and P.swapped == {1: 2}, (got, held))
            P.now, P.swapped = 1, {}; held.update({1: "", 2: ""}); [b.update(role="ComboBox") for b in boxes.values()]
            got = said(lambda: P.set(dict(boxes[1], role="Edit"), "tides")); check("  also one that offers a list, which is typed into like any other", not got and held[2] == "tides" and P.swapped == {1: 2}, (got, held))
    finally: page.knobs.page_put = was
    P = bare(text=""); P.rows = {1: row(1, "Edit", "Phone", "(555) 123-4567"), 2: row(2, "Slider", "Line", "555-1234")}
    check("and the check afterwards knows it as well", pilot.Window.holds(P, dict(id=1, value="5551234567")) and not pilot.Window.holds(P, dict(id=1, value="5551234568")) and not pilot.Window.holds(P, dict(id=2, value="5551234")))


def listed():
    """The choices of a drop-down that are there already."""
    page.client = lambda: Fake(option=1, wanted=2); took = []
    def option(name, on=True): return Fake(CachedName=name, CachedIsEnabled=on, GetCurrentPattern=lambda _: Fake(QueryInterface=lambda _: Fake(Select=lambda: took.append(name))))
    kids = [option("All"), option("\u00a0\u00a0Shoes"), option("Hats", False), option("A  B"), option("A B ")]
    r = row(1, "ComboBox", "Category", el=Fake(FindAllBuildCache=lambda *_: Fake(Length=len(kids), GetElement=kids.__getitem__)))
    choose = lambda v: (took.clear(), said(lambda: bare().choose(r, v)))[1]
    check("an option that the page moved in with blanks is found by its words", not choose("shoes") and took == ["\u00a0\u00a0Shoes"], took)
    got = choose("Hats"); check("one that is greyed out is not said to be chosen", "greyed out" in got and not took, (got, took))
    got = choose("A  B"); check("the exact name goes first", not got and took == ["A  B"], (got, took))
    got = choose("A B"); check("and two that read the same are not guessed at", "not one of" in got and not took, (got, took))


def picked():
    """Drop-downs that a page has made: the entry counts, not the letters in the box."""
    clock = lambda: time.perf_counter()
    def shop(entries, after=lambda P, name: None, late=0, first=(), closed=None):
        """A box that offers entries once something was typed, those from its server a moment later. closed: one that takes no letters says this, and opens with a press."""
        P = bare(fox=False, seen=None, at_=clock()); state = dict(value="", typed=None, chosen=[])
        el = Fake(CurrentName="Tags", CurrentExpandCollapseState=0, GetCurrentPattern=lambda n: Fake(QueryInterface=lambda _: None) if n == 10014 and closed is None else None)
        if closed is not None: state.update(value=closed); P.keys = []; P.key = P.keys.append
        P.box = row(1, "ComboBox", "Tags", el=el); P.state = state; P.after = []
        entry = lambda n, name: row(100 + n, "ListItem", name, selected=closed is not None and name in closed.split(", "), at=(0, 30 + 20 * n, 200, 50 + 20 * n), el=None, name=name)
        def steady():
            shown = [] if state["typed"] is None or state["chosen"] else entries if clock() - state["typed"] >= late else first
            P.body = [P.box] + [entry(n + (0 if shown is entries else 50), x) for n, x in enumerate(shown)] + P.after; P.rows = {r["id"]: r for r in P.body}; return P
        def tap(name):
            if name is None: state["typed"] = clock(); return
            state["chosen"].append(name); state["value"] = ""; after(P, name)
        P.steady, P.value_of, P.point, P.tap, P.set = steady, lambda r: state["value"], lambda r: (r.get("name"),), tap, lambda r, v: state.update(value=v, typed=clock())
        return P
    was, knobs.inside, knobs.elements = (knobs.inside, knobs.elements), lambda *_: False, lambda *_: []
    try:
        whole = lambda P, name: P.state.update(value=name)
        P = shop(["Paris"], whole, .3, ("Rome", "Oslo")); got = said(lambda: knobs.choose(P, P.box, "Paris")); check("a list that still shows what it had before is waited for", not got and P.state["chosen"] == ["Paris"], (got, P.state))
        P = shop(["Rome", "Oslo"], whole); t = clock(); got = said(lambda: knobs.choose(P, P.box, "Lima")); check("  a name that is not in it stays as it was typed", not got and not P.state["chosen"] and P.state["value"] == "Lima" and clock() - t < 1.2, (got, P.state))
        P = shop(["Lima, Peru", "Lima, Ohio"], whole, .1, ("Rome", "Oslo")); t = clock(); got = said(lambda: knobs.choose(P, P.box, "Lima")); check("  and at once when every entry is about it already, only with more words", not got and not P.state["chosen"] and P.state["value"] == "Lima" and .1 < clock() - t < .5, (got, clock() - t))
        P = shop(["Red", "Redwood"], lambda P, name: P.after.append(row(9, "Button", name, at=(300, 0, 340, 20)))); got = said(lambda: knobs.choose(P, P.box, "Red")); check("a box for several things that puts what was chosen beside itself has taken it", not got and P.state["chosen"] == ["Red"], got)
        P = shop(["Red"], lambda P, name: P.state.update(value="Blue, Red")); P.state["value"] = "Blue"; got = said(lambda: knobs.choose(P, P.box, "Red")); check("  and so has one that lists them", not got, got)
        P = shop(["Red"]); got = said(lambda: knobs.choose(P, P.box, "Red")); check("  one that shows it nowhere has not", "not 'Red'" in got, got)
        P = shop(["Red"], lambda P, name: P.after.extend([row(8, "ListItem", "Red", selected=False, at=(0, 90, 200, 110)), row(9, "Text", "Red", at=(5, 92, 60, 108))])); got = said(lambda: knobs.choose(P, P.box, "Red")); check("  nor one whose list only came up again", "not 'Red'" in got, got)
        P = shop(["Paris"], lambda P, name: P.state.update(value="Paris, Texas")); got = said(lambda: knobs.choose(P, P.box, "Paris")); check("  a place with a comma in its name is one thing and not two", "not 'Paris'" in got, got)
        P = shop(["Paris", "Paris, Texas"], lambda P, name: P.state.update(value="Paris, Texas"), closed="Paris, Texas"); got = said(lambda: knobs.choose(P, P.box, "Paris")); check("  also where the press was missed and it still says that", "not 'Paris'" in got and P.state["chosen"] == ["Paris"], (got, P.state))
        P = shop(["Red", "Green", "Blue"], lambda P, name: P.state.update(value="Blue, Red, Green"), closed="Blue, Red"); got = said(lambda: knobs.choose(P, P.box, "Green")); check("  a closed one that takes several things gets one more", not got and P.state["chosen"] == ["Green"], (got, P.state))
        P = shop(["Red", "Green", "Blue"], lambda P, name: P.state.update(value="Blue"), closed="Blue, Red"); got = said(lambda: knobs.choose(P, P.box, "Red")); check("  what is in it already is not pressed: that would take it out", not got and not P.state["chosen"] and P.keys == ["escape"], (got, P.state))
        P = shop(["Red"], lambda P, name: P.state.update(value="Dark red")); got = said(lambda: knobs.choose(P, P.box, "Red")); check("  and another choice is another one", "not 'Red'" in got, got)
    finally: knobs.inside, knobs.elements = was


def anew():
    """Sites that draw their controls again and again: a number from a moment ago, for the same button."""
    dead = lambda: type("Dead", (), {k: property(lambda s: (_ for _ in ()).throw(page.comtypes.COMError(-2147220991, "gone", ()))) for k in ("CurrentControlType", "CurrentName", "CurrentIsOffscreen", "CurrentIsEnabled")})()
    live = lambda name: Fake(CurrentControlType=50000, CurrentName=name, CurrentIsEnabled=True)
    here = [row(1, "Button", "Next", el=dead(), at=(10, 10, 60, 30)), row(2, "Edit", "City", el=dead(), at=(10, 50, 200, 70)), row(3, "Text", "Step 1", el=dead())]
    still = [dict(r, el=live(r["label"])) for r in here]
    def fresh(**change):
        """The same page drawn anew. change: what is different about it."""
        out = [dict(r, id=r["id"] + 10, el=live(r["label"])) for r in here]
        for r in out: r.update(change.get(r["label"].split()[0], {}))
        return out + change.get("more", [])
    def act(step, later, url="https://a.example/", old=here):
        did, P = [], page.Page.__new__(page.Page); P.at = dict(window_id=5, pid=os.getpid()); show = lambda body, url: P.__dict__.update(body=body, rows={r["id"]: r for r in body if r["role"] != "Text"}, options={}, labels=[], text="", title="", url=url, tabs=[], doc=None, snapshot=True, blind=False, painted={}, canvas=None, asks="", app="chrome.exe")
        show(old, "https://a.example/"); read = lambda *_: (show(later, url), P)[1]
        P.read = P.recent = P.steady = read; P.feel = lambda r: None; P.click = lambda r: did.append(("click", r["id"])); P.set = lambda r, v: did.append(("set", r["id"], v)); P.reach = lambda r: (1, 1); P.value_of = lambda r: r["value"]; P.typing = lambda: True; P.lines = lambda r: False
        L = pilot.TerpPilot(None, type("Brain", (), dict(short=True))(), lambda *_: False); L.steps, L.waited, L.first, L.focus_ms, L.began = [], 0.0, None, 0.0, time.perf_counter()
        why = said(lambda: L.act(step, P)); return did, why, L, P
    click, fill = dict(do="click", id=1), dict(do="set", id=2, value="Oslo")
    did, why, L, P = act(click, still, old=still); check("a button that is still there is pressed", did == [("click", 1)], (did, why))
    did, why, L, P = act(click, fresh()); check("one that the page drew anew is pressed all the same", did == [("click", 11)], (did, why))
    did, why, L, P = act(fill, fresh()); check("and a box that it drew anew is filled", did == [("set", 12, "Oslo")], (did, why))
    P.rows[12]["value"] = "Oslo"; got = L.shows(P, [dict(id=2, value="Oslo")]) if did else None; check("  and the check by its old number holds", got == [], got)
    for what, step, later, url in (("the page went on to the next step", click, fresh(Step=dict(label="Step 2")), None), ("it stands somewhere else", click, fresh(Next=dict(at=(10, 300, 60, 320))), None), ("there are two of them now", click, fresh(more=[row(30, "Button", "Next", el=live("Next"))]), None),
                                   ("it is grey now", click, fresh(Next=dict(enabled=False)), None), ("another address", click, fresh(), "https://a.example/2"), ("it is called something else", click, fresh(Next=dict(label="Buy")), None), ("a box on a page that went on", fill, fresh(Step=dict(label="Step 2")), None)):
        did, why, *_ = act(step, later, url or "https://a.example/"); check("not taken for the same one: " + what, not did and "gone" in why, (did, why))
    send = [dict(r, label="Send") if r["id"] == 1 else r for r in here]; did, why, *_ = act(click, [dict(r, id=r["id"] + 10, el=live(r["label"])) for r in send], old=send); check("what needs care is looked at again first", not did and "gone" in why, (did, why))

    # one answer that fills in a whole form, on a site that draws the form anew after each box
    form = lambda n, said="", **more: [row(n + i, role, label, el=live(label), at=(10, 10 + 40 * i, 200, 30 + 40 * i), **more) for i, (role, label) in enumerate((("Edit", "Name"), ("Edit", "City"), ("Button", "Next"), *([("Text", said)] if said else ())))]
    def fill_in(after, answer='set 1 "Ada"\nset 2 "Oslo"\nclick 3\nlook'):
        did, turn, kept, P = [], [0], {}, page.Page.__new__(page.Page); P.at = dict(window_id=5, pid=os.getpid())
        def show(): body = [dict(r, value=kept.get(r["label"], "")) for r in after(turn[0])]; P.__dict__.update(body=body, rows={r["id"]: r for r in body if r["role"] != "Text"}, options={}, labels=[], text="", title="", url="https://a.example/", tabs=[], doc=None, snapshot=True, blind=False, painted={}, canvas=None, asks="", app="chrome.exe", eyes=None); return P
        def step(*what): did.append(what); turn[0] += 1; kept.update({what[1]: what[2]} if what[2:] else {}); show()
        show(); P.read = P.recent = P.steady = lambda *_: show(); P.feel = P.loading = P.settle = lambda *_: None; P.describe = lambda: "A form"; P.gist = lambda: ""; P.outdated = lambda *_: False; P.coming = P.bare = lambda *_: False; P.typing = lambda: True; P.lines = lambda r: False; P.reach = lambda r: (1, 1); P.value_of = lambda r: r["value"]
        P.click = lambda r: step("click", r["label"]); P.set = lambda r, v: step("set", r["label"], v)
        brain = Fake(long=10 ** 9, name="script", short=True, slow=False, sees=False, ask=lambda text, on_text=None, picture=None, n=[0]: (n.append(0), on_text(answer + "\n" if len(n) == 2 else 'fail "stop"\n'), dict(text="", final=""))[2], drop=lambda: True, gone=lambda: False); why = []
        L = pilot.TerpPilot(Fake(), brain, lambda *_: False, lambda kind, **f: kind == "repair" and why.append(f["why"])); r = L.run("fill in the form", P, 3); return did, why or r["status"]
    whole = [("set", "Name", "Ada"), ("set", "City", "Oslo"), ("click", "Next")]
    did, why = fill_in(lambda n: form(1)); check("a form is filled in with one answer", did == whole, (did, why))
    did, why = fill_in(lambda n: form(1 + 10 * n)); check("  also where the site draws it anew after each box", did == whole, (did, why))
    did, why = fill_in(lambda n: form(1 + 10 * n, "Please check the name" * (n > 0))); check("  but not when something else came up with that", did == whole[:1] and "no control" in why[0], (did, why))

    boxes = 'set 1 "Ada"\nset 2 "Oslo"\ndone '
    did, why = fill_in(lambda n: form(1 + 10 * n), boxes + '1 = "Ada", 2 = "Oslo"'); check("  and what stands in the boxes is found by the numbers from before", did == whole[:2] and why == "done", (did, why))
    did, why = fill_in(lambda n: form(1 + 10 * n), boxes + '1 = "Ida", 2 = "Oslo"'); check("  and another value is seen as well", "Ida" in why[0] and "Oslo" not in why[0], (did, why))


gliding(); masks(); listed(); picked(); anew()
print(f"{len(bad)} wrong: {bad}" if bad else "grip: all good"); sys.stdout.flush(); os._exit(bool(bad))
