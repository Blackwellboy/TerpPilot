"""What the check before sending offers can be trusted, over thousands of made-up letters: every mistake points at exactly the words it names, also behind
emoji, letters built out of two signs, Arabic and Hebrew, Windows line ends and quoted lines; what it says is right, put in that place, leaves nothing to
find; what is not put right stays as it was and is found again. Then the line is drawn under the right one of several equal words, and goes when that
mistake is gone. No window, no model, no sound: the box he writes in is a made-up one that keeps its text in memory.

    python lab/redpendeep_test.py

redpen.py never writes into a letter itself, so putting right is done here, the way he would do it by hand. The letters come out of a fixed seed.
"""
from here import LAB, ROOT, SCRATCH
import datetime, json, random, re, sys, threading, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import redpen, slips, tongue
from slips import Letter, Slip, checks
bad, R, TODAY, HOME = [], random.Random(20261225), datetime.date(2026, 12, 23), tongue.code


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else str(more)[:600], flush=True)
    bad.append(what) if not ok else None


def every(what, cases, test):
    """test gives True, or what is wrong. Without any cases it proves nothing."""
    cases, wrong = list(cases), []
    for c in cases:
        try: got = test(c)
        except Exception as e: got = repr(e)
        if got is not True: wrong.append((c, got))
    check(f"{what} ({len(cases)})", cases and not wrong, f"{len(wrong)} wrong, such as {wrong[:2]}")


# ---- letters ------------------------------------------------------------------
# Lines without a mistake, in signs that take one place, two places in Windows' own counting, or two signs for one letter
QUIET = ["It rains \U0001f327\ufe0f and we stay in.", "\U0001f469\u200d\U0001f469\u200d\U0001f467 says hello \U0001f44b\U0001f3fd", "The cafe\u0301 opens late, Zoe\u0308 said.", "\u05e9\u05dc\u05d5\u05dd, \u05de\u05d4 \u05e9\u05dc\u05d5\u05de\u05da?",
         "\u0645\u0631\u062d\u0628\u0627 \u0628\u0643 \u200fok\u200f \u0634\u0643\u0631\u0627", "\u202bmixed \u05d0\u05d1\u05d2 text\u202c", "\u0130stanbul, STRASSE, Stra\u00dfe, \ufb01ne", "A\u00a0hard space\u202fhere.", "\u4f60\u597d\u3002", "See you there.", "",
         "\U00010400\U0001d11e is odd", "Tabs\there", "a\u0300\u0301\u0323 pile"]
# One mistake each: (before it, the wrong words, behind it, what stands there when it is put right, kind)
PLANT = [("I put ", "the the", " keys here.", "the", "twice"), ("Take it ", "with with", " you.", "with", "twice"), ("Dear ", "[Name]", ", hello.", "Sam", "blank"), ("Order ", "{{order.id}}", " is ready.", "77", "blank"),
         ("That is ", "3 x 120 = 380", " for us.", "3 x 120 = 360", "sum"), ("And ", "20% of 450 is 80", " euros.", "20% of 450 is 90", "sum"), ("Within ", "thirty (60)", " days.", "thirty (30)", "sum"),
         ("It opens on ", "Monday, March 2, 2027", ", at nine.", "Tuesday, March 2, 2027", "day"), ("Wir kommen am ", "Freitag, den 15.02.2027", ", um neun.", "Montag, den 15.02.2027", "day"), ("It ends on ", "31 April 2027", ".", "30 April 2027", "day")]


def make(some, end="\n", more=6):
    """A letter with these mistakes in it, each in a line of its own, and quiet lines around them."""
    rows = [p[0] + p[1] + p[2] for p in some] + R.choices(QUIET, k=R.randrange(1, more))
    R.shuffle(rows); return end.join(rows)


def box(L, s): return {"body": L.text, "subject": L.subject or "", "to": s.quote}[s.box]
def there(L, s): return box(L, s)[s.at:s.at + len(s.quote)] == s.quote
def short(found): return [(s.kind, s.quote, s.at, s.note) for s in found]
def put(text, s, right): return text[:s.at] + right + text[s.at + len(s.quote):]


every("one letter stays one letter for the search, whatever sign it is", [*range(0x3400), *range(0xa000, 0xac00), *range(0xf900, 0x12000), *range(0x1d000, 0x20000)], lambda c: len(slips.level(chr(c) + "\u00e9")) == 2)

LETTERS = [(some := R.sample(PLANT, R.randrange(0, 6)), make(some, R.choice(["\n", "\r\n", "\r", "\u2028", "\n\n", "\r\n\r\n"]))) for _ in range(400)]


def exactly(case):
    some, text = case; L = Letter(text); found = checks(L, TODAY)
    return sorted((s.kind, s.quote) for s in found) == sorted((p[4], p[1]) for p in some) and all(there(L, s) for s in found) and [s.rank for s in found] == sorted(s.rank for s in found) or short(found)
every("exactly the planted mistakes are found, each where it stands", LETTERS, exactly)


def mend(case):
    """Any of them put right, in any order, the others left alone: those left are found, and the rest of the letter has not moved a sign."""
    some, text = case; L = Letter(text); want, now, open_ = L.text, L.text, {p[1]: p[3] for p in some}
    for quote in R.sample(list(open_), R.randrange(len(open_) + 1)):
        s = next(x for x in checks(Letter(now), TODAY) if x.quote == quote)
        now, want = put(now, s, open_[quote]), want.replace(quote, open_.pop(quote))
        if now != want or {x.quote for x in checks(Letter(now), TODAY)} != set(open_): return quote, short(checks(Letter(now), TODAY))
    return True
every("some put right, some not: only those go, and no other sign changes", [c for c in LETTERS[:200] if c[0]], mend)


def ends(case):
    a = [short(checks(Letter(re.sub(r"\r\n|\r|\u2028|\n", e, case[1])), TODAY)) for e in ("\n", "\r\n", "\r", "\u2028")]; return a == a[:1] * 4 or a
every("the kind of line end makes no difference, not even to the places", LETTERS[:120], ends)


def looked(case):
    some, text = case; L = Letter(text, ["Tim Baker"], [], "the the plan"); was = dict(vars(L)); checks(L, TODAY); redpen.question(L, [], TODAY); redpen.answers(L, '{"quote":"the","right":"thee"}', []); return vars(L) == was or "changed"
every("looking changes nothing in the letter", LETTERS[:200], looked)


def quoted(case):
    """Mistakes in lines with > and in the mail below are somebody else's, and his own are still where they are."""
    some, text = case; mine, other = some[:len(some) // 2], some[len(some) // 2:]; rows = make(mine).split("\n")
    for p in other: rows.insert(R.randrange(len(rows) + 1), "> " + p[0] + p[1] + p[2])
    L = Letter("\n".join(rows) + "\nOn Monday, 1 June 2026 Tom wrote:\nI have the the keys"); found = checks(L, TODAY)
    return sorted(s.quote for s in found) == sorted(p[1] for p in mine) and all(there(L, s) and L.thread[s.at:s.at + len(s.quote)] == s.quote for s in found) or short(found)
every("what others wrote is not checked, and moves nothing", LETTERS[:300], quoted)

SAYS = {"the the": "The word the stands there twice.", "[Name]": "Name still has to be filled in.", "3 x 120 = 380": "The sum 3 x 120 makes 360, not 380.", "20% of 450 is 80": "The sum 20% of 450 makes 90, not 80.", "thirty (60)": "You wrote thirty, but the number says 60.",
        "Monday, March 2, 2027": "You wrote Monday, March 2, 2027, but that day is a Tuesday.", "31 April 2027": "The day 31 April 2027 does not exist."}
every("the sentence names what is wrong and what is right", [p for p in PLANT if p[1] in SAYS], lambda p: (lambda got: got == [SAYS[p[1]]] or got)([s.say for s in checks(Letter("Caf\u00e9 \U0001f600\r\n" + p[0] + p[1] + p[2]), TODAY)]))

# Anything at all, in pieces: nothing breaks, and each place is right
BITS = ["the ", "the the ", "Friday ", "12 May ", "2027", "tomorrow ", "(Monday)", "[name] ", "{{x}}", "3 x 4 = 13 ", "10% of 50 = 6 ", "twenty one (22) ", "Total 330\n", "Lamp 40\n", "Arm 120\n", "total: 5", "\n", "\r\n", "\r", "\u2028", "\ufeff", "\u200b", "\U0001f600",
        "\u200d", "\u0301", "\u0130", "\u00df", "\u05e9\u05dc ", "\u202e", "\u00a0", "\u202f", "> ", "Hi Tom,\n", "attached ", "is ", "1.200,50 \u20ac", "$", "%", "=", "+", "(", ")", "[", "]", "{", "}", "{}", "{0}", "0", "\u0663", "\u00b2", "\u00bd", "\u0967", ".", ",", "\0", "\ud83d", "\\", "2 + 2 = 5 "]
def rubble(text): L = Letter(text, ["Tim Baker <tim@example.com>"], [], text[:40]); return all(there(L, s) and s.quote in s.say or s.kind in ("file", "name", "blank", "sum", "twice", "subject") and there(L, s) for s in checks(L, TODAY)) and len(L.low) == len(L.text) or short(checks(L, TODAY))
every("rubble: nothing breaks and every place is right", ["".join(R.choices(BITS, k=R.randrange(1, 25))) for _ in range(1200)], rubble)

# ---- what it says is right, is right ---------------------------------------------
STYLE = {"1,234.50": (",", "."), "1.234,50": (".", ","), "1 234,50": ("\u00a0", ","), "1'234.50": ("'", "."), "1234.50": ("", ".")}
def money(cents, how): gap, dot = STYLE[how]; return f"{cents // 100:,}".replace(",", gap) + f"{dot}{cents % 100:02d}"


THINGS = ["Lamp", "Tisch", "Cafe\u0301", "Sto\u0142"]
def total(how):
    """A list whose total is wrong: with the offered one in its place it is a good list."""
    cur, items = R.choice(["$", " \u20ac", " EUR", ""]), [R.randrange(1000, 900000) for _ in range(R.randrange(2, 7))]; real = sum(items); off = real + R.choice([-1, 1]) * R.randrange(100, real // 2)
    amount = lambda c: "$" + money(c, how) if cur == "$" else money(c, how) + cur
    like = lambda t: t if off >= 100_000 else t.replace(STYLE[how][0], "")          # it writes the way the wrong one is written, and that one has no sign between thousands
    word = R.choice(["Total", "Summe", "Gesamtbetrag", "Totale", "Suma"]); L = Letter("Hello \U0001f600\r\n\r\n" + "\r\n".join(f"{R.choice(THINGS)}: {amount(c)}" for c in items) + f"\r\n{word}: {amount(off)}\r\n\r\nSam")
    found = checks(L, TODAY)
    if how == "1 234,50" and max(items + [off]) >= 100_000: return [(s.quote, s.note, there(L, s)) for s in found] == [(amount(off), "?", True)] or not found          # "3 160" can be two numbers: it offers none
    if [(s.kind, s.quote, s.note) for s in found] != [("sum", amount(off), "= " + like(amount(real)))] or not there(L, found[0]): return L.text, short(found)
    now = put(L.text, found[0], found[0].note[2:]); return now == L.text.replace(f"{word}: {amount(off)}", f"{word}: {like(amount(real))}") and checks(Letter(now), TODAY) == [] or now
every("a wrong total: the offered one, put in, makes the list right", [how for how in STYLE for _ in range(50)], total)


def reckoned(n):
    a, b, c = (R.randrange(2, 400) for _ in range(3)); left, real = R.choice([(f"{a} x {b}", a * b), (f"{a} + {b} + {c}", a + b + c), (f"{a} \u00d7 {b} + {c}", a * b + c), (f"{a} + {b} x {c}", a + b * c)]); off = real + R.randrange(1, 50)
    L = Letter(f"\U0001f600 cafe\u0301\r\nWe need {left} = {off} of them.\r\nSam"); found = checks(L, TODAY)
    if [(s.quote, slips.value(s.note)) for s in found] != [(f"{left} = {off}", real)]: return L.text, short(found)
    s = found[0]; now = put(L.text, s, s.quote[:-len(str(off))] + s.note[2:]); return checks(Letter(now), TODAY) == [] or now
every("a wrong sum: the offered result, put in, is accepted", range(300), reckoned)

FORM = dict(en="{w}, {d} {m} {y}", de="{w}, den {d}. {m} {y}", fr="le {w} {d} {m} {y}", es="el {w} {d} de {m} de {y}", pt="{w}, {d} de {m} de {y}", it="{w} {d} {m} {y}")
OPEN = dict(en="We will be there for you on ", de="Wir sind für dich und die anderen da: ", fr="Nous sommes là pour vous et les autres ", es="Estamos para los que vienen con el equipo ", pt="Estamos com voce para os que vem ", it="Siamo con il gruppo che viene per una cena ")


def weekday(code):
    day = TODAY + datetime.timedelta(R.randrange(-700, 700)); names = slips.DAYS[code].split(); real, wrong = names[day.weekday()], names[(day.weekday() + R.randrange(1, 7)) % 7]
    said = FORM[code].format(w=wrong, d=day.day, m=slips.MONTHS[code].split()[day.month - 1], y=day.year).removeprefix("le ").removeprefix("el "); L = Letter(f"\U0001f600\u0301\r\n{OPEN[code]}{said}.\r\nSam"); found = checks(L, TODAY)
    if [(s.quote, s.note.split(": ")[1]) for s in found] != [(said, real)] or not there(L, found[0]): return L.text, short(found)
    now = put(L.text, found[0], found[0].quote.replace(wrong, found[0].note.split(": ")[1])); return checks(Letter(now), TODAY) == [] or now
every("a wrong weekday in six languages: the offered one, put in, fits the date", [c for c in FORM for _ in range(50)], weekday)

# ---- the same sentence in every language, with his words in it letter by letter
ODD = ["{}", "{0}", "\\1", "\U0001f600", "\u05e9\u05dc\u05d5\u05dd", "cafe\u0301", "100%", ".*", "$&", "teh"]
def spoken(case):
    code, a, b = case; tongue.code = code
    try: return [x for x in (slips.say("You wrote {}, that should be {}.", a, b), slips.say("It says {} in one place and {} in another.", a, b), slips.say("The total says {}, but it adds up to {}.", a, b)) if a not in x or b not in x or code != "en" and x.startswith(("You ", "It ", "The "))] == [] or slips.say("You wrote {}, that should be {}.", a, b)
    finally: tongue.code = HOME
every("his words stand in the sentence as they are, in every language", [(c, a, b) for c in ["en", *tongue.ALL] for n in range(len(ODD)) for a, b in [(ODD[n], ODD[n - 3]), (ODD[n], ODD[n - 4])]], spoken)

# ---- what a model offers -----------------------------------------------------------
WRONG = {"recieve": "receive", "definately": "definitely", "teh": "the", "seperate": "separate", "Strase": "Stra\u00dfe", "cafe": "caf\u00e9", "\u05e9\u05dc\u05d5\u05d5\u05dd": "\u05e9\u05dc\u05d5\u05dd", "\u0645\u0631\u062d\u0628\u0628\u0627": "\u0645\u0631\u062d\u0628\u0627", "\u043f\u0440\u0435\u0432\u0435\u0442": "\u043f\u0440\u0438\u0432\u0435\u0442",
         "a lot off work": "a lot of work", "could of been": "could have been", "\U0001f600 thansk": "\U0001f600 thanks", "e.g. wiht": "e.g. with", "C++ progam": "C++ program", "(its) tail": "(it's) tale"}
PLAIN = [q for q in QUIET if "cafe" not in q]
J = lambda **d: json.dumps(d, ensure_ascii=R.random() < .5)


def words(n):
    some = R.sample(list(WRONG), R.randrange(1, 5)); rows = [f"x{w}x {R.choice(PLAIN[:3])} {w}, ok" for w in some] + R.choices(PLAIN, k=4); R.shuffle(rows); L = Letter("\r\n".join(rows)); got = redpen.answers(L, "Here:\n" + "\n".join(J(quote=w, right=WRONG[w]) for w in some), [])
    want = L.text
    for w in some: want = re.sub(rf"(?<= ){re.escape(w)}(?=, ok)", lambda m: WRONG[w], want)
    if [s.quote for s in got] != some or [s.note for s in got] != ["\u2192 " + WRONG[w] for w in some] or not all(there(L, s) for s in got): return some, short(got)
    now = L.text
    for s in sorted(got, key=lambda s: -s.at): now = put(now, s, s.note[2:])
    return now == want or now
every("all the model offers, put in at once, gives exactly the promised letter, and no longer word is touched", range(600), words)

T = Letter("Hi Tim,\r\nwe meet at\u00a03 pm. The demo is at 4 pm, not at  5 pm. The end.\r\nBring teh\r\nkeys. 3 x 4 = 13 is odd.", ["Tim"], [], "Demo at 6 pm, teh plan")
at = lambda q: (lambda p: p and (p[1], p[2], (T.text if p[1] == "body" else T.subject)[p[0]:p[0] + len(p[2])] == p[2]))(redpen.place(T, q))
check("other spaces in the letter are the same words, and are given back as they stand", [at("at 3 pm"), at("at 5  pm")] == [("body", "at\u00a03 pm", True), ("body", "at  5 pm", True)], [at("at 3 pm"), at("at 5  pm")])
check("words on two lines are not one place", at("teh keys") is None, at("teh keys"))
check("what only the subject says is found there", at("at 6 pm") == ("subject", "at 6 pm", True) and at("Demo") == ("subject", "Demo", True), at("at 6 pm"))
check("nothing is nowhere", [at(""), at("  "), at("dem"), at("emo"), at("(")] == [None] * 5)
A = lambda *d, had=(): redpen.answers(T, "\n".join(x if isinstance(x, str) else json.dumps(x) for x in d), list(had))
teh = dict(quote="teh", right="the")
for name, d in {"right is empty": dict(quote="teh", right=""), "no right at all": dict(quote="teh"), "right is null": dict(quote="teh", right=None), "only capitals": dict(quote="teh", right="TEH"), "only a full stop": dict(quote="teh", right="teh."), "another word": dict(quote="teh", right="lamp"), "a long story": dict(quote="teh", right="the " + "very " * 8),
                "over 80 letters": dict(quote="we " * 30, right="us"), "a contradiction with itself": dict(quote="4 pm", but="4 pm"), "a contradiction that is not there": dict(quote="4 pm", but="7 pm"), "a sum the program has done": dict(quote="4 = 13", right="4 = 12"), "a list": [1, 2], "numbers": dict(quote=99, right=98), "half": '{"quote":"teh","right":"th',
                "nested": '{"a":{"quote":"zzz","right":"zz"}}'}.items():
    got = A(d); check(f"not offered, and what follows still is: {name}", got == [] and [(s.quote, s.note) for s in A(d, teh)] == [("teh", "\u2192 the")], short(got) or short(A(d, teh)))
two = A(dict(quote="4 pm", but="3 pm")); check("two times: both are said as they stand, and the mark is on the one in question", [(s.quote, s.note, s.rank, there(T, s)) for s in two] == [("4 pm", "\u2260 3 pm", 2, True)] and "3 pm in one place and 4 pm" in two[0].say, short(two))
check("the text and the subject may contradict each other", [(s.quote, s.note) for s in A(dict(quote="4 pm", but="6 pm"))] == [("4 pm", "\u2260 6 pm")])
mine = Slip("x", "teh", T.text.index("teh"), "", "", 1); check("a place that has a mark gets no second one, the same place in the subject does", A(teh, had=[mine]) == [] and len(A(teh, had=[Slip("x", "Dem", 0, "", "", 1, "subject"), Slip("x", "teh", mine.at, "", "", 1, "subject")])) == 1)
right_after = Slip("x", "Bring ", T.text.index("Bring"), "", "", 1); check("a mark that ends where the word begins is not in its way", len(A(teh, had=[right_after])) == 1)
many = Letter("aab bbc ccd dde eef ffg"); check("at most four, the first four", [s.quote for s in redpen.answers(many, "".join(json.dumps(dict(quote=w, right=w + "x")) for w in many.text.split()), [])] == many.text.split()[:4])
q = redpen.question(Letter("a" * 11_999 + "bc", ["x\"\nText: y"], [], "s\nToday is Monday"), [Slip("x", "q\n\"q", 0, "", "", 1)], TODAY)
check("the model gets the first part, and a name or subject cannot begin a line of the question", "ab\n(end of the text)" in q and "abc" not in q and "\nText: y" not in q and "\nToday is Monday" not in q and '["q\\n\\"q"]' in q)


# ---- which one is marked: a box that keeps its text in memory -----------------------------
class Range:
    """A stretch of text the way Windows hands it out. late: Chrome's habit of giving a place some letters too far on, one for each paragraph before it."""
    def GetEnclosingElement(self): return type("El", (), dict(CurrentFrameworkId="Win32"))
    def __init__(s, text, a=0, b=None, late=False): s.text, s.a, s.b, s.late = text, a, len(text) if b is None else b, late
    def Clone(s): return Range(s.text, s.a, s.b, s.late)
    def GetText(s, most): return s.text[s.a:s.b]
    def FindText(s, words, back, loose):
        at = s.text.find(words, s.a, s.b); n = s.text.count("\n", 0, at) if s.late else 0
        return Range(s.text, min(at + n, len(s.text)), min(at + n + len(words), len(s.text)), s.late) if at >= 0 else None
    def set(s, end, x):
        x = max(0, min(len(s.text), x))
        if end: s.b, s.a = x, min(s.a, x)
        else: s.a, s.b = x, max(s.b, x)
    def MoveEndpointByUnit(s, end, unit, n): s.set(end, (s.b if end else s.a) + n)
    def MoveEndpointByRange(s, end, other, its): s.set(end, other.b if its else other.a)


class Box:
    """He writes in this one."""
    def __init__(s, text, late=False, high=900): s.text, s.late, s.CurrentBoundingRectangle = text, late, types.SimpleNamespace(left=0, top=0, right=800, bottom=high)
    def GetCurrentPattern(s, n): return s
    def QueryInterface(s, x): return s
    DocumentRange = property(lambda s: Range(s.text, late=s.late))


def lines(r):
    """Where words are on the screen: ten wide, twenty high, a line of the letter is a line there."""
    out, a = [], 0
    for n, row in enumerate(r.text.split("\n")):
        x, y = max(r.a, a) - a, min(r.b, a + len(row)) - a; a += len(row) + 1
        if x < y: out.append((10 * x, 20 * n, 10 * y, 20 * n + 20))
    return out
class Glue:
    def __init__(s, hwnd, rects, words=None, doc=None): s.first, s.words = rects, words
redpen.boxes, redpen.Glue, redpen.Draw = lines, Glue, types.SimpleNamespace(held=lambda hwnd, row, doc: Glue(hwnd, [row["at"]]))


def sheet(text, subject=None, late=False, high=900):
    s = redpen.Sheet.__new__(redpen.Sheet); s.hwnd, s.doc, s.to, s.cc = 1, None, dict(el=Box("", high=30), at=(0, 0, 800, 30)), None
    s.body, s.subject = dict(el=Box(text, late, high), at=(0, 0, 800, high)), subject and dict(el=Box(subject, high=30), at=(0, 0, 800, 30)); return s


def right_one(case):
    """The same words many times, also inside of longer ones and in what others wrote."""
    late, word = case; pieces = [f"a{word}b", word.upper(), f"> {word} {word}", f"{word} \U0001f600", f"cafe\u0301 {word}", "\u05e9\u05dc", "yes"]; raw = "\n".join(R.choice(pieces) for _ in range(R.randrange(3, 14))) + f"\n{word}."; L = Letter(raw); p = R.choice([m.start() for m in re.finditer(rf"\b{word}\b", L.text)])
    g = sheet(raw, late=late).glue(Slip("model", word, p, "", "", 5), L); return bool(g and (g.words.a, g.words.b) == (p, p + len(word))) or (raw, p, g and (g.words.a, g.words.b))
every("the line is under the one that is meant, not under the same letters elsewhere", [("", w) for w in ("teh", "recieve") for _ in range(250)], right_one)
raw = "\r\n".join(["Dear all,", "I put the the keys", "and the the lamp", "here, teh end"]); L = Letter(raw); g = sheet(raw).glue(Slip("twice", "the the", L.text.index("the the lamp"), "", "", 6), L)
check("Windows line ends in the box: still the second one", g and raw[g.words.a:].startswith("the the lamp"), g and g.words.a)
check("in the subject the box is ringed, not the words", (lambda g: g.words is None and g.first == [(0, 0, 800, 30)])(sheet(raw, "teh plan").glue(Slip("model", "teh", 0, "", "", 5, "subject"), Letter(raw, subject="teh plan"))))
far = "\n" * 80 + "teh end"; check("out of view there is no line, and none around the whole letter", sheet(far).glue(Slip("model", "teh", 80, "", "", 5), Letter(far)) is None)


def beside(n):
    """Notes stand behind the line, not on a word and not on each other, and not outside of the box."""
    raw = "\n".join("w" * R.randrange(0, 70) + " teh " + "w" * R.randrange(0, 12) for _ in range(6)); s, L, taken = sheet(raw), Letter(raw), []
    for m in re.finditer("teh", raw):
        g = s.glue(Slip("model", "teh", m.start(), "", "", 5), L); had = len(taken); d = s.beside(g, "\u2192 the", taken, 1)
        if bool(d) != (len(taken) > had) or d and abs(g.first[0][2] + d["far"] - taken[-1][0]) > .01: return raw, d, taken
    words_ = lines(Range(raw)); hit = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] + 4 < b[3] and b[1] + 4 < a[3]
    return not any(t[2] > 800 or any(hit(t, w) for w in words_ + taken[:n]) for n, t in enumerate(taken)) or (raw, taken)
every("a note covers no words and no other note", range(150), beside)


# ---- marks come and go ----------------------------------------------------------------
class Pen:
    """The part that draws, without a screen."""
    def __init__(s): s.lock, s.made, s.n = threading.RLock(), [], 0
    def screen(s, window): return dict(scale=1)
    def show(s, shapes, window, glue=None):
        for x in shapes: s.n += 1; s.made.append(dict(id=s.n, k=x["k"], raw=x))
    def drop(s, gone): ids = {m["id"] for m in gone}; s.made = [m for m in s.made if m["id"] not in ids]
    def on(s): return sorted(m["raw"]["on"] for m in s.made)


def pen(): d = Pen(); told = []; h = types.SimpleNamespace(addons=dict(draw=d), say=lambda t, **k: told.append(t), log=lambda *a, **k: None, private=lambda: None, s=types.SimpleNamespace(active=None), desktop=types.SimpleNamespace(front=1), live=True); return redpen.Redpen(h), d, told


def life(case):
    """One mistake after the other is put right while the marks are watched: each time that mark goes and no other. The clock is a made-up one."""
    some, _ = case; texts, raw = [], make(some); steps = R.sample(some, len(some)); now = raw
    for p in steps: now = now.replace(p[1], p[3]); texts.append(now)
    r, d, told = pen(); s, L = sheet(raw), Letter(raw); r.found, r.at, r.turn = redpen.checks(L), (1, CLOCK.now), 1; r.mark(s, L, r.found, None, True); seen = [d.on()]
    s.read = lambda: Letter(texts.pop(0)) if texts else Letter("")
    CLOCK.each = lambda: seen.append(d.on()); r.watch(s, 1); seen = seen[1:]; left = [p[1] for p in some]; want = [sorted(left)]
    for p in steps[:-1]: left.remove(p[1]); want.append(sorted(left))
    return seen == want and not d.made and not r.up or (raw, seen, want)


class Clock:
    now, each = 1000.0, staticmethod(lambda: None)
    def sleep(s, n): s.now += n; s.each()
    def monotonic(s): return s.now
    time = monotonic
CLOCK = redpen.time = Clock(); real_checks, redpen.checks = redpen.checks, lambda L, today=TODAY: checks(L, TODAY)
every("each mark goes when its own mistake is put right, and the others stay", [c for c in LETTERS if 1 <= len(c[0]) <= 5][:100], life)

raw = "Take teh keys.\nand seperate them.\nteh lamp"; r, d, told = pen(); L = Letter(raw); r.found = redpen.answers(L, J(quote="teh", right="the") + J(quote="seperate", right="separate"), []); r.at = 1, CLOCK.now; r.mark(sheet(raw), L, r.found, None, True)
check("what the model found is marked as well", d.on() == ["seperate", "teh"] and all(m["k"] == "underline" for m in d.made), d.made)
known = r.around(); check("for fixing, the words are handed over as data", [x["words"] for x in json.loads(known[known.index("["):])] == ["teh", "seperate"], known)
CLOCK.now += redpen.STAYS + 1; check("after a while they are not handed over any more", r.around() == "")
r.at = 1, CLOCK.now; r.host.desktop.front = 2; check("nor in another window", r.around() == "")
raw = "\n".join(f"wrod{x} is here" for x in "abcdefgh"); L = Letter(raw); some = [Slip("model", f"wrod{x}", raw.index(f"wrod{x}"), f"S{x}.", "?", 5) for x in "abcdefgh"]; r, d, told = pen(); r.mark(sheet(raw), L, some[:3], None, True); r.mark(sheet(raw), L, some, None, True)
check("no more than five marks, none twice, the first ones first", d.on() == [f"wrod{x}" for x in "abcde"], d.on())
check("three are said, the rest is counted", [r.sentences(some[:n]) for n in (0, 3, 4, 8)] == ["", "Sa. Sb. Sc.", "Sa. Sb. Sc. And one more.", "Sa. Sb. Sc. And 5 more."])
r.erase([some[1].key, "nobody"]); check("one taken away: only that one", d.on() == [f"wrod{x}" for x in "acde"] and len(r.up) == 4, d.on())
redpen.checks = real_checks

print(f"{len(bad)} failed: {bad}" if bad else "all good"); sys.exit(bool(bad))
