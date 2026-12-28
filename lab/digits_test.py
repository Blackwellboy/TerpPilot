"""Numbers on everything that can be pressed, and the grid for windows that paint themselves.

    python lab/digits_test.py                                    the words, and where the numbers are put
    python lab/aside.py lab/digits_test.py window [names]        on real practice windows and pages: what was pressed is told by the window itself, never by the add-on
"""
from here import LAB, ROOT, SCRATCH
import base64, json, os, random, statistics, sys, time, types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import digits, host as hosting, pilot, tongue, words
from pc import Trouble
bad, clock, SHOTS = [], time.perf_counter, Path(SCRATCH)


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, more, flush=True)
    bad.append(what) if not ok else None


def mandarin_numbers():
    from unittest.mock import patch
    d, pressed = digits.Digits(types.SimpleNamespace(said="")), []
    window = types.SimpleNamespace(at={"window_id": 7})
    root = types.SimpleNamespace(parent=None)
    outer = types.SimpleNamespace(parent=root)
    inner = types.SimpleNamespace(parent=types.SimpleNamespace(parent=outer))
    client = types.SimpleNamespace(CompareElements=lambda a, b: a is b,
                                   RawViewWalker=types.SimpleNamespace(GetParentElement=lambda el: el.parent))
    marks = {i: dict(id=i + 100, role="Button", label="", changed=0) for i in (4, 14, 21)}
    marks[14].update(label="十四号", web=True, at=(20, 20, 80, 50), el=inner)
    sight = types.SimpleNamespace(at_=1, recent=lambda: sight, rows={r["id"]: dict(r) for r in marks.values()})
    s = types.SimpleNamespace(grid=None, marks=marks, born=1, hwnd=7, frame=(), auto=False, sight=sight,
                              numbers={r["id"]: i for i, r in marks.items()}, at=[], spots=lambda: [], read=1)
    d.do = lambda shown, row, *args: pressed.append(row["id"])

    def quick(text, index=0):
        d.host.said = "上个问题？ " + text
        return d.quick(digits.reflex.smooth(tongue.parts(text)[index]), None) or {}

    def refused(step):
        if step.get("do") != "numbers":
            return False                       # leaving it to the name matcher could press another button
        try:
            d.serve(step, window)
        except Trouble:
            return True
        return False

    before = tongue.pick
    try:
        tongue.use("zh")
        check("an ordinary name without the numbers", not quick("点击十四号") and not quick("十四"))
        d.shown = s
        s.grid = [()]
        check("a grid is not a numbered list", not quick("点击十四号"))
        s.grid = None
        for text, n in (("点击十四号", 14), ("點擊十四號", 14), ("点一下十四", 14), ("点击 14 号", 14),
                        ("点击编号十四", 14), ("十四", 14), ("点击二十一号", 21), ("点击 十 四 号", 14),
                        ("请，点击十四号", 14), ("請，點擊十四號，謝謝。", 14), ("麻烦你，点击十四号，谢谢你。", 14)):
            step = quick(text)
            check(text, step.get("n") == n and step.get("more"), step)
        check("right click stays right click", quick("右键点击十四号").get("how") == "right")
        check("only the next name is in quotes", quick("点击十四号，然后点击“保存”").get("n") == 14)
        for text in ("点击十四号线", "点击14号线", "点击订单十四号", "不要点击十四号", "输入十四号", "点击14.5号", "点击14/5号", "请，点击十，四号"):
            check(text, not quick(text))
        d.host.terppilot = types.SimpleNamespace(open=True)
        check("an answer, unless he says click", not quick("十四") and quick("点击十四号").get("n") == 14)
        with patch.object(digits, "frame", return_value=()), patch.object(digits.page, "client", return_value=client):
            link = dict(id=14, role="Hyperlink", label="十四号", web=True, at=(10, 10, 90, 60), el=outer)
            sight.rows[14] = link                 # a link around the button, as on a web page
            sight.body = [link, sight.rows[114]]
            step = quick("请，点击十四号")
            d.serve(step, window)
            check("the overlay presses the inner button once, not its same-name wrapper", pressed == [114])
            s.read = 1
            with patch.object(inner, "parent", root):
                sibling = quick("点击十四号")
                with patch.object(sight, "recent", return_value=None), patch.object(d, "look", return_value=sight):
                    check("the button is no longer under the link on redraw", refused(step))
            check("a card-sized sibling is not a wrapper even if the button moves back", refused(sibling))
            with patch.dict(link, el=None):
                check("unknown parent identity", refused(quick("点击十四号")))
            with patch.dict(link, el=inner):
                check("the button cannot be its own parent", refused(quick("点击十四号")))
            with patch.object(client.RawViewWalker, "GetParentElement", side_effect=OSError):
                check("an inaccessible parent is no proof", refused(quick("点击十四号")))
            rebuilt = types.SimpleNamespace(parent=root)
            with patch.dict(link, el=rebuilt), patch.object(inner, "parent", rebuilt):
                check("the same identifiers with a rebuilt wrapper do not inherit the press", refused(step))
            with patch.dict(sight.rows[114], el=types.SimpleNamespace(parent=outer)):
                check("a stale button behind the same number is not the marked element", refused(quick("点击十四号")))
            sight.body.reverse()
            check("containment alone does not establish a wrapper", refused(quick("点击十四号")))
            sight.body.reverse()
            link["at"] = (100, 10, 180, 60)       # same name and order, but now a separate, unnumbered link
            filtered = quick("点击十四号")
            del sight.rows[14]
            sight.body = [sight.rows[114]]
            check("an unnumbered link when he spoke", refused(filtered))
            step = quick("点击十四号")
            fresh = types.SimpleNamespace(rows={**sight.rows, 14: link}, body=[link, sight.rows[114]])
            with patch.object(sight, "recent", return_value=None), patch.object(d, "look", return_value=fresh):
                check("an unnumbered link on the fresh reading", refused(step))
            marks[4]["label"] = "十四号"
            conflict = quick("点击十四号")
            check("another button has acquired that name", refused(step))
            marks[4]["label"] = ""
            check("ambiguous at the time he spoke", refused(conflict))
            twice = "点击十四号，然后点击“十四号”"
            check("identical translations keep separate punctuation", quick(twice).get("n") == 14 and refused(quick(twice, 1)))
            for text in ("点击九号", "点击“十四号”", "点击«十四号»", "点击»十四号«", "点击＂十四号＂", "点击「十四号」",
                         "点击『十四号』", "点击‹十四号›", "点击十四号？", "点击-14号", "点击﹣14号", "右键点击-14号",
                         "点击14%", "点击14‰", "点击14﹪", "点击.14号", "点击14½", "请，点击“十四号”", "请，点击-14号",
                         "请，点击，十四号", "请，点击14%，谢谢", "请，点击十四号，谢谢？"):
                check(f"no button by name or number: {text}", refused(quick(text)))
            marks[14]["changed"] = time.time()
            check("the numbered control just changed", refused(step))
            marks[14]["changed"] = 0
            s.born += 1
            check("a fresh overlay does not inherit an old click", refused(step) and pressed == [114])
    finally:
        tongue.use(before)


def words_alone():
    mandarin_numbers()
    d = digits.Digits(types.SimpleNamespace(said="")); q = lambda t: d.quick(t, None) or {}
    for t, n in {"14": 14, "fourteen": 14, "twenty three": 23, "one hundred and twelve": 112, "one twelve": 112, "a hundred": 100, "two hundred": 200, "one hundred twenty three": 123, "a": None, "hundred": None, "one two": None, "one four": None, "and": None, "for teen": 14, "four teen": 14, "eight teen": 18, "one oh four": 104, "one zero four": 104, "1 0 4": 104, "one oh": None}.items(): check(f"number {t}", digits.number(t) == n, digits.number(t))
    for t in ("Show numbers.", "show me numbers", "can you show the numbers please", "put numbers on everything", "numbers on"): check(t, q(t).get("act") == "show")
    for t in ("Show me the numbers.", "show the numbers for March", "what are the numbers", "click 14", "open 3", "4", "type hello into 7", "click"): check(f"nothing while no numbers are up: {t}", not q(t), q(t))
    keeps, was, d.shown = d.keep, getattr(d.host, "s", None), types.SimpleNamespace(grid=None, auto=True, marks={2: dict(label="")}); d.keep = dict(only=None, live=False); d.host.s = types.SimpleNamespace(saying="How many people should I book it for?")
    check("a button beside it that he has just pressed says it another way: that is no other line", not digits.swapped({("Like Maya's post", 0)}, {("Liked Maya's post", 0)}) and digits.swapped({("Like Maya's post", 0)}, {("Liked Theo's post", 0)}) and digits.swapped({("Task 1", 0)}, {("Task 12", 0)}))
    check("numbers that are always there: two is his answer to the voice", not q("two"), q("two")); check("  click two is still the number", q("click two").get("n") == 2); d.host.s.saying = "Done."; check("  and so is two after no question", q("two").get("n") == 2); d.keep, d.host.s, d.shown = keeps, was, None
    for t in ("grid", "show the grid"): check(t, q(t).get("act") == "grid")
    s = d.shown = types.SimpleNamespace(grid=None, marks={i: dict(label="") for i in range(1, 60)})
    for t, n in {"Click 14.": 14, "click fourteen": 14, "can you click on number 14 please": 14, "press 7": 7, "open 3": 3, "tick box 9": 9, "Go to number 21": 21}.items(): check(t, q(t).get("n") == n, q(t))
    for t, (n, v) in {"Type Hello World into 7": (7, "Hello World"), "Please type hello in number seven.": (7, "hello"), "choose High from 9": (9, "High"), "set 9 to Very High.": (9, "Very High"), "Set 9 to 50%.": (9, "50%"), "set 9 to C++": (9, "C++"), "write see you at 5 into 12": (12, "see you at 5")}.items(): check(t, (q(t).get("n"), q(t).get("value")) == (n, v), q(t))
    for t, w in {"14": dict(n=14), "Fourteen.": dict(n=14), "number 14": dict(n=14), "click tree": dict(n=3), "right click for": dict(n=4, how="right"), "right click 14": dict(n=14, how="right"), "right-click on number fourteen": dict(n=14, how="right"), "left click 7": dict(n=7, how=None), "Double click 14": dict(n=14, how="double"), "double tap for": dict(n=4, how="double"),
                 "middle click 9": dict(n=9, how="middle"), "hover over 14": dict(n=14, how="hover"), "point at twenty three": dict(n=23, how="hover"), "move the mouse to 9": dict(n=9, how="hover"), "right click 14 and choose Rename": dict(n=14, how="right", pick="rename"), "drag 5 to 12": dict(act="drag", n=5, to=12), "drag five onto number twelve": dict(act="drag", n=5, to=12),
                 "drag 5 on top of 12": dict(act="drag", n=5, to=12), "drag for to ate": dict(act="drag", n=4, to=8), "drag 5 2 12": dict(act="drag", n=5, to=12), "drag twenty three to fifty": dict(act="drag", n=23, to=50), "drag thirty two to seven": dict(act="drag", n=32, to=7), "drag twenty two onto twelve": dict(act="drag", n=22, to=12), "drag twenty two two twelve": dict(act="drag", n=22, to=12), "drop 5 into 12": dict(act="drag", n=5, to=12)}.items(): check(t, bool(q(t)) and all(q(t).get(k) == v for k, v in w.items()), q(t))
    check("a bare number and a half sentence get the time to go on", all(q(t).get("more") for t in ("14", "click tree", "drag 5 to 1", "right click 2")))
    for t in ("60", "a", "for", "to", "14 percent", "fourteen dollars", "click for me", "click to open it", "click free", "drag 5", "drag 5 to the top", "drag it to 12", "drag 5 times 2", "move 5 to 12", "drop 5 to 12", "drop 5", "double 14", "right 14", "hover", "point 14", "point to the door", "double click the report", "right click", "hold 14", "double click 14 and choose Rename", "i'll be there at 14", "drag from here", "drop it here", "mark"): check(f"left alone, too: {t}", not q(t), q(t))
    d.host.terppilot = types.SimpleNamespace(open=True); check("after a question a bare number is the answer", not q("14") and q("click 14")); del d.host.terppilot
    s.marks[8] = dict(label="Ate"); check("a control that is called so is meant by its name", not q("click ate")); s.marks[8] = dict(label="")
    for t, k in {"numbers on the links only": "links", "show numbers on the links": "links", "only the buttons": "buttons", "only links": "links", "boxes only": "boxes", "only numbers on the text boxes": "boxes", "numbers on buttons only": "buttons"}.items(): check(t, (q(t).get("act"), q(t).get("only")) == ("show", k), q(t))
    for t, k in {"bigger numbers": "bigger", "Make the numbers bigger.": "bigger", "the numbers are too small": "bigger", "smaller numbers": "smaller", "make the numbers a bit smaller": "smaller", "the numbers are too big": "smaller"}.items(): check(t, (q(t).get("act"), q(t).get("way")) == ("size", k), q(t))
    for t in ("Keep the numbers on.", "leave the numbers on", "always show numbers", "keep the numbers on all the time"): check(t, q(t).get("act") == "keep", q(t))
    for t in ("stop showing the numbers", "don't keep the numbers on"): check(t, q(t).get("act") == "hide", q(t))
    for t in ("keep the numbers", "keep the numbers on the first page", "the bigger numbers are better", "bigger", "only links that work", "open the links only", "the links", "keep the numbers up to date", "numbers on the links are wrong"): check(f"left alone, as well: {t}", not q(t), q(t))
    d.shown = None
    for t in ("14", "bigger numbers", "links only", "only the buttons", "drag 5 to 12", "right click 14", "click for", "hover over 14"): check(f"nothing while none are up: {t}", not q(t), q(t))
    d.shown = s
    for t in ("don't click 14", "don't type hello into 7", "click the red button", "open 3 tabs", "what is 14", "press enter", "click", "scroll down", "I got 14 of them"): check(f"left alone: {t}", not q(t), q(t))
    for t in ("click one and twelve", "check one and eleven", "type hello into one and twelve", "click one and"): check(f"not one number: {t}", not q(t), q(t))
    check("click twenty waits for the three", q("click twenty").get("more") and q("click 1").get("more") and not q("click 23").get("more") and not q("click 7").get("more"))
    check("four after the word number, but it may go on", all((q(f"click number {w}").get("n"), q(f"click number {w}").get("more")) == (n, True) for w, n in dict(to=2, ate=8, **{"for": 4}).items()))
    d.host.said = "Click for."; s.marks = {i: dict(role="Button", label=f"B{i}") for i in range(1, 60)}
    check("click for is not pressed at once, the brain is told what 4 is", not q("click for") and "4 is button" in d.around(), d.around()); d.host.said = ""
    check("a number over 999 only if there is one", not q("open 2024") and not q("put milk into 2024")); s.marks = {1: 0, 1004: 0}; check("and then it can be pressed", q("click 1004").get("n") == 1004 and not q("open 2024")); s.marks = {i: 0 for i in range(1, 60)}
    # as_said: a zero in the middle, a number that was heard as a small word, and what is typed keeps its last sign
    for t, n in {"click one oh five": 105, "click two oh nine": 209, "click one twenty-five": 125, "click hundred and five": 105, "click number to": 2, "click number for": 4, "click to": None, "click for": None, "click oh": None, "click oh five": None, "click one oh fifteen": None, "pick a number to call": None}.items(): check(f"as said: {t}", q(t).get("n") == n, q(t))
    for t, (n, v) in {"set 9 to 50%.": (9, "50%"), "set 9 to C++": (9, "C++"), "set 9 to A-": (9, "A-"), "type 1,000 into number for.": (4, "1,000"), "set 9 to High!": (9, "High")}.items(): check(f"as said: {t}", (q(t).get("n"), q(t).get("value")) == (n, v), q(t))
    s.grid = [1]
    for t, a in {"4": ("in", "4"), "four two": ("in", "42"), "click": ("press", ""), "click five": ("press", "5"), "back": ("back", None), "for": ("in", "4"), "to": ("in", "2")}.items(): check(f"grid: {t}", (q(t).get("act"), q(t).get("way")) == a, q(t))
    for t, w in {"right click": ("press", "right", ""), "double click here": ("press", "double", ""), "right click 5": ("press", "right", "5"), "hover here": ("press", "hover", ""), "mark": ("mark", None, ""), "mark this spot": ("mark", None, ""), "drag from here": ("mark", None, ""), "drag from 5": ("mark", None, "5"), "pick it up here": ("mark", None, ""), "drop it here": ("drop", None, ""),
                 "drop": ("drop", None, ""), "drag it to here": ("drop", None, ""), "drop it in 5": ("drop", None, "5")}.items(): check(f"grid: {t}", (q(t).get("act"), q(t).get("how"), q(t).get("way")) == w, q(t))
    for t in ("mark it as read", "mark the email", "drop the call", "drag", "right", "drop it on the desktop", "14 apples", "put it there tomorrow", "pick it up"): check(f"grid, left alone: {t}", not q(t), q(t))
    check("grid: the browser's go back stays that", not q("go back"))
    check("the same words twice are one press", words.same_request("click 14", "Click fourteen.") and not words.same_request("click 14", "click 40"))
    d.shown = None; d.gone = time.time(); check("click 14 is answered when they have just gone", q("click 14").get("n") == 14); d.gone -= 99; check("and not much later", not q("click 14"))
    for c, said in dict(es="Muestra los números", de="Zeig die Nummern", fr="Affiche les numéros", pt="Mostra os números", it="Mostra i numeri").items():
        if c in tongue.ALL: tongue.use(c); check(f"{c}: {said}", q(tongue.en(said)).get("act") == "show", tongue.en(said))
    tongue.use("de"); d.shown = s; s.grid = None; s.marks = {i: dict(label="") for i in range(1, 60)}; check("de: Klick auf 14", q(tongue.en("Klick auf 14")).get("n") == 14, tongue.en("Klick auf 14")); tongue.use("en")
    # where they are put, at every scale and on a second screen
    sent = []; screens = [dict(id=0, x=0, y=0, w=1920, h=1080, scale=1.0, main=True), dict(id=1, x=-2560, y=-200, w=2560, h=1440, scale=1.5, main=False)]
    d.host = types.SimpleNamespace(screens=lambda: screens, shell=lambda *a, **k: None, push=lambda **m: sent.append(m), said="click 2"); d.sent = {}
    for k in (1, 1.25, 1.5, 2):
        marks = {n: dict(at=(round(k * (40 + 90 * (n % 9))), round(k * (40 + 30 * (n // 9))), round(k * (110 + 90 * (n % 9))), round(k * (62 + 30 * (n // 9))))) for n in range(1, 60)}
        out = digits.lay(marks, [], (0, 0, 1000 * k, 400 * k), k); far = max(max(marks[n]["at"][0] - x, y - marks[n]["at"][1] - (marks[n]["at"][3] - marks[n]["at"][1])) for n, x, y in out)
        apart = min(max(abs(a[1] - b[1]) / 7, abs(a[2] - b[2]) / 12) for a in out for b in out if a[0] < b[0]) / k
        check(f"each beside its own, none over another, at {round(100 * k)} percent", len(out) == 59 and far < 26 * k and apart >= .99, f"{far / k:.0f} px away at most, {apart:.1f} apart")
        for name, w, h, down, n in (("bars of small buttons", 16, 16, 26, 280), ("bars of usual ones", 24, 24, 24, 280)):      # nothing free anywhere, and three figures are wider than a button
            at = {i + 100: tuple(k * v for v in (10 + w * (i % 40), 10 + down * (i // 40), 10 + w * (i % 40) + w, 10 + down * (i // 40) + h)) for i in range(n)}; out = digits.lay({i: dict(at=b) for i, b in at.items()}, [], (0, 0, 1000 * k, 400 * k), k)
            hit = sum(any(abs(a[1] - b[1]) < 20 * k and abs(a[2] - b[2]) < 8 * k for b in out if b is not a) for a in out); off = [a for a in out if not (at[a[0]][0] - 24 * k < a[1] < at[a[0]][2] and at[a[0]][1] - 1 <= a[2] <= at[a[0]][3] + k)]
            check(f"{name} at {round(100 * k)} percent: no number over another, each on its own", not hit and not off, f"{hit} of {n} over another, {len(off)} elsewhere")
        row = lambda n, many, y, wide, gap: {n + i: dict(at=tuple(round(k * v) for v in (40 + i * (wide + gap), y, 40 + i * (wide + gap) + wide, y + 20))) for i in range(many)}
        menu, tools = row(1, 9, 5, 56, 2), row(10, 24, 27, 20, 1); under = lambda marks, texts=(): {n for n, x, y in digits.lay(marks, list(texts), (0, 0, 1000 * k, 400 * k), k) if y - 10.1 * k >= marks[n]["at"][3]}
        check(f"small icons under a menu: each number just under its own, at {round(100 * k)} percent", under(menu | tools) == set(range(11, 34)), under(menu | tools))
        check("but not over words, nor where something else to press is close below, nor in a table", not under(menu | tools, [(60 * k, 50 * k, 300 * k, 62 * k)]) and not under(menu | tools | row(40, 24, 72, 20, 1)) and not under(row(1, 8, 20, 20, 1) | row(11, 8, 41, 20, 1) | row(21, 8, 62, 20, 1)))
    s = digits.Shown.__new__(digits.Shown); s.__dict__.update(grid=None, laid=None, frame=(-2000, 100, -500, 900), marks={1: dict(at=(-1900, 200, -1800, 230), role="Button", label="Save"), 2: dict(at=(-1700, 200, -1600, 230), role="Button", label="")})
    d.shown = s; d.paint(s, types.SimpleNamespace(body=[])); m = sent[-1]; check("on the second screen, in its own pixels", m["screen"] == 1 and len(m["marks"]) == 2 and 635 < m["marks"][0][1] < 660 and 400 < m["marks"][0][2] < 430, m["marks"])
    check("the brain is told which one he means", "2 is button" in d.around() and "Save" not in d.around(), d.around())
    s.grid = [(-2000, 100, -500, 900)]; d.paint(s); check("the grid", len(sent[-1]["lines"]) == 8 and [x[0] for x in sent[-1]["marks"]] == list(range(1, 10)))
    d.hide(); check("hidden", sent[-1]["marks"] == [] and d.sent == {} and not d.busy())
    try: d.serve(dict(do="numbers", act="hide"), None); check("hide without any", False)
    except Trouble as e: check("hide without any", "no numbers" in str(e))


def by_hand():
    """More than a click, on a page of paper: what is asked before it, what then goes to the pen, and what brings the numbers back. The rules are the real ones of strokes.py and pilot.py."""
    import page, strokes
    rows = lambda *q: {i: dict(id=i, role=role, label=label, value="", selected=False if role == "ListItem" else None, enabled=True, web=True, focused=False, hint="", at=(20, 40 * i, 120, 40 * i + 30), el=types.SimpleNamespace(CurrentIsOffscreen=False, CurrentName=label, at=(20, 40 * i, 120, 40 * i + 30)), frame=dict(x=20, y=40 * i, w=100, h=30)) for i, (role, label) in enumerate(q, 1)}
    class Paper:
        """A page as the hands see it."""
        url, title, app, blind, canvas, painted, tabs, doc, asks, kept, options, old, at_, since = "https://example.com/shop", "Shop", "chrome.exe", False, None, {}, [], 1, "", 0, {}, False, 5.0, 1
        at, his, tap, called = dict(window_id=7, pid=0), staticmethod(page.Page.his), None, staticmethod(lambda r: "")
        def __init__(self): self.rows = rows(("Button", "Folder"), ("Button", "Delete order"), ("ListItem", "Card one"), ("Button", "Recycle Bin"), ("Button", ""), ("Hyperlink", "News"), ("Edit", "Name"))
        body = property(lambda self: list(self.rows.values())); text = property(lambda self: " ".join(r["label"] for r in self.body)); labels = property(lambda self: [r["label"] for r in self.body])
        def steady(self): return self
        first = read = look = recent = steady
        def around(self, id): return "", False
        def cursor(self): return None
        def signature(self, step): return self.title
        def reach(self, r): return digits.middle(r["at"])
        point = reach
    asked, yes, did, notes, live = [], [True], [], [], [True]; paper = Paper(); paper.doc = types.SimpleNamespace(at=(0, 0, 800, 600))
    def approve(what, item=""): asked.append(what); return yes[0]
    L = pilot.TerpPilot(None, None, approve); S = strokes.Strokes.__new__(strokes.Strokes); L.window, L.waited = paper, 0.0
    class Stub(types.SimpleNamespace):
        live = property(lambda self: live[0])
        def owner(self, do): return d if do == "numbers" else S if do == "drag" else None
    host = Stub(terppilot=L, approve=approve, said="", goal="", screens=lambda: [dict(id=0, x=0, y=0, w=800, h=600, scale=1.0, main=True)], shell=lambda *a, **k: None, log=lambda *a, **k: notes.append(k), hands=None)
    host.desktop = types.SimpleNamespace(front=7, private=lambda h: False, current=lambda: types.SimpleNamespace(at=dict(window_id=host.desktop.front, pid=0), app="chrome.exe")); d = digits.Digits(host); S.host, S.halt, S.pages, S.mine = host, False, [], []
    host.push = lambda **m: d.acks[m["seq"]].set() if m.get("seq") in d.acks else None
    L.host = host
    class Pen:
        queued, hwnd = False, 7
        def look(self): pass
        def send(self, *a, **k): pass
        def move(self, x, y, *a, **k): did.append(("move", round(x), round(y)))
        def press(self, x, y, button="left", times=1, **k): did.append((button, times, round(x), round(y))); paper.title += "!"
        def stroke(self, points, *a): did.append(("drag", *(round(v) for q in points for v in q)))
    S.pen = lambda w: Pen(); S.unchanged = lambda *a, **k: lambda: False
    still = lambda: (0, 0); still.back = lambda: None; S.rolled = lambda window, row: still; S.landed = lambda *a, **k: lambda got: None         # nothing scrolls on paper, and what a page makes of a drop is a matter for strokes_test.py
    keep = {(o, n): getattr(o, n) for o, n in ((digits, "frame"), (digits, "u"), (digits.native, "inside"), (digits.Digits, "sight"), (digits.Digits, "watch"), (digits.Shown, "spots"), (strokes.pages, "tabs"), (strokes.pages, "box_of"), (strokes.carry, "Trip"), (strokes.gaming, "closed"), (strokes, "picture"), (page, "client"))}
    digits.u = types.SimpleNamespace(WindowFromPoint=lambda p: 0)         # whatever really lies at that place of the screen
    digits.frame = digits.native.inside = lambda h: (0, 0, 800, 600); digits.Digits.sight = lambda me, s, first=False: (setattr(s, "sight", paper), setattr(s, "frame", digits.frame(s.hwnd)), paper)[2]; digits.Digits.watch = lambda me, s: None; digits.Shown.spots = lambda s: []
    strokes.pages.tabs = lambda h: []; strokes.pages.box_of = lambda el: el.at; strokes.carry.Trip = lambda *a, **k: types.SimpleNamespace(set=lambda: None, end=lambda: None, began=False, lost=lambda: False); strokes.gaming.closed = lambda *a, **k: None; page.client = lambda: None; strokes.picture = lambda h: (strokes.np.zeros((600, 800, 3), strokes.np.uint8), (0, 0))
    real = strokes.Strokes.find; S.find = lambda window, v: ((.8 * float(v[0]), .6 * float(v[1])), None) if isinstance(v, list) else real(S, window, v)          # there is no window whose corners could be asked for
    def go(text, answer=True):
        yes[0] = answer; asked.clear(); did.clear(); L.told = []; L.halted = False; step = d.quick(text, paper)
        try: L.serve(step, paper); return "; ".join(L.told) or d.outcome
        except Exception as e: return f"{type(e).__name__}: {e}"
    n = lambda label: next(n for n, m in d.shown.marks.items() if m["label"] == label)
    try:
        r = go("show numbers"); check("paper: numbers", len(d.shown.marks) == 7, r)
        r = go(f"right click {n('Card one')}"); check("right click", ("right", 1, 70, 135) in did and not asked and r == "Right clicked Card one.", (r, did, asked))
        r = go(f"double click {n('Card one')}"); check("double click", ("left", 2, 70, 135) in did and not asked and r == "Double clicked Card one.", (r, did, asked))
        r = go(f"hover over {n('Delete order')}"); check("hover asks nothing and presses nothing", ("move", 70, 95) in did and all(x[0] == "move" for x in did) and not asked, (r, did, asked))
        r = go(f"drag {n('Card one')} to {n('Folder')}"); check("drag", did == [("drag", 70, 135, 70, 55)] and not asked and r == "Dragged Card one to Folder.", (r, did, asked))
        for how in ("right", "double", "middle"):
            r = go(f"{how} click {n('Delete order')}", False); check(f"a risky one asks: {how} click", len(asked) == 1 and "Delete" in asked[0] and not did, (r, did, asked))
        r = go(f"drag {n('Card one')} onto {n('Recycle Bin')}", False); check("a drop on the bin asks", len(asked) == 1 and "Recycle Bin" in asked[0] and not did, (r, did, asked))
        r = go(f"drag {n('Card one')} onto {n('Recycle Bin')}"); check("and is done after a yes", len(asked) == 1 and len(did) == 1, (r, did, asked))
        r = go(f"drag {n('Card one')} to {n('')}", False); check("a drop on a button without a name asks", len(asked) == 1 and "without a name" in asked[0] and not did, (r, did, asked))
        r = go(f"double click {n('')}", False); check("a double click on one, too", len(asked) == 1 and "without a name" in asked[0] and not did, (r, did, asked))
        r = go(f"{n('Delete order')}", False); check("a bare number asks what a click asks", len(asked) == 1 and "Delete" in asked[0] and not did, (r, did, asked))
        paper.rows[3]["label"] = "Card two"; r = go("drag 3 to 1"); check("what says something else is not dragged", digits.STALE in r and not did, r); r = go("drag 1 to 3"); check("and nothing is dropped on it", digits.STALE in r and not did, r); r = go("right click 3"); check("nor right clicked", digits.STALE in r and not did, r)
        r = go("drag 3 to 3"); check("onto itself", "twice" in r and not did, r); r = go("drag 3 to 90"); check("no such number", "no number 90" in r and not did, r)
        size = d.sent[0]["size"]; r = go("bigger numbers"); check("bigger", d.sent[0]["size"] > size and "bigger" in r, r); [go("bigger numbers") for _ in range(4)]; r = go("bigger numbers"); check("not without end", "do not get any bigger" in r and d.sent[0]["size"] == round(12 * digits.SIZES[-1], 1), r); [go("smaller numbers") for _ in range(3)]
        r = go("numbers on the links only"); check("links only", [m["label"] for m in d.shown.marks.values()] == ["News"] and "links" in r, r); r = go("boxes only"); check("boxes only", [m["label"] for m in d.shown.marks.values()] == ["Name"], r)
        r = go("show numbers"); check("and all of them again", len(d.shown.marks) == 7)
        ask = lambda label: L.risk(dict(do="menu", id=next(i for i, x in paper.rows.items() if x["label"] == label), path=[]), paper); check("the menu of a classic window's control asks by its name, too", "Delete order" in (ask("Delete order") or "") and not ask("Card two"), ask("Delete order"))
        tap, act, sent = Paper.tap, L.act, []; del Paper.tap; L.act = lambda step, window: sent.append(step); ids = digits.Digits.classic; digits.Digits.classic = staticmethod(lambda row, window: row["id"])
        r = go("right click 1"); r = go("right click 1 and choose Rename"); L.act = act; Paper.tap = tap; digits.Digits.classic = staticmethod(ids); check("in a classic window it is the menu step", sent == [dict(do="menu", id=1, path=[]), dict(do="menu", id=1, path=["rename"])] and r == "Chose rename for Folder.", (sent, r))
        # they come back
        was = d.shown; r = go("keep the numbers on"); check("kept: those he sees stay as they are", d.shown is was and d.keep and "hide the numbers" in r, r); d.hide(True); paper.rows[1]["label"] = "Sell"; end = clock() + 3
        while not d.shown and clock() < end: time.sleep(.02)
        check("they come back by themselves", d.shown and d.shown is not was and d.shown.auto, notes); r = go("click 1"); check("a number that means something else now is not pressed at once", "look again" in r and not did, r); r = go("double click 4", False); check("one that is the same is", len(asked) == 1, (r, asked))
        d.shown.born -= 9; r = go("double click 1"); check("nor refused for long", ("left", 2, 70, 55) in did, r)
        d.stop(); check("stop leaves them, and has nothing to end", d.shown and d.keep and not d.busy()); d.hide(True); live[0] = False; time.sleep(.5); check("not after he has hung up", not d.shown and d.keep); live[0] = True; time.sleep(.6); check("and again with the next call", bool(d.shown), notes)
        r = go("hide the numbers"); time.sleep(.5); check("hidden for good", not d.shown and not d.keep, r)
        # the grid
        go("grid"); go("1"); r = go("drag from 7"); check("grid: marked, and the whole window again", d.mark and len(d.shown.grid) == 1 and "drop it here" in r and any(m[0] == "+" for m in d.sent[0]["marks"]), r); go("9"); r = go("drop it here"); check("grid: from one spot to the other", did and did[0][0] == "drag" and max(abs(a - b) for a, b in zip(did[0][1:], (44, 167, 667, 500))) < 2 and not d.shown and not d.mark, (r, did))
        go("grid"); r = go("drop it here"); check("grid: nothing marked", "Nothing is marked" in r and not did, r); go("mark"); paper.rows[9] = dict(paper.rows[2], id=9, label="New", at=(300, 250, 500, 350)); r = go("drop it in 1"); check("grid: what was marked has changed", "has changed" in r and not did, r); del paper.rows[9]
        go("mark"); go("1"); d.shown.grid.append((20, 160, 120, 190)); r = go("drop it here", False); check("grid: a drop on the bin asks", len(asked) == 1 and "Recycle Bin" in asked[0] and not did, (r, did, asked))
        d.shown.grid.append((20, 80, 120, 110)); r = go("double click", False); check("grid: so does a double click on Delete", len(asked) == 1 and "Delete" in asked[0] and not did, (r, did, asked))
        go("grid"); r = go("right click"); check("grid: right click where nothing is", ("right", 1, 400, 300) in did and not asked, (r, did, asked))
        paper.blind = True; go("grid"); r = go("double click", False); check("grid: a spot in a picture without words asks", len(asked) == 1 and "no words" in asked[0] and not did, (r, did, asked)); paper.blind = False
        text = dict(paper.rows[1], id=11, role="Text", at=(300, 250, 500, 350)); spots = Paper.body
        for how in ("double", "middle"):        # many a page makes its buttons of plain text, which has no number
            Paper.body = property(lambda self: [*self.rows.values(), dict(text, label="Pay now")]); go("grid"); r = go(f"{how} click", False); check(f"grid: a {how} click on plain text that pays asks", len(asked) == 1 and "Pay now" in asked[0] and not did, (r, did, asked))
            Paper.body = property(lambda self: [*self.rows.values(), dict(text, label="Nice weather")]); go("grid"); r = go(f"{how} click", False); check(f"grid: a {how} click on ordinary words does not", not asked and did, (r, did, asked))
            Paper.body = spots; go("grid"); r = go(f"{how} click", False); check(f"grid: a {how} click where no words are asks", len(asked) == 1 and "no words" in asked[0] and not did, (r, did, asked))
        text = dict(paper.rows[1], id=11, role="Text", label="Select all images with a bus"); paper.rows |= {11: text, 12: dict(text, id=12, role="Button", label="Verify")}; go("show numbers")
        if digits.overlay.puzzle(paper.body): r = go("drag 3 to 1"); check("a puzzle that wants a human is his", not did and "Dragged" not in r, r)
        else: check("the test's own puzzle is one", False)
    finally:
        d.close()
        for (o, name), f in keep.items(): setattr(o, name, f)


def which_ones():
    """What gets a number, and whether a number can come to mean something else. The readings are made up, the rest is the add-on itself."""
    real, digits.u = digits.u, types.SimpleNamespace(WindowFromPoint=lambda p: 0)          # on a real screen some other window lies there
    try: made_up()
    finally: digits.u = real


def made_up():
    d = digits.Digits(types.SimpleNamespace(screens=lambda: [dict(id=0, x=0, y=0, w=1000, h=800, scale=1.0)], said=""))
    def shown():
        s = digits.Shown.__new__(digits.Shown); s.__dict__.update(hwnd=1, frame=(0, 0, 1000, 800), numbers={}, marks={}, last={}, pressed=(0, 0.0), grid=None, busy=False); return s
    def row(id, role, label, at, web=True): return dict(id=id, role=role, label=label, at=at, web=web, enabled=True, selected=None, value="", hint="", el=types.SimpleNamespace(CurrentBoundingRectangle=types.SimpleNamespace(left=at[0], top=at[1], right=at[2], bottom=at[3])))
    def take(s, *rows): d.take(s, types.SimpleNamespace(rows={r["id"]: r for r in rows if r["role"] != "Text"}, body=list(rows), doc=1, tabs=[], url="", at_=0.0, his=lambda r: False)); return {m["id"]: n for n, m in s.marks.items()}
    n = take(shown(), row(1, "Hyperlink", "Buy", (10, 100, 90, 130)), row(2, "Button", "Buy", (12, 102, 88, 128)), row(3, "Button", "Buy", (200, 100, 280, 130)), row(4, "Hyperlink", "Help", (300, 100, 400, 130)), row(5, "Button", "Close help", (380, 102, 398, 128)))
    check("a link around a button is one thing, and has one number", set(n) == {2, 3, 4, 5}, n)
    n = take(shown(), row(1, "TabItem", "Mail", (10, 100, 90, 130)), row(2, "Hyperlink", "Mail", (10, 100, 90, 130)), row(3, "CheckBox", "Mail", (200, 100, 280, 130)), row(4, "Button", "Mail", (200, 100, 280, 130))); check("a tab around a link too, but not a tick box", set(n) == {2, 3, 4}, n)
    n = take(shown(), row(1, "Button", "Close", (950, 4, 990, 34), False), row(2, "Button", "Close", (850, 740, 950, 770), False)); check("the Close of a dialog has a number, that of its frame has none", set(n) == {2}, n)
    line = lambda i, y, *t: [row(100 * i + j, "Text", x, (20 + 150 * j, y + dy, 120 + 150 * j, y + dy + 16)) for j, (x, dy) in enumerate(t)] + [row(i, "Button", "Delete", (600, y, 680, y + 24))]
    late = lambda s, n: time.time() - s.marks[n]["changed"] < digits.KEEN
    s = shown(); take(s, *line(1, 100, ("Holiday photos", 4), ("Open", 4), ("12:04", 4)), *line(2, 130, ("Tax papers", 4), ("Open", 4), ("12:09", 4)))
    take(s, *line(1, 100, ("Holiday photos", 4), ("Open", 4), ("12:05", 4)), *line(2, 130, ("Tax papers", 4), ("Open", 4), ("12:10", 4))); check("only a clock went on: the same", not late(s, 1) and not late(s, 2))
    take(s, *line(1, 90, ("Holiday photos", 4), ("Open", 4), ("Side", 14)), *line(2, 120, ("Tax papers", 4), ("Open", 4))); check("it slid: the same", not late(s, 1) and not late(s, 2))
    take(s, *line(1, 90, ("Tax papers", 4), ("In use", 4)), *line(2, 120, ("Tax papers", 4), ("Open", 4))); check("the list gave this Delete to another line: not what he read the number on", late(s, 1) and not late(s, 2))
    s = shown(); take(s, row(1, "Button", "Keep", (10, 100, 90, 130)), row(2, "Button", "Help", (200, 100, 280, 130))); take(s, row(2, "Button", "Help", (200, 100, 280, 130))); take(s, row(1, "Button", "Remove", (10, 100, 90, 130)), row(2, "Button", "Help", (200, 100, 280, 130)))
    check("away for a moment and back as something else: not what he read the number on", late(s, 1) and not late(s, 2))


def windows_too(only):
    from hands import Hands
    from desk import Desk
    from draw_test import Stand
    import pages as lab, page, native
    SHOTS.mkdir(parents=True, exist_ok=True)
    h = Hands("digits"); h.call("set_agent_cursor_enabled", enabled=False); site = lab.Site(h); desks = []
    real = hosting.screens(); print("screens", real)
    stand = Stand(dict(real[0])); asked, yes, logs = [], [True], []

    def approve(what, chosen=()): asked.append(what); return yes[0]
    class Script:                               # no model may be asked for any of this
        saw = None
        def ask(self, text, on_text=None, picture=None): self.saw = text; on_text(json.dumps(dict(do="fail", say="the brain was asked")) + "\n")
        def drop(self): return True
    L = pilot.TerpPilot(h, Script(), approve); desk = types.SimpleNamespace(front=None, seen={}, elsewhere=lambda *a, **k: None, has=lambda n: False, running=lambda n: None, describe=lambda w: "", rolling=lambda: False)
    stand.terppilot, stand.approve, stand.desktop, stand.hands, stand.said = L, approve, desk, h, ""; stand.log = lambda *a, **k: logs.append((a, k))
    d = digits.Digits(stand); outlined = []; stand.draw = types.SimpleNamespace(clicked=d.clicked, touch=lambda at, **k: outlined.append(at), untouch=lambda: None, close=lambda: None); L.host = stand
    stand.quick, stand.owner = d.quick, lambda do: d if do == "numbers" else None
    glass = ThreadPoolExecutor(1); there = lambda f: glass.submit(f).result(); there(stand.open)           # the browser that shows the overlay keeps to a thread of its own

    def go(goal, g):
        asked.clear(); desk.front = g.at["window_id"]; t = clock(); r = L.run(goal, g, 3, desk, quick=True) or dict(status="to the brain", say="", quick=None); r["ms"] = round(1000 * (clock() - t)); return r
    why = []
    class Told(digits.Trouble):                 # where it gave up, and over what
        def __init__(self, *a):
            at = sys._getframe(1); why[:] = [f"{at.f_code.co_name} {at.f_lineno}", repr(sys.exc_info()[1])[:160]] + [repr(x)[:90] for k in ("then", "now") if (x := at.f_locals.get(k))]; super().__init__(*a)
    digits.Trouble = Told
    see = lambda r, more="": f"{r['status']} in {r['ms']} ms: {r['say'][:120]} {more}" + f" {why}" * (r["status"] == "fail")
    def on_glass():
        time.sleep(.03); return {n if n == "+" else int(n): (x, y) for n, x, y in there(lambda: stand.page.evaluate("() => [...document.querySelectorAll('#digits text')].map(t => [t.textContent, +t.getAttribute('x'), +t.getAttribute('y')])"))}
    def wait(test, most=2.5):
        end = clock() + most
        while not (ok := test()) and clock() < end: time.sleep(.03)
        return ok
    def look(name, g):                          # the window with its numbers, for a pair of eyes
        import cv2, sight
        image, (x, y), k, _ = sight.capture(g); there(lambda: (stand.behind(base64.b64encode(cv2.imencode(".png", image)[1]).decode(), x, y, round(image.shape[1] * k)), stand.page.screenshot(path=str(SHOTS / f"{name}.png"))))
    def corner(g):                              # from the page's points to the screen's
        r, z = page.box_of(g.steady().doc), site.js("devicePixelRatio"); return lambda x, y: (r[0] + x * z, r[1] + y * z)
    tally = dict(right=0, wrong=0, none=0)
    def other(name):                            # a practice page that lies one folder up
        site.tab.call("Page.navigate", url=Path(lab.lc.__file__).with_name(name).as_uri()); time.sleep(1.2); g = page.Page(h, site.pid, site.hwnd); g.app = lab.APP; return g.read()

    def page_run(name, url, zoom=1.0, tries=10):
        g = other(url) if url in ("social.html", "bulk.html") else site.show(url); site.js(f"document.body.style.zoom={zoom}"); time.sleep(.4)
        site.js("window.hit=[]; addEventListener('click', e => { const t = e.target.closest('button,a,input,select,textarea,summary,[role],[onclick],label') || e.target, r = t.getBoundingClientRect(); hit.push([r.left, r.top, r.right, r.bottom, t.tagName]); if (t.tagName === 'A') e.preventDefault() }, true)")
        r = go("Show numbers", g); glass = on_glass(); at = corner(g); n = [x for x, m in d.shown.marks.items() if m["web"] and m["role"] not in ("ComboBox",)] if d.shown else []
        check(f"{name}: numbers", r["status"] == "done" and len(glass) == len(d.shown.marks) > 5, see(r, len(glass))); look(name, g)
        got, odd = dict(right=0, wrong=0, none=0), []
        for x in random.Random(name).sample(n, min(tries, len(n))):
            if not d.shown or x not in d.shown.marks: go("Show numbers", g); x = x if x in d.shown.marks else random.choice(list(d.shown.marks))
            spot = wait(lambda: on_glass().get(x)); m = d.shown.marks[x]         # off for a moment while the page slides
            before = len(site.js("hit") or []); r = go(f"click {x}", g); hits = (site.js("hit") or [])[before:]; boxes = [(*at(b[0], b[1]), *at(b[2], b[3])) for b in hits]
            mid = digits.middle(m["at"]); fits = [b for b in boxes if b[0] - 4 <= mid[0] <= b[2] + 4 and b[1] - 4 <= mid[1] <= b[3] + 4]; near = spot and m["at"][0] - 34 * real[0]["scale"] <= spot[0] + real[0]["x"] <= m["at"][2] and m["at"][1] - 6 <= spot[1] + real[0]["y"] <= m["at"][3] + 14
            kind = "none" if not hits else "right" if fits and near else "wrong"; got[kind] += 1; tally[kind] += 1
            if kind != "right": odd.append((x, m["role"], m["label"][:30], see(r))); print("     ", x, m["role"], repr(m["label"][:30]), m["at"], "pressed", boxes[:1], "number at", spot, see(r))
        check(f"{name}: ten numbers press ten right things", got["wrong"] == 0 and got["none"] == 0, (got, odd)); go("hide numbers", g); return g

    def names():
        page_run("store", "numbers.html"); page_run("social", "social.html"); page_run("bulk", "bulk.html")
    def scales():
        for z in (1.25, 1.5, 2): page_run(f"store-{round(100 * z)}", "numbers.html?n=40", z, 6)
    def classic():
        x = Desk("numbers", "numbers.ps1"); desks.append(x); w = pilot.Window(h, x.pid, native_window(x.pid)); w.app = "pwsh.exe"; w.read()
        r = go("Show numbers", w); check("classic: numbers", r["status"] == "done" and len(d.shown.marks) >= 44, see(r, len(on_glass()))); look("classic", w)
        got, mid = dict(right=0, wrong=0, none=0), lambda q: digits.middle(q[3]["at"])[1]
        rows = [(m["at"][1], m["at"][0], n, m) for n, m in d.shown.marks.items() if m["role"] in ("Button", "CheckBox", "Edit")]; lines = []
        for q in sorted(rows, key=mid):         # the window's ten lines, from what is on the glass
            lines[-1].append(q) if lines and mid(q) - mid(lines[-1][0]) < 12 else lines.append([q])
        for _, _, n, m in random.Random(4).sample(rows, 10):
            i = next(i for i, line in enumerate(lines) if any(q[2] == n for q in line)); same = [q[2] for q in sorted(lines[i], key=lambda q: q[1])]
            want = dict(Button=f"b{i}{same.index(n)}", CheckBox=f"c{i}", Edit=f"t{i}")[m["role"]]; before = len(x.state()["did"]); r = go(f"click {n}", w); wait(lambda: len(x.state()["did"]) > before, 1); did = x.state()["did"][before:]
            kind = "right" if did == [want] else "wrong" if did else "none"; got[kind] += 1; tally[kind] += 1
            if kind != "right": print("     ", n, m["role"], want, did, see(r))
        check("classic: ten numbers press ten right things", got["right"] == 10, got)
        n = next(n for n, m in d.shown.marks.items() if m["role"] == "Edit"); r = go(f"Type Hello World into {n}", w); check("classic: type into a number", r["status"] == "done" and x.state()["text"][0] == "Hello World", see(r, x.state()["text"][:2]))
        takes = [n for n, m in d.shown.marks.items() if m["role"] == "ListItem"]; before = len(x.state()["did"]); r = go(f"click {takes[1]}", w); did = x.state()["did"][before:]; check("classic: the second of two rows with one name", did == ["l1"] or not did and r["status"] == "fail", see(r, did)); go("hide numbers", w)
        x = Desk("orders"); desks.append(x); x.hwnd = native_window(x.pid); w = pilot.Window(h, x.pid, native_window(x.pid)); w.app = "pwsh.exe"; w.read(); go("Show numbers", w); n = next(n for n, m in d.shown.marks.items() if m["label"] == "Delete order"); before = len(x.state()["orders"])
        yes[0] = False; r = go(f"click {n}", w); check("what asks by its name asks by its number", len(asked) == 1 and "Delete" in asked[0] and len(x.state()["orders"]) == before, see(r, asked)); yes[0] = True; go("hide numbers", w)
        over = digits.frame(x.hwnd); g = site.show("numbers.html"); r = go("Show numbers", g); under = [m for m in d.shown.marks.values() if over[0] < digits.middle(m["at"])[0] < over[2] and over[1] < digits.middle(m["at"])[1] < over[3]]
        check("what lies under another window gets none", not under and 5 < len(d.shown.marks) < 200, see(r, len(under))); go("hide numbers", g)
        while desks: desks.pop().close()
    def native_window(pid):
        end = clock() + 8
        while clock() < end:
            for hwnd, p, _ in native.titles():
                if p == pid: return hwnd
            time.sleep(.1)
    def slow():                                 # where the time goes
        import cProfile, pstats
        g = site.show("numbers.html"); go("Show numbers", g); n = {m["hint"]: n for n, m in d.shown.marks.items()}; q = cProfile.Profile(); q.enable()
        for i in range(4): go(f"click {n[f'e{i}']}", g)
        q.disable(); pstats.Stats(q).sort_stats("cumtime").print_stats(45)
        q = cProfile.Profile(); q.enable()
        for i in range(4): go("Show numbers", g)
        q.disable(); pstats.Stats(q).sort_stats("cumtime").print_stats(28)
    def fast():
        g = site.show("numbers.html"); times, painted = [], []
        for i in range(18):
            if i < 9: site.js(f"note.value={i}"); page.Known.of(site.hwnd).last = None; time.sleep(.2)
            t = clock(); r = go("Show numbers", g); times.append(r["ms"]); done = next(a for a, m in reversed(stand.logs) if m["t"] == "digits done"); painted.append(round(1000 * (done - t))); go("hide numbers", g); time.sleep(.3)
            if len(times) == 9: print("      nothing read before:", sorted(painted), "ms"); cold, painted = painted, []
            if len(times) >= 9: page.Page(h, site.pid, site.hwnd).recent(2)              # what desktop.prepare does while he is still talking
        for what, x in (("not read before", cold), ("read while he was talking", painted)): check(f"numbers on 200 controls, {what}", statistics.median(x) < 300, f"on the glass after {statistics.median(x)} ms in the middle of {len(x)}, {min(x)} to {max(x)}")
        go("Show numbers", g); n = {m["hint"]: n for n, m in d.shown.marks.items()}; print("      ", len(n), [x for x in (f"{a}{i}" for a in "clei" for i in range(50)) if x not in n]); times = [go(f"click {n[f'c{i}']}", g)["ms"] for i in range(7)]; check("a press by number", site.js("did").count("c3") == 1, f"{statistics.median(times)} ms in the middle, {min(times)} to {max(times)}")
    def stale():
        g = site.show("numbers.html"); go("Show numbers", g); n = {m["hint"]: n for n, m in d.shown.marks.items()}; did = lambda: site.js("did")
        r = go("click 900", g); check("no such number", r["status"] == "fail" and "no number 900" in r["say"] and not did(), see(r))
        site.js("e3.textContent='Remove'"); r = go(f"click {n['e3']}", g); check("the words on it changed just now: not pressed", r["status"] == "fail" and "say show numbers again" in r["say"] and not did(), see(r, did()))
        r = go(f"click {n['e4']}", g); check("its neighbour is still what it was", did() == ["e4"], see(r, did()))
        site.js("r5.before(r20)"); time.sleep(.5); r = go(f"click {n['e5']}", g); check("moved: the number went along", did() == ["e4", "e5"], see(r, did())); glass = on_glass(); check("and is seen there", d.shown.marks[n["e5"]]["at"][0] - 40 < glass[n["e5"]][0] < d.shown.marks[n["e5"]]["at"][2])
        site.js("r6.remove()"); r = go(f"click {n['e6']}", g); check("gone: refused", r["status"] == "fail" and "say show numbers again" in r["say"] and len(did()) == 2, see(r, did()))
        site.js("m.prepend(Object.assign(document.createElement('button'),{textContent:'New one',id:'new1'}))"); check("a new control gets a new number", wait(lambda: any(m["label"] == "New one" and k > max(n.values()) for k, m in d.shown.marks.items())))
        r = go(f"click {n['play']}", g); r = go(f"click {n['play']}", g); check("Play that says Pause since he pressed it", did()[-2:] == ["play", "play"], see(r, did()[-3:]))
        site.js("did.length=0"); r = go(f"Type two nuts into {n['part']}", g); check("type into a number", r["status"] == "done" and site.js("part.value") == "two nuts", see(r, site.js("part.value")))
        r = go(f"Type three bolts into {n['note']}", g); check("and into one with something in it", r["status"] == "done" and site.js("note.value") == "three bolts", see(r, site.js("note.value")))
        r = go(f"click {n['sort']}", g); check("a drop-down says what it has", "Say: set" in r["say"] and site.js("sort.value") == "Name", see(r)); r = go(f"set {n['sort']} to price", g); check("and takes one of it", site.js("sort.value") == "Price", see(r))
        r = go(f"tick {n['c9']}", g); r = go(f"tick {n['c9']}", g); check("tick twice is still ticked", site.js("c9.checked") is True and site.js("did").count("c9") == 1, see(r))
        yes[0] = False; site.js("did.length=0"); r = go(f"click {n['i7']}", g); check("one without a name asks", len(asked) == 1 and "without a name" in asked[0] and not did() and r["status"] == "declined", see(r, asked)); yes[0] = True; r = go(f"click {n['i7']}", g); check("and is pressed after a yes", did() == ["i7"], see(r, did()))
        site.js("document.body.style.height='4000px';e8.textContent='Delete part'"); time.sleep(2); yes[0] = False; site.js("did.length=0"); r = go(f"click {n['e8']}", g); check("a risky one asks", asked and "Delete" in asked[0] and not did(), see(r, asked)); yes[0] = True
        was = d.shown.marks[n["e30"]]["at"]; site.js("scrollTo(0,60)"); check("scrolled: off, and back in place", wait(lambda: (y := on_glass().get(n["e30"])) and (m := d.shown.marks.get(n["e30"])) and m["at"] != was and abs(y[1] - m["at"][3]) < 30)); r = go(f"click {n['e30']}", g); check("and right", did() == ["e30"], see(r, did()))
        desk.front = 1; check("another window in front: gone", wait(lambda: not d.shown and not on_glass())); r = go("click 14", g); check("and a number from before is refused", r["status"] == "fail" and "say show numbers again" in r["say"], see(r))
        go("Show numbers", g); site.tab.call("Page.navigate", url=lab.AT + "long.html"); check("another page: gone", wait(lambda: not d.shown and not on_glass(), 4))
        g = site.show("numbers.html"); go("Show numbers", g); d.stop(); check("stop takes them away", wait(lambda: not on_glass()) and not d.shown); r = go("hide numbers", g); check("nothing to hide is said", "no numbers" in r["say"], see(r))
        slow = digits.Digits.sight; digits.Digits.sight = lambda me, *a: (slow(me, *a), setattr(L, "halted", True), me.stop())[0]
        r = go("Show numbers", g); digits.Digits.sight = slow; time.sleep(.2); check("stop while the window is read: none come up", r["status"] == "stopped" and not d.shown and not on_glass(), see(r))
        r = go("Show numbers", g); chrome = [m for m in d.shown.marks.values() if not m["web"]]; check("the browser's own buttons have some too, after the page's", {"TabItem"} < {m["role"] for m in chrome} & {"TabItem", "Edit", "ComboBox"} and min(k for k, m in d.shown.marks.items() if not m["web"]) > max(k for k, m in d.shown.marks.items() if m["web"]), [m["label"][:20] for m in chrome]); go("hide numbers", g)
    def grid():
        from eyes import Eyes, Reader
        g = other("canvas.html"); g.eyes = Eyes(Reader()); g.look(); print("      painted", [(r["role"], r["label"]) for r in g.painted.values()][:20])
        r = go("grid", g); check("grid", r["status"] == "done" and len(on_glass()) == 9, see(r)); look("grid", g); go("hide numbers", g)
        r = go("show numbers", g); check("numbers on a page that paints itself is the grid", bool(d.shown.grid) and len(on_glass()) == 9, see(r)); at = corner(g)

        def aim(b):                             # the squares he would say, until the middle of one is on it
            way, box = [], d.shown.grid[0]
            while not (b[0] + 3 < digits.middle(box)[0] < b[2] - 3 and b[1] + 3 < digits.middle(box)[1] < b[3] - 3):
                k = next(k for k in range(1, 10) if (c := digits.cell(box, k))[0] <= digits.middle(b)[0] < c[2] and c[1] <= digits.middle(b)[1] < c[3]); way.append(str(k)); box = digits.cell(box, k)
            return way
        def press(name, answer):
            go("grid", g); x, y, w, h = next(p["at"] for p in site.js("places()") if p["name"] == name); way = aim((*at(x, y), *at(x + w, y + h))); yes[0] = answer; ms = [go(k, g)["ms"] for k in way]; r = go("click", g); yes[0] = True; print("      ", name, way, ms, see(r, list(asked))); return r
        names = [p["name"] for p in site.js("places()")]; print("      ", names)
        r = press("Save draft", True); check("grid: a painted button", wait(lambda: not on_glass()) and site.js("S.drafts") == 1 and not d.shown, (site.js("S.drafts"), see(r)))
        r = press("Send", False); check("grid: Send asks, and a no presses nothing", len(asked) == 1 and site.js("S.sent") == 0, see(r, list(asked)))
        press("Maya Costa", True); check("grid: a painted row", site.js("S.tab") == "Maya Costa", site.js("S.tab"))
        n = len(site.js("S.clicks")); press(next(x for x in names if x.lower().startswith("star")), False); check("grid: a picture without words asks", len(asked) == 1 and len(site.js("S.clicks")) == n, asked)
        go("grid", g); go("5", g); box = d.shown.grid[-1]; go("back", g); check("grid: in, and back", len(d.shown.grid) == 1 and box != d.shown.grid[0]); go("555", g); r = go("555", g); check("grid: the last square shows its middle and gets no smaller", "smaller" in r["say"] and list(on_glass()) in (["+"], list(range(1, 10))), see(r, list(on_glass()))); go("hide numbers", g)
        g = site.show("numbers.html"); go("grid", g); at = corner(g); b = site.js("(r => [r.left, r.top, r.right, r.bottom])(e7.getBoundingClientRect())"); [go(k, g) for k in aim((*at(*b[:2]), *at(*b[2:])))]; r = go("click", g); check("grid: a control that can be read is pressed as one", site.js("did") == ["e7"], see(r, site.js("did")))
    try:
        for f in (names, scales, classic, fast, stale, grid) + ((slow,) if "slow" in only else ()):
            if not only or f.__name__ in only: f()
        print("all presses by number:", tally); check("no press on the wrong thing", tally["wrong"] == 0 and (tally["right"] >= .95 * sum(tally.values())), tally); check("no brain was asked", L.brain.saw is None)
        if logs: print("log", logs[:5])
    finally:
        for x in desks: x.close()
        d.close(); there(lambda: (stand.b.close(), stand.p.stop())); lab.lc.stop(); h.close()


if __name__ == "__main__":
    windows_too(set(sys.argv[2:])) if sys.argv[1:2] == ["window"] else (words_alone(), by_hand(), which_ones())
    print("all good" if not bad else f"{len(bad)} failed: {bad}"); os._exit(bool(bad))
