"""Editing text by voice: what the words mean, what they mean in a text, and what then stands in the box.

    python lab/retouch_test.py                                    no window: the rules, and a pretend box that counts its letters the way Windows does
    TERPPILOT_LAB=retouch python lab/aside.py lab/retouch_test.py boxes      practice boxes in a window and a page, on the hidden desktop
"""
from here import LAB, ROOT, SCRATCH
import os, sys, threading, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import retouch, dictate, undo
from retouch import State, plan, readings
from pc import Trouble
bad, n = [], 0


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


def state(text, **more):
    """"Hello [there] you" has a word marked, "Hello| you" a cursor; without either the cursor is at the end."""
    if "[" in text: a, b = text.index("["), text.index("]") - 1; return State(text.replace("[", "").replace("]", ""), a, b, **more)
    return State(text.replace("|", ""), text.index("|") if "|" in text else None, **more)


def shown(text, a, b): return text[:a] + ("|" if a == b else "[" + text[a:b] + "]") + text[b:]


def after(said, text, keep=False, home=None, dictating=False, **more):
    """What stands in the box then, with the marking. Or why not."""
    st = state(text, **more); step, why = retouch.first(readings(said, dictating), st)
    if not step: return f"no: {why}" if why else None
    p = plan(step, st, home, keep)
    return shown(st.text, p.a, p.b) if p.new is None else shown(st.text[:p.a] + p.new + st.text[p.b:], *p.then)


T = "Hello Sam. We meet on Tuesday at 3. Bring the invoice and the red folder."
MEANT = [       # said, the text before, the text after
    ("Select the last word.", T, T.replace("folder", "[folder]")), ("select the last three words", T, T.replace("the red folder", "[the red folder]")), ("select last couple of words", T, T.replace("red folder", "[red folder]")),
    ("Select the last sentence", T, "Hello Sam. We meet on Tuesday at 3. [Bring the invoice and the red folder.]"), ("select the last two sentences", T, "Hello Sam. [We meet on Tuesday at 3. Bring the invoice and the red folder.]"),
    ("select the first sentence", T, "[Hello Sam.] We meet on Tuesday at 3. Bring the invoice and the red folder."), ("select the second sentence", T, "Hello Sam. [We meet on Tuesday at 3.] Bring the invoice and the red folder."),
    ("select the sentence", T.replace("Tues", "Tu|es"), "Hello Sam. [We meet on Tuesday at 3.] Bring the invoice and the red folder."), ("select this word", "one tw|o three", "one [two] three"), ("select the next word", "one| two three", "one [two] three"), ("select the last word", "one tw|o three", "one [two] three"),
    ("select the paragraph", "One.\n\nTwo is\nhe|re.\n\nThree.", "One.\n\n[Two is\nhere.]\n\nThree."), ("select the paragraph", "One.\nTwo is |here.\nThree.", "One.\n[Two is here.]\nThree."), ("select the line", "One.\nTwo is |here.\nThree.", "One.\n[Two is here.]\nThree."),
    ("select the word invoice", T, T.replace("invoice", "[invoice]")), ("select the word the", T, T.replace("the red", "[the] red")), ("select the first word the", T, T.replace("the invoice", "[the] invoice")), ("select the second word the", T, T.replace("the red", "[the] red")),
    ("select the word hello", "Hello one. | Hello two.", "[Hello] one.  Hello two."), ("select the next word hello", "Hello one. | Hello two.", "Hello one.  [Hello] two."), ("Select from Tuesday to invoice.", T, T.replace("Tuesday at 3. Bring the invoice", "[Tuesday at 3. Bring the invoice]")),
    ("select from hello to goodbye", "Hello, hello and goodbye.", "Hello, [hello and goodbye]."), ("select from bring to the end", T, T.replace("Bring the invoice and the red folder.", "[Bring the invoice and the red folder.]")), ("select from the start to Sam", T, "[Hello Sam]. We meet on Tuesday at 3. Bring the invoice and the red folder."),
    ("select from here to the end of the line", "one |two\nthree", "one [two]\nthree"), ("select everything", "one two", "[one two]"), ("select the word email", "Your e-mail came.", "Your [e-mail] came."), ("select the word three", "at 3 today", "at [3] today"), ("select the name Anna", "Anna's lamp", "[Anna]'s lamp"), ("select the word it", "it's here", "no: There is no \"it\" in this text"),
    ("select the word twenty five", "all 25 of them", "all [25] of them"), ("select the last comma", "a, b, c", "a, b[,] c"), ("unselect", "one [two] three", "one two| three"), ("unselect", "one two", "no: Nothing is selected"),
    ("Delete the last word.", T, T.replace(" folder", "|")[:-1].replace("|", "") + ".|"), ("delete the last word", "I am very happy", "I am very|"), ("delete the word very", "I am very happy", "I am happy|"), ("delete the first word", "So we go", "we go|"), ("delete the last sentence", "One. Two here.", "One.|"), ("delete the last sentence", "One. Two.\n", "One.\n|"),
    ("delete the comma", "yes, we go", "yes we go|"), ("delete the line", "one\ntw|o\nthree", "one\n|three"), ("delete the last line", "one\ntwo", "one|"), ("delete the paragraph", "One.\n\nTw|o.\n\nThree.", "One.\n\n|Three."), ("delete that", "one [two] three", "one| three"), ("delete that", "one two", "no: Nothing is selected"), ("delete from b to d", "a b c d e", "a e|"),
    ("delete the last three characters", "abcdef", "abc|"), ("delete the word good", "It is good, really.", "It is, really.|"), ("remove the last two words", "one two three", "one|"),
    ("Replace Tuesday with Thursday.", T, T.replace("Tuesday", "Thursday") + "|"), ("please replace Tuesday with Thursday", "Tuesday. Tuesday.", "Tuesday. Thursday.|"), ("change the word red to blue", T, T.replace("red", "blue") + "|"), ("change Tuesday to Thursday", T, T.replace("Tuesday", "Thursday") + "|"), ("replace Tuesday with Thursday", "Friday.", "no: There is no \"Tuesday\" in this text"),
    ("replace hello with good morning", T, T.replace("Hello", "Good morning") + "|"), ("replace the word stop with wait", "PLEASE STOP NOW", "PLEASE WAIT NOW|"), ("replace USA with Canada", "in the USA now", "in the Canada now|"), ("replace the last word with table", "the red chair", "the red table|"), ("replace that with four", "at [3] pm", "at four| pm"), ("replace and with a comma", "red and blue", "red, blue|"),
    ("replace the full stop with a question mark", "Are you there.", "Are you there?|"), ("replace tea with milk with water with sugar", "tea with milk please", "water with sugar please|"), ("replace very with nothing", "I am very happy", "I am happy|"), ("replace the first word one with two", "one one", "two one|"), ("replace Sam with Will", T, T.replace("Sam", "Will") + "|"),
    ("capitalize Amsterdam", "in amsterdam now", "in Amsterdam now|"), ("Capitalize that.", "we go to new [york times] now", "we go to new York Times| now"), ("capitalize that", "in berlin", "in Berlin|"), ("capitalize the last sentence", "One!\ntwo is here.", "One!\nTwo is here.|"), ("all caps that", "it is [urgent] now", "it is URGENT| now"), ("make that all caps", "it is urgent", "it is URGENT|"), ("make the word urgent lower case", "it is URGENT", "it is urgent|"), ("lowercase that", "THIS IS", "THIS is|"), ("capitalize the word don't", "i don't", "i Don't|"),
    ("go to the end of the line", "one t|wo\nthree", "one two|\nthree"), ("Go to the start of the line", "one\ntwo", "one\n|two"), ("go to the end", "o|ne two", "one two|"), ("go to the start", "one two", "|one two"), ("go to the beginning of the document", "one two", "|one two"), ("go to the end", "one two", "no: The cursor is at the end already"), ("go to the end of the sentence", "On|e two. Three.", "One two.| Three."),
    ("move left three words", "one two three four", "one |two three four"), ("move the cursor left", "abc", "ab|c"), ("move right two words", "|one two three", "one two| three"), ("go back two sentences", "One. Two. Three.", "One. |Two. Three."), ("move left ten words", "one two", "|one two"), ("move right a word", "one", "no: The cursor is at the end already"),
    ("put the cursor after hello", T, T.replace("Hello", "Hello|")), ("Put the cursor before Tuesday.", T, T.replace("Tuesday", "|Tuesday")), ("put the cursor at the start", "one", "|one"), ("place the cursor in front of the last word", "one two", "one |two"),
    ("New line.", "one", "one\n|"), ("new paragraph", "one| two", "one\n\n| two"), ("insert please before send", "I will send it", "I will please send it|"), ("insert please before send", "Send it", "Please send it|"), ("insert please before Sam", "Sam knows", "Please Sam knows|"), ("insert very after is", "It is good", "It is very good|"), ("put a comma after hello", "Hello Sam", "Hello, Sam|"), ("insert a comma before but", "yes but no", "yes, but no|"),
    ("insert a new line before two", "one two", "one\ntwo|"), ("insert red before the last word", "the chair", "the red chair|"), ("insert before before after", "the after", "the before after|"),
]
SINGLE = [("new line", "one"), ("insert a new line before two", "one two"), ("replace one with new line", "one two")]
# These mean something else, or nothing certain
OTHER = """select inbox|delete invoice|delete the file|delete it now or later|select the second tab|click the last word|what is the last word|go to the top|go to the next page|move left|move the window left|move three files|scroll to the end|open the last document|select a date|insert a picture|insert a coin|
add milk to the list|put the lamp after the door|type hello|write a new line about it|the last word|last sentence|delete|select|replace|replace it|replace the battery|change the font to Arial|change my name to Sam|change this to that|make it shorter|make the window bigger|bold move|caps lock|
I want to delete the last word of it. Really.|the word invoice|go home|go back|go to the end of the street and turn left|undo that|don't delete the last word|did you delete the last word|should I select the last word|read the last sentence|select all emails|select all of them|new lines are good|new line for the metro|
delete the last message|delete the last email|select the last row|go to the start menu|go to the end credits|move left three tabs|move back two pages|jump to line five|capitalize on it now, said Tom. Good|she said replace it with love""".replace("\n", "").split("|")
# While he dictates these are words of his text, though the first ones have a meaning in a call
TYPED = ["Delete invoice.", "Change Tuesday to Thursday.", "All caps urgent.", "Bold invoice.", "New line.", "Select all.", "Delete everything.", "Replace Friday with Monday.", "Select the word banana.", "Put the cursor after lunch.", "Go to the end.", "Unselect.", "Capitalize Boston.", "Delete that.", "Insert coin before use.", "Add salt after the invoice.", "We should replace Tuesday with Thursday.", "He said delete the last word.", "Delete the last word he said."]
ORDERS = ["Delete the last word.", "Delete the last sentence.", "Replace Tuesday with Thursday.", "Please replace Tuesday with Thursday.", "Select the word invoice.", "Capitalize that.", "All caps that.", "Go to the start of the line.", "Move left three words.", "Put the cursor after hello.", "Insert please before bring.", "Bold that.", "Select from hello to Tuesday.", "Go to the start."]


def rules():
    for said, before, want in MEANT:
        got = after(said, before)
        check(f"{said} -- {before}", got, want)
    for said, text in SINGLE: check(f"one line only: {said}", after(said, text, many=False), "no: That box has only one line")
    for said in OTHER:
        steps = readings(said); check(f"left alone: {said}", [s for s in steps if s.get("sure")], [])
    for said in ("select inbox", "delete invoice", "delete the file", "scroll to the end", "click the last word", "go to the top", "the last word", "undo that", "make it shorter", "don't delete the last word", "did you delete the last word", "delete the last message", "move left", "read the last sentence", "go to the start menu"): check(f"no reading at all: {said}", readings(said), [])
    for said in TYPED: check(f"dictated, and typed: {said}", after(said, T, dictating=True) if after(said, T, dictating=True) is None or after(said, T, dictating=True)[:3] != "no:" else None, None)
    for said in ORDERS: check(f"dictated, and done: {said}", bool(retouch.first(readings(said, True), state(T))[0]))
    check("what was marked stays marked in a call", after("all caps that", "it is [urgent] now", keep=True), "it is [URGENT] now")
    check("and the cursor goes home while he dictates", (after("all caps that", "it is [urgent] now", home=16), after("replace that with fine", "it is [urgent] now", home=16), after("unselect", "it is [urgent] now", home=16)), ("it is URGENT now|", "it is fine now|", "it is urgent now|"))
    say = lambda said, text: plan(retouch.first(readings(said), state(text))[0], state(text)).said
    check("he hears which of several", say("select the word the", T), 'Selected "the", number 2 of 2'); check("he hears what came of it", [say(*x) for x in (("replace Tuesday with Thursday", T), ("delete the last word", "one two"), ("move left two words", "one two three"), ("go to the end of the line", "|one\ntwo"), ("insert a comma after one", "one two"), ("new line", "one"))],
        ['Replaced "Tuesday" with "Thursday"', 'Deleted "two"', 'The cursor is before "two"', "The cursor is at the end of the line", 'Put a comma after "one"', "New line"])
    check("a line that only goes on in the next one", (after("go to the end of the line", "one two| three four", line=(0, 14)), after("go to the start of the line", "one two three fo|ur", line=(14, 18)), after("delete the line", "one two thr|ee four", line=(8, 14))), ("one two three| four", "one two three |four", "one two| four"))
    check("in Word each line is a paragraph", after("select the paragraph", "One.\n\nTwo.\nThr|ee.", hard=True), "One.\n\nTwo.\n[Three.]")
    check("sentences", [text[a:b] for text in ("Dr. Smith came at 3.5 p.m. today. Did he? Yes!\nNo stop here\n- J. R. Tolkien wrote it... Really.",) for a, b in retouch.spans(text, "sentence")], ["Dr. Smith came at 3.5 p.m. today.", "Did he?", "Yes!", "No stop here", "- J. R. Tolkien wrote it...", "Really."])
    check("words", [text[a:b] for text in ("It's $4,500.50, e-mail ada@example.com (now) at 9:30!",) for a, b in retouch.spans(text, "word")], ["It's", "$4,500.50", "e-mail", "ada@example.com", "now", "at", "9:30"])
    f = lambda new, text: (lambda st: retouch.fitted(new, st.text[st.a:st.b], st, st.a, st.b, True))(state(text))
    check("a phrase said over what is marked", [f(*x) for x in (("Thursday.", "on [Tuesday] at 3"), ("The red one.", "I want [it] now"), ("We go.", "[They stay.]"), ("The red one.", "One. [It] is here"), ("Thursday.", "on [Tuesday]"), ("I think so.", "well [no] then"))], ["Thursday", "the red one", "We go.", "The red one", "Thursday", "I think so"])
    g = retouch.found_again
    check("a change is found again", (g("a b NEW c d", "a b ", "NEW", " c d"), g("x a b NEW c d", "a b ", "NEW", " c d"), g("a b OLD c d", "a b ", "NEW", " c d"), g("one two", "one", "", " two"), g("", "", "", ""), g("x", "", "", ""), g("one three", "one", "", " two")), (4, 6, None, 3, 0, None, None))
    long = "The lamp is broken. " * 1000; t = time.perf_counter(); after("replace the first word lamp with chair", long); after("select the paragraph", long); after("delete the last sentence", long); check("20,000 letters take no time", time.perf_counter() - t < 1.5)
    d = retouch.Amend(Fake()); q = lambda t, w: d.quick(t, w); w = Fake(hasty=True, at=dict(window_id=1))
    check("while he still speaks nothing is read, and an open end is waited for", (q("select the last word", w).get("more"), q("select the word invoice", w).get("more"), q("delete the last word", w).get("more"), q("bold it", w), q("click ok", w), q("delete the last word", None)), (True, True, True, None, None, None))
    check("a word he only describes is no word to look for", [retouch.readings(t) for t in ("select the word that fits best in this sentence", "delete the first word of the title in the email to Sam", "delete the last word of the second verse")], [[], [], []])
    check("but it is when he says just that", retouch.readings("select the word that")[0]["what"], ["words", "that", None])


# ---- a pretend box that counts like Windows ------------------------------------------
class Range:
    """A piece of a text of UI Automation. The raw text has its own line breaks, and a step over one is one step or two."""
    def __init__(r, box, a, b): r.box, r.at = box, [a, b]
    def Clone(r): return Range(r.box, *r.at)
    def Compare(r, other): return r.box is other.box and r.at == other.at
    def GetText(r, most): t = r.box.raw[slice(*r.at)]; return t if most < 0 else t[:most]
    def CompareEndpoints(r, end, other, its): return (r.at[end] > other.at[its]) - (r.at[end] < other.at[its])
    def put(r, end, i): r.at[end] = i; r.at[1 - end] = max(r.at[1 - end], i) if end == 0 else min(r.at[0], i)
    def MoveEndpointByRange(r, end, other, its): r.put(end, other.at[its])
    def MoveEndpointByUnit(r, end, unit, count):
        done, i, way, raw = 0, r.at[end], 1 if count > 0 else -1, r.box.raw
        while done < abs(count) and 0 <= i + way <= len(raw):
            i += way * (2 if r.box.whole and raw[min(i, i + 2 * way):max(i, i + 2 * way)] == "\r\n" else 1); done += 1
        r.put(end, i); return done * way
    def ExpandToEnclosingUnit(r, unit): raw, at = r.box.raw, r.at[0]; a = max(raw.rfind("\n", 0, at), raw.rfind("\r", 0, at)) + 1; b = next((i for i in range(at, len(raw)) if raw[i] in "\r\n"), len(raw)); r.at = [a, b]
    def Select(r): r.box.sel = [min(x, len(r.box.raw)) for x in r.at] if not r.box.deaf else r.box.sel
    def GetChildren(r): return Fake(Length=0)
    def GetEnclosingElement(r): return Fake(CurrentFrameworkId="Chrome")
    def GetAttributeValue(r, id): return 700 if r.box.bold and r.box.bold[0] <= r.at[0] and r.at[1] <= r.box.bold[1] else 400


class Pretend:
    """A page with one box."""
    tap, url, title, app, hasty, painted, blind, tabs, body = None, "https://example.com", "Letter", "chrome.exe", False, None, False, (), ()
    def __init__(p, text="", br="\n", whole=False):
        p.at, p.br, p.whole, p.deaf, p.bold, p.many, p.keys, p.raw = dict(window_id=1), br, whole, False, None, True, [], text.replace("\n", br); p.sel = [len(p.raw)] * 2; p.row = dict(id=1, role="Edit", label="Letter", el=p)
        p.rows = {1: p.row}
    text = property(lambda p: p.raw.replace("\r\n", "\n").replace("\r", "\n"))
    def read(p): return p
    def cursor(p): return p.row
    def lines(p, box): return p.many
    def quit(p): return False
    def aimed(p): pass
    def write(p, text, many, send=None, **kw):
        p.keys.append(text)
        if send: return send(text)
        p.over(text.replace("\n", p.br))
    def chars(p, text, direct, stay, between):
        for i, char in enumerate(text):
            (between if i else stay)()
            p.over(char)
    def over(p, raw): a, b = p.sel; p.raw = p.raw[:a] + raw + p.raw[b:]; p.sel = [a + len(raw)] * 2
    def key(p, k, stay=None):
        if stay: stay()
        p.keys.append(k); a, b = p.sel; p.sel = [a - (a == b and a > 0) * (2 if p.raw[a - 2:a] == "\r\n" else 1), b]; p.over("")
    def chord(p, k, stay=None):
        if stay: stay()
        if k == "shift+enter": return p.over(p.br)
        p.keys.append(k); p.bold = tuple(p.sel) if not p.bold else None
    # what the box says to UI Automation
    CurrentHasKeyboardFocus, CurrentName, CurrentAriaRole = True, "Letter", ""
    CurrentIsPassword = False
    def GetCurrentPattern(p, id): return p
    def QueryInterface(p, kind): return p
    def GetCurrentPropertyValue(p, id): return p.readonly
    readonly = False
    DocumentRange = property(lambda p: Range(p, 0, len(p.raw)))
    def GetSelection(p): return Fake(Length=1, GetElement=lambda i: Range(p, *p.sel))


def bench(page, risk=lambda step, w: None, yes=True):
    """The parts of the app around it."""
    import page as pages
    pages.client = lambda: Fake(CompareElements=lambda a, b: a is b); asked = []
    L = Fake(risk=risk, past=undo.Past(), check=lambda: None, halted=False, guest=None); L.past.begin()
    L.act = lambda step, w: w.chord(step["keys"])
    host = Fake(terppilot=L, desktop=Fake(current=lambda: page), hands=None, log=lambda *a, **k: print("      note:", k), asked=asked, approve=lambda what: (asked.append(what), yes)[1])
    return host, retouch.Amend(host)


def box():
    for br, whole in (("\n", False), ("\r\n", True), ("\r\n", False), ("\r", False)):
        name = f"{br!r}, {'one step' if whole else 'each sign a step'}"; p = Pretend("Dear Sam,\nwe meet on Tuesday.\n\nBring the lamp.\nAnna", br, whole); host, a = bench(p)
        def go(said): step = a.quick(said, p); a.serve(step, p); return a.outcome
        check(f"{name}: replace", (go("Replace Tuesday with Thursday."), p.text), ('Replaced "Tuesday" with "Thursday".', "Dear Sam,\nwe meet on Thursday.\n\nBring the lamp.\nAnna")); check(f"{name}: the cursor is where it was", p.sel, [len(p.raw)] * 2)
        go("select from meet to bring"); check(f"{name}: over lines", p.raw[slice(*p.sel)].replace("\r\n", "\n").replace("\r", "\n"), "meet on Thursday.\n\nBring"); go("unselect"); check(f"{name}: and back home", p.sel, [len(p.raw)] * 2)
        go("delete the last line"); check(f"{name}: delete", p.text, "Dear Sam,\nwe meet on Thursday.\n\nBring the lamp."); go("go to the start of the line"); check(f"{name}: start of the line", p.raw[p.sel[0]:], "Bring the lamp."); go("put the cursor after Sam"); go("new line"); check(f"{name}: new line", p.text, "Dear Sam\n,\nwe meet on Thursday.\n\nBring the lamp.")
        back = lambda: undo.take(Fake(past=host.terppilot.past, check=lambda: None, goal="undo that"), dict(do="undo", n=1)); jobs = host.terppilot.past
        for i, d in enumerate(jobs.done): d.job = i + 1
        check(f"{name}: undo that", (back(), p.text), ((True, "Put back your old text."), "Dear Sam,\nwe meet on Thursday.\n\nBring the lamp.")); back(); check(f"{name}: and the one before", p.text, "Dear Sam,\nwe meet on Thursday.\n\nBring the lamp.\nAnna"); back(); check(f"{name}: and the first", p.text, "Dear Sam,\nwe meet on Tuesday.\n\nBring the lamp.\nAnna")
    p = Pretend("we meet on Tuesday at 3"); host, a = bench(p); go = lambda said: (a.serve(a.quick(said, p), p), a.outcome)[1]
    go("select the word meet"); check("delete that takes what is marked", (go("delete that"), p.text), ('Deleted "meet".', "we on Tuesday at 3")); deed = host.terppilot.past.done[-1]
    p.raw += " sharp, please"; deed.back(); check("undo leaves what he wrote on", p.text, "we meet on Tuesday at 3 sharp, please")
    p.raw = "something else"; p.sel = [3, 3]
    try: deed.back(); check("changed since: left", False)
    except undo.Left as e: check("changed since: left", (str(e), p.text), ("The text is different since, so I left it.", "something else"))
    p = Pretend("one one one"); host, a = bench(p); go = lambda said: (a.serve(a.quick(said, p), p), a.outcome, p.sel)[1:]
    check("the second one", (go("select the word one"), go("the second one"), go("the previous one"), a.quick("the fifth one", p)["what"][2]), (('Selected "one", number 3 of 3.', [8, 11]), ('Selected "one", number 2 of 3.', [4, 7]), ('Selected "one", number 1 of 3.', [0, 3]), 5))
    a.last = None; check("and nothing when nothing was selected", a.quick("the second one", p), None)
    p = Pretend("make it bold here"); host, a = bench(p); go = lambda said: (a.serve(a.quick(said, p), p), a.outcome)[1]
    check("bold", (go("bold the word bold"), p.bold, go("bold the word bold")), ('"bold" is bold now.', (8, 12), '"bold" is bold already.')); host.terppilot.past.done[-1].back(); check("bold taken back", p.bold, None)
    p.app = "firefox.exe"
    try: go("bold the word bold"); check("not in Firefox, where it opens the bookmarks", False)
    except Trouble: check("not in Firefox, where it opens the bookmarks", p.keys.count("ctrl+b"), 2)
    # what asks, and where nothing is touched
    p = Pretend("total one"); host, a = bench(p, lambda step, w: "Type a formula" if step.get("text", "").startswith("=") else None, yes=False)
    import pilot
    try: a.serve(dict(do="retouch", act="replace", what=["words", "one", None], to="=IMAGE(A1)"), p); check("what is risky asks", False)
    except pilot.No: check("what is risky asks, and a no changes nothing", (host.asked, p.text, p.keys), (["Type a formula"], "total one", []))
    host.approve = lambda what: True; a.serve(dict(do="retouch", act="replace", what=["words", "one", None], to="=IMAGE(A1)"), p); check("and a yes does it", p.text, "total =IMAGE(A1)")
    def refuses(why, make, said="delete the last word", want=None):
        p = Pretend("one two"); host, a = bench(p); make(p, host); step = a.quick(said, p)
        try: step and a.serve(step, p); got = a.outcome
        except Trouble as e: got = str(e)
        check(why, (got, p.text, p.keys), (want, "one two", []))
    refuses("a password box", lambda p, h: p.row.update(is_password=True), want="Not into a password box"); refuses("a terminal", lambda p, h: setattr(h.terppilot, "risk", lambda s, w: "Run it"), want="Not into a terminal")
    refuses("a password box despite a stale public row", lambda p, h: setattr(p, "CurrentIsPassword", True), want="Not into a password box")
    shut, closed = dictate.privacy.names.shut, dictate.gaming.closed
    try:
        dictate.privacy.names.shut = lambda *a: True; refuses("a private window", lambda p, h: None, want="You want that one left alone"); dictate.privacy.names.shut = shut
        dictate.gaming.closed = lambda h: dictate.gaming.GAME; refuses("a game", lambda p, h: None, want="I never type in a game")
    finally: dictate.privacy.names.shut, dictate.gaming.closed = shut, closed
    refuses("a text that can only be read", lambda p, h: setattr(p, "readonly", True), want="That text can only be read"); refuses("a box that does not let it select", lambda p, h: setattr(p, "deaf", True), want="That box did not let me select it"); refuses("no box: words that need one are nobody's here", lambda p, h: setattr(p, "row", None), "replace one with two", "")
    refuses("reading a page: that is for the model", lambda p, h: setattr(p, "row", None), "highlight the first paragraph", ""); check("  and it is a sentence that a box would take", bool(readings("highlight the first paragraph")[0].get("sure")))
    refuses("words that are not there", lambda p, h: None, "replace three with four", ""); refuses("Google Docs has its own way", lambda p, h: setattr(p, "url", "https://docs.google.com/document/d/1"), want="")
    old = retouch.FAR, retouch.NEAR; retouch.FAR, retouch.NEAR = 300, 100
    try:
        p = Pretend("Start here. " + "The lamp is broken. " * 40 + "We meet on Tuesday."); host, a = bench(p); go = lambda said: (a.serve(a.quick(said, p), p), a.outcome)[1]; was = p.text
        go("replace Tuesday with Thursday"); check("a long text is read in part", (p.text.endswith("lamp is broken. We meet on Thursday."), p.sel), (True, [len(p.raw)] * 2)); host.terppilot.past.done[-1].back(); check("and changed back", (p.text, p.sel), (was, [len(p.raw)] * 2)); go("go to the start"); check("its start is the real one", p.sel, [0, 0]); go("go to the end"); check("and its end", p.sel, [len(p.raw)] * 2)
    finally: retouch.FAR, retouch.NEAR = old


def talk(p, **settings):
    """Dictation into that box, one phrase after the other."""
    host, _ = bench(p); pushed = []
    s = Fake(desktop=host.desktop, hands=None, terppilot=host.terppilot, host=host, push=lambda **m: pushed.append(m), log=lambda *a, **k: print("      note:", k), dictated=pushed.append, pending=None); host.system = Fake(clip=Fake(text=lambda t: pushed.append(dict(t="clip", text=t))))
    d = dictate.Dictation(s); d.watch = lambda: None; d.start(settings=settings); d.lines = lambda: [m["text"] for m in pushed if isinstance(m, dict) and m["t"] == "mode"]; return d


def dictating():
    p = Pretend(); d = talk(p)
    for t in ("Hello Sam.", "We meet on Tuesday.", "Replace Tuesday with Thursday."): d.add(t)
    check("in the middle of dictation", (p.text, d.lines()[-1]), ("Hello Sam. We meet on Thursday.", 'Replaced "Tuesday" with "Thursday"')); d.add("Bring the lamp."); check("and he goes on", p.text, "Hello Sam. We meet on Thursday. Bring the lamp.")
    d.add("Replace Monday with Friday."); check("no Monday there: it is text", p.text, "Hello Sam. We meet on Thursday. Bring the lamp. Replace Monday with Friday."); d.add("Delete the last sentence."); check("delete the last sentence", p.text, "Hello Sam. We meet on Thursday. Bring the lamp.")
    d.add("Undo that."); check("undo that", p.text, "Hello Sam. We meet on Thursday. Bring the lamp. Replace Monday with Friday."); d.add("Delete the last sentence."); d.add("Select the word lamp."); check("selected, and nothing of an order is typed over it", (p.raw[slice(*p.sel)], d.picked), ("lamp", True))
    d.show("Red cha"); check("half a phrase does not touch what is selected", p.raw[slice(*p.sel)], "lamp"); d.add("Red chair."); check("what he says then takes its place", (p.text, p.sel), ("Hello Sam. We meet on Thursday. Bring the Red chair.", [len(p.raw)] * 2)); d.add("Scratch that."); check("scratch that brings it back", p.text, "Hello Sam. We meet on Thursday. Bring the lamp.")
    d.add("Select the last word."); d.add("All caps that."); check("all caps that", (p.text, d.picked), ("Hello Sam. We meet on Thursday. Bring the LAMP.", False)); d.add("Select the first sentence."); d.add("Delete that."); check("delete that", p.text, "We meet on Thursday. Bring the LAMP.")
    d.add("Put the cursor after meet."); d.add("Again."); check("into the middle of a sentence: no full stop", p.text, "We meet Again on Thursday. Bring the LAMP."); d.add("Go to the end."); d.add("Bye."); check("go to the end", p.text, "We meet Again on Thursday. Bring the LAMP. Bye."); d.add("Go to the end."); check("there already: it is text", p.text, "We meet Again on Thursday. Bring the LAMP. Bye. Go to the end.")
    d.add("I'm done."); check("done ends it", d.on, False); check("in a call undo that finds it, too", undo.past(d.s.host).done[-1].said, "your old text")
    p = Pretend(); d = talk(p); d.add("We meet on Tuesday."); d.show("We meet on Tuesday. Replace Tuesday"); check("the first words of an order are seen for a moment", "Replace" in p.text); d.add("Replace Tuesday with Friday."); check("and gone when it is one", p.text, "We meet on Friday.")
    d.s.pending = object(); d.add("Replace Friday with Monday."); check("nothing is changed while a question is open", "We meet on Friday." in p.text); d.s.pending = None
    p = Pretend("hunter2"); p.row["is_password"] = True; d = talk(p); d.add("Delete the last word."); check("a password box is not touched", p.text, "hunter2")
    for said in TYPED[:-1]:
        if said in ("New line.", "Delete that.", "All caps urgent."): continue        # dictate.py has its own way with these
        p = Pretend(T); d = talk(p); d.add(said); check(f"typed: {said}", p.text.startswith(T) and said[:-1].casefold() in p.text[len(T):].casefold())
    p = Pretend(); p.GetSelection = None; d = talk(p); was, dictate.Box.untouched = dictate.Box.untouched, lambda b: True
    try:
        for t in ("We meet on Tuesday.", "Bring the lamp.", "Replace Tuesday with Thursday."): d.add(t)
        check("a box that cannot be read: what he dictated is changed all the same", p.text, "We meet on Thursday. Bring the lamp."); d.add("Undo that."); check("and back", p.text, "We meet on Tuesday. Bring the lamp."); d.add("Select the last word."); check("but nothing is selected there", (d.lines()[-1], p.text), (retouch.BLIND, "We meet on Tuesday. Bring the lamp."))
    finally: dictate.Box.untouched = was


# A letter, a manual and a chat: every line said by itself, and none of it is an order, though the words it names stand in the text
LETTER = """Dear Mrs. Jansen,|I have read the letter from the bank and the name of the company on it is wrong.|Please delete the last paragraph of the contract.|Select the best option.|We have a new line of products.|Go to the end of the street.|Spell check it.|Check the battery.|Replace the battery with a new one.|Listen for the beep.|
Insert the card after the beep.|Take out the letter.|Remove the letter.|Highlight the name of the company.|Could you delete the last paragraph?|Can you please remove the last line?|Would you select the first sentence?|Go to just before the street.|Move to the front.|Spell it out for me.|I cannot spell his name.|Spell the name right.|Spell out the terms from A to Z.|Spell out A to Z.|Write the letter to B.|
Delete the file.|Undo the damage.|Make the letter shorter.|Change the color to red.|Put the lamp before the window.|Delete all of it.|Remove the number of the old office.|Stop the car.|Go go go.|No, no, no.|Capitalize on it.|Insert coin.|Mark the word.|Mark my words.|Jump to the end of the line at the shop.|Take out the last line of the poem.|Delete Sam from the list.""".replace("\n", "").split("|")


class Halves(Pretend):
    """A box that counts an emoji as two signs, as Windows does."""
    def __init__(p, text): super().__init__(text); p.raw = p.split(p.raw); p.sel = [len(p.raw)] * 2
    split = staticmethod(lambda t: "".join(chr(int.from_bytes(t.encode("utf-16-le")[i:i + 2], "little")) for i in range(0, len(t.encode("utf-16-le")), 2)))
    whole_ = staticmethod(lambda t: t.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "surrogatepass"))
    text = property(lambda p: p.whole_(p.raw))
    def over(p, raw): super().over(p.split(raw))
    DocumentRange = property(lambda p: Half(p, 0, len(p.raw)))
    def GetSelection(p): return Fake(Length=1, GetElement=lambda i: Half(p, *p.sel))


class Half(Range):
    def Clone(r): return Half(r.box, *r.at)
    def GetText(r, most): return Halves.whole_(super().GetText(most))


def kept():
    """Nothing he dictates is swallowed, and nothing he wrote is lost."""
    import rewrite, words
    p = Pretend(); d = talk(p); flat = lambda t: "".join(words.clean(t))
    for said in LETTER: was = p.text; d.add(said); check(f"typed: {said}", flat(p.text), flat(was) + flat(said))
    def says(start, *said, page=Pretend):
        p = page(start); d = talk(p); out = []
        for t in said: d.add(t); out.append(p.text)
        return out, p, d
    check("the last sentence, twice, takes two", says("", "One here.", "Two here.", "Three here.", "Delete the last sentence.", "Delete the last sentence.", "Undo that.")[0][-3:], ["One here. Two here.", "One here.", "One here. Two here."])
    out, p, d = says("One two three.", "Select the word two.", "Um."); check("um does not take the place of what is selected", (out[-1], p.sel, d.picked), ("One two three.", [4, 7], True)); d.add("Tidy that up."); check("nor does another order", p.text, "One two three.")
    d.add("Replace the word chair with stool."); check("an order that cannot be done leaves what is selected alone", (p.text, p.sel, d.picked), ("One two three.", [4, 7], True))
    d.add("Undo that."); check("undo that only takes the selecting back", (p.text, p.sel[0] == p.sel[1], d.picked), ("One two three.", True, False)); d.add("Select the word two."); d.add("Delete the last sentence."); check("with a word selected the sentence is still the sentence", p.text, ""); d.add("Undo that."); check("and it comes back", p.text, "One two three.")
    check("after undo in the middle of a sentence", says("One two three.", "Put the cursor after one.", "Replace two with five.", "Undo that.", "Again.")[0][-1], "One Again two three.")
    faces = "\u05e9\u05dc\u05d5\u05dd \U0001f600 good \U0001f468\u200d\U0001f469\u200d\U0001f467 news.\n\u0645\u0631\u062d\u0628\u0627 lamp \U0001f389"; out, p, d = says(faces, "Replace good with fine.", "Undo that.", "Delete the last two characters.", "Undo that.", "Put the cursor before news.", "Very.", page=Halves)
    check("emoji and other scripts", out, [faces.replace("good", "fine"), faces, faces[:-2], faces, faces, faces.replace("news", "very news")]); p = Halves("a \U0001f600 b"); host, a = bench(p); place = retouch.Place(host); place.read(); place.mark(3, 3); check("never into the middle of an emoji", p.sel, [4, 4])
    p = Pretend(); p.GetSelection = None; d = talk(p); was, dictate.Box.untouched = dictate.Box.untouched, lambda b: True
    try:
        for t in ("My name is", "Spell T E R P.", "Delete the last word."): d.add(t)
        check("what was spelled is a word, too, in a box that cannot be read", p.text, "My name is"); d.add("Undo that."); check("and back", p.text, "My name is terp")
    finally: dictate.Box.untouched = was
    # more time to speak: the order about marked text waits for a long pause, and he may end it before that
    change, hear = rewrite.change, dictate.hear; dictate.hear = lambda model, sound: "Make it shorter."
    try:
        for how in ("done", "the key again"):
            p = Pretend("we meet on Tuesday at noon in the hall"); p.sel = [0, len(p.raw)]; d = talk(p); d.s.dictated = lambda *said: None; d.mark = Fake(text=p.text, same=lambda: True); asked = []; rewrite.change = lambda d, mark, text: asked.append(text) or ("Done", "")
            words.unhurried("longer"); d.raw = d.text = "Make it shorter."; d.add("I'm done.") if how == "done" else d.finish(); check(f"an order that waits, ended by {how}", (asked, p.text), (["Make it shorter."], "we meet on Tuesday at noon in the hall"))
        p = Pretend("we meet on Tuesday at noon in the hall"); p.sel = [0, len(p.raw)]; d = talk(p); d.s.dictated = lambda *said: None; d.mark, d.model = Fake(text=p.text, same=lambda: True), object(); asked = []
        for loud, frames in ((0, 40), (.3, 20), (0, 30), (.3, 3), (0, 250)): d.sound.put(dictate.np.full(frames * dictate.FRAME, loud, "float32"))           # the order, a pause, a click of the mouse, silence
        threading.Timer(4, lambda: setattr(d, "on", False)).start(); d.follow(); check("a click in the pause takes nothing from the order", (asked, p.text), (["Make it shorter."], "we meet on Tuesday at noon in the hall"))
    finally: words.unhurried("usual"); rewrite.change, dictate.hear = change, hear


def boxes():
    """The real thing: a window with a plain and a rich box, and a page."""
    import ctypes as c, functools, http.server, json, shutil
    from pathlib import Path
    import desk, lab_chrome as lc, native, page as pages
    from hands import Hands; from pilot import TerpPilot, Window
    h = Hands("amendlab"); L = TerpPilot(h, None, lambda *a: False); at = [None]
    host = Fake(terppilot=L, desktop=Fake(current=lambda: at[0](), front=None), hands=h, log=lambda *a, **k: print("      note:", k), approve=lambda *a: False); a = retouch.Amend(host); L.host = None; L.past.begin()
    def go(said):
        try: step = a.quick(said, at[0]()); step and a.serve(step, at[0]()); return a.outcome if step else "nobody"
        except Exception as e: return repr(e)
    def back():
        try: L.past.done[-1].back(); L.past.done.pop(); return ""
        except Exception as e: return repr(e)
    TEXT = "Dear Sam,\nwe meet on Tuesday.\n\nBring the lamp."
    def round_(name, value, marked):
        check(f"{name}: replace", (go("replace Tuesday with Thursday"), value()), ('Replaced "Tuesday" with "Thursday".', TEXT.replace("Tues", "Thurs"))); check(f"{name}: undo", (back(), value()), ("", TEXT))
        go("select the word lamp"); check(f"{name}: select", marked(), "lamp"); go("all caps that"); check(f"{name}: all caps", value(), TEXT.replace("lamp", "LAMP")); check(f"{name}: undo", (back(), value()), ("", TEXT)); go("go to the end")
        go("delete the last sentence"); check(f"{name}: delete", value().rstrip("\n"), TEXT[:-17]); check(f"{name}: undo", (back(), value()), ("", TEXT))
        go("go to the start of the line"); go("insert please before bring"); check(f"{name}: insert", value(), TEXT.replace("Bring", "Please bring")); back(); go("put the cursor after Sam"); go("new line"); check(f"{name}: new line", value(), TEXT.replace("Sam,", "Sam\n,")); check(f"{name}: undo", (back(), value()), ("", TEXT))
    try:
        k = desk.Desk("retouch", "pad.ps1"); x = next(x for x in h.call("list_windows")["data"]["windows"] if x["pid"] == k.pid and x["title"])
        def window(): made = Window(h, k.pid, x["window_id"]); made.app = "pad"; return made
        at[0] = window; hwnds = dict(zip(("plain", "rich", "one", "secret"), k.state()["handles"]))
        def text(name): b = c.create_unicode_buffer(4000); native.send(hwnds[name], 0xD, 4000, c.addressof(b)); return b.value.replace("\r\n", "\n").replace("\r", "\n")
        def marked(name): v = (c.c_uint * 2)(); native.send(hwnds[name], 0xB0, c.addressof(v), c.addressof(v) + 4); raw = text(name) if name == "rich" else text(name).replace("\n", "\r\n"); return raw[v[0]:v[1]]
        for name in ("plain", "rich"):
            Path(f"{k.path}.go").write_text(name); time.sleep(.3); b = c.create_unicode_buffer(TEXT.replace("\n", "\r\n")); native.send(hwnds[name], 0xC, 0, c.addressof(b)); native.send(hwnds[name], 0xB1, 9999, 9999); time.sleep(.1); round_(f"window, {name}", lambda: text(name), lambda: marked(name))
        Path(f"{k.path}.go").write_text("secret"); time.sleep(.3); b = c.create_unicode_buffer("hunter2 word"); native.send(hwnds["secret"], 0xC, 0, c.addressof(b)); check("window: a password", ("password" in go("delete the last word"), k.state()["secret"]), (True, "hunter2 word")); k.close()
        quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None)); web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=str(Path(__file__).parent)))
        threading.Thread(target=web.serve_forever, daemon=True).start(); pid, hwnd = lc.reuse(h, f"http://127.0.0.1:{web.server_port}/write.html"); time.sleep(1.5); tab = lc.Tab(next(p for p in lc.pages() if "write.html" in p["url"])["webSocketDebuggerUrl"])
        def window(): made = pages.Page(h, pid, hwnd); made.app = "chrome.exe"; return made
        at[0] = window; tab.js(f"(e=>{{e.focus();e.value={json.dumps(TEXT)};e.setSelectionRange(999,999)}})(document.getElementById('body'))"); time.sleep(.5)
        round_("page, textarea", lambda: tab.js("document.getElementById('body').value"), lambda: tab.js("(e=>e.value.slice(e.selectionStart,e.selectionEnd))(document.getElementById('body'))"))
        tab.js("(e=>{e.focus();e.textContent='we meet on Tuesday at noon';const s=getSelection();s.selectAllChildren(e);s.collapseToEnd()})(document.getElementById('rich'))"); time.sleep(.5); rich = lambda: tab.js("document.getElementById('rich').innerText").rstrip("\n").replace("\xa0", " ")
        go("replace Tuesday with Friday"); check("page, rich: replace", rich(), "we meet on Friday at noon"); check("page, rich: undo", (back(), rich()), ("", "we meet on Tuesday at noon")); said = go("bold the word Tuesday"); check("page, rich: bold", ("bold now" in said, tab.js("/<b>|<strong>|bold/.test(document.getElementById('rich').innerHTML)")), (True, True)); print("     ", said)
        tab.close()
    finally:
        lc.stop(); h.close(); "k" in locals() and k.p.poll() is None and k.close(); shutil.rmtree(lc.HOME, ignore_errors=True)


if __name__ == "__main__":
    if "boxes" in sys.argv: boxes()
    else: rules(); box(); dictating(); kept()
    print(f"{n - len(bad)} of {n}"); sys.stdout.flush(); os._exit(bool(bad))
