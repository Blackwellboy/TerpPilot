"""The test on what he reads: quiz.py. The article is made up here, the microphone and the voice are not used.

    python lab/quiz_test.py                                                 the words it takes, which covers it accepts, right and wrong answers, what comes back when. No window, no model
    TERPPILOT_LAB=quizme python lab/aside.py lab/quiz_test.py window           the article in a test Chrome on the hidden desktop: the real planner, covers and drawing page, a scripted brain
    TERPPILOT_LAB=quizreal python lab/aside.py lab/quiz_test.py claude         the same by the real model: which words it picks, and how it judges
    python lab/quiz_test.py judged                                          only how the real model judges
"""
from here import LAB, ROOT, SCRATCH
import datetime, http.server, json, re, shutil, statistics, sys, tempfile, threading, time, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import privacy, quiz, reflex, tongue
P, HERE, good = time.perf_counter, Path(quiz.__file__).parent, []


def check(name, do, most=None):
    t = P()
    try: got, why = do(), ""
    except Exception as e: got, why = False, repr(e)[:300]
    ms = 1000 * (P() - t); ok = got is True and (most is None or ms <= most); good.append(ok)
    print(f"{'ok  ' if ok else 'BAD '} {ms:6.0f} ms  {name} {why or ('' if ok else str(got)[:300])}", flush=True); return ok
def until(f, wait=5):
    end = P() + wait
    while not (x := f()) and P() < end: time.sleep(.01)
    return x


class Mind:
    """The quick model: answers what it is told to, a moment later."""
    real = None
    def __init__(s, text='{"none":true}', wait=.3): s.text, s.wait, s.asked, s.lock = text, wait, [], threading.Lock()
    def ask(s, text, on_text=None, picture=None):
        s.asked.append(text); time.sleep(s.wait)
        if s.text is None: raise RuntimeError("no model")
        return dict(final=s.text)
    def drop(s): s.text = '{"none":true}'
    def warm(s): pass
    def close(s): pass

class Planner:
    """The planner's brain. It is only asked where the words are not enough by themselves."""
    long, name, short, slow, asking, dropped = 10 ** 9, "writer", True, False, False, False
    def __init__(s): s.answers, s.asked = [], []
    def ask(s, text, on_text=None, picture=None): s.asked.append(text); out = s.answers.pop(0); on_text(out); return dict(text=out, final=out, first=0, total=1)
    def gone(s): return False
    def drop(s): return False
    def close(s): pass


TITLE = "How a leaf makes sugar"
TEXT = ["Every green leaf is a small factory that runs on light. Its work is called photosynthesis, and nearly all food on Earth begins with it.",
        "The green color comes from chlorophyll, a pigment that catches red and blue light and throws the green light back. It sits inside of tiny bodies called chloroplasts, and one cell can hold a hundred of them.",
        "On the underside of the leaf are small openings, the stomata. Through them the leaf takes in carbon dioxide from the air. Water comes from the other end: the roots pull it up, and it climbs through thin pipes named xylem.",
        "The work goes in two steps. First the light splits the water, and oxygen is set free as waste. This happens in the thylakoids, flat bags that are stacked like coins.",
        "The second step needs no light at all. In the Calvin cycle the leaf builds sugar out of the carbon dioxide, with an enzyme called rubisco that is the most common protein in the world.",
        "What the plant does not burn at once it stores as starch, mostly in its roots and seeds. In autumn many trees break their chlorophyll down before the leaves fall, and the yellow that was there all summer shows.",
        "A single large beech has about 200,000 leaves. On a sunny day they take in the carbon dioxide of two houses, and give back the oxygen that ten people breathe."]
PAGE = """<!doctype html><meta charset=utf-8><title>%s</title><style>body{margin:0;font:19px/1.7 Georgia,serif;background:#fbfaf6;color:#22231f}nav{font:14px "Segoe UI";padding:16px 40px;border-bottom:1px solid #ddd}nav a{margin-right:22px;color:#555}
main{max-width:720px;margin:36px auto 1500px}h1{font-size:40px;line-height:1.15}</style><nav><a href=#>Home</a><a href=#>Biology of chlorophyll and starch</a><a href=#>About us</a></nav><main><h1>%s</h1>%s</main>""" % (TITLE, TITLE, "".join(f"<p>{p}</p>" for p in TEXT))
MANY = "<!doctype html><meta charset=utf-8><title>Many</title><main>" + "".join(f"<p>Line {n} <a href=#>x</a>.</p>" for n in range(90)) + "<p>First a <a href=#>mitral valve</a>, then the mitral two, and our mitral three.</p></main>"      # Chrome is a letter off for each paragraph, and has no rectangle for some words that begin with a link
def PDF(): from reader_pages import pdf; import textwrap; return pdf([[x for p in TEXT for x in [*textwrap.wrap(p, 80), ""]]])
ROWS = quiz.lines("Home\nBiology of chlorophyll and starch\n" + "\n".join(TEXT))
#        word, also, tip
WORDS = [("chlorophyll", [], "the pigment that catches the light"), ("chloroplasts", [], "tiny bodies inside of the cell"), ("stomata", ["pores"], "small openings under the leaf"), ("carbon dioxide", ["CO2"], "the gas a leaf takes in"),
         ("xylem", [], "thin pipes for water"), ("oxygen", [], "the gas that is set free"), ("thylakoids", [], "flat bags, stacked like coins"), ("rubisco", [], "the enzyme that builds the sugar"), ("starch", [], "how sugar is stored"), ("200,000", ["200000"], "the leaves of one tree")]
line = lambda word, also=(), tip="", n=None: json.dumps(dict(n=n or next(i for i, (_, s) in enumerate(ROWS, 1) if re.search(rf"\b{re.escape(word)}\b", s)), word=word, also=list(also), tip=tip))
LIST = "\n".join(line(*x) for x in WORDS)
#        what he says to each, and whether that is right
SAID = [("Chlorophyll.", True), ("I think it's chloroplast", True), ("the pores", True), ("C O 2", True), ("phloem", False), ("oxygen", True), ("thigh lakoids", True), ("a hint", None), ("rubisco", True), ("fat", False), ("two hundred thousand", True)]


class Host:
    """As much of the host as the rules need."""
    s = types.SimpleNamespace(speaking=False, playing=0, active=None, pending=None, ears=types.SimpleNamespace(talking=False)); live = True; engaged = False; shown = 0
    def __init__(h, data): h.data, h.addons, h.said, h.notes, h.mind = Path(data), {}, [], [], Mind(LIST, 0); h.desktop = types.SimpleNamespace(front=None, current=lambda: None); h.asked = ""; h.terppilot = types.SimpleNamespace(open=False)
    def quote(h, text, secret=False, *, before=None):
        if before and before() is False:
            return False
        h.said.append(text)
    def private(h): pass
    def push(h, **m): h.notes.append(m)
    def log(h, *a, **k): pass
    def brain(h, kind): return h.mind


def plain():
    def q(t): h = Host("."); h.asked = t; return quiz.Quiz(h).quick(reflex.plain(t), object())
    for text, act in {"Quiz me": "", "Test me on this page": "", "Cover the important words and test me": "", "Can you quiz me on this article please": "", "Give me a quick quiz on this": "", "Give me a short test": "", "Ask me questions about this page": "", "Hide the key terms and quiz me on them": "", "Test me again": "",
                      "Cover the key words": "cover", "Hide the important names on this page": "cover", "Test me on what I missed": "missed", "Quiz me on yesterday's words": "missed", "Go over my mistakes": "missed"}.items():
        check(f"{text} -> {act or 'a test'}", lambda: (q(text) or {}).get("act", "") == act and bool(q(text)) or q(text))
    for text in ("Test this", "Test the button", "Quiz me about Roman history", "Cover the window", "Hide this window", "Hide the taskbar", "Hide the names", "Hide all the names on this page", "Start a test", "Make a test", "Ask me tomorrow", "Test me on Ohm's law", "Repeat that", "Show me the important words", "I don't know", "a hint"):
        check(f"{text} -> not ours", lambda: q(text) is None or q(text))
    check("it may go on: not begun while he takes a breath", lambda: q("Test me")["more"] and q("Cover the key words")["more"] and not q("Test me on this page").get("more"))
    src = (HERE / "quiz.py").read_text("utf-8"); said = set(re.findall(r'say\("([^"]+)"', src))
    for c in tongue.ALL: check(f"every sentence is there in {c}", lambda: len(said) > 11 and [x for x in said if x not in tongue.ALL[c]["says"]] == [])
    check("the settings, the voice and the small models know it", lambda: all("quiz" in x for x in (__import__("choices").PARTS, __import__("voice").CAN, __import__("small").LINES)))

    # ---- the text
    check("no menu, no heading, and every sentence where it stands", lambda: len(ROWS) == sum(len(re.findall(r"[.](?= |$)", p)) for p in TEXT) or [r[1] for r in ROWS])
    check("the text starts at what shows, and goes back where little is left", lambda: quiz.part(ROWS, ["First the light splits the water, and oxygen is set free as waste."])[-1] == ROWS[-1] and quiz.part([(n, "x" * 100) for n in range(200)], ["y"]).__len__() == 60)
    check("a long sentence is cut to what stands around the gap", lambda: len(quiz.gapped("a " * 60 + "word " + "b " * 60, quiz.rule("word")).split()) == 32)

    wiki = quiz.lines("Plants release oxygen as a byproduct of water splitting.[1][note 2] The plants store it as sugar in all of their cells.[a]\nJump to content\nWho said that in the year 1905 (or later)?")
    check("sentences that end with a reference count, and stand apart", lambda: [r[1] for r in wiki] == ["Plants release oxygen as a byproduct of water splitting.", "The plants store it as sugar in all of their cells.[a]", "Who said that in the year 1905 (or later)?"] or wiki)
    check("references are not read out, a gap in brackets stays", lambda: quiz.gapped("It is stored [note 1] as sugar [2] or [starch] there.", quiz.rule("starch")) == "It is stored as sugar or [____] there." or quiz.gapped("It is stored [note 1] as sugar [2] or [starch] there.", quiz.rule("starch")))

    # ---- what a model may name. Without covers here, the words only
    with tempfile.TemporaryDirectory() as tmp:
        def take(*rows, title=TITLE):
            z = quiz.Quiz(Host(tmp)); t = quiz.Test(None, False, False); t.title, t.text = title, "\n".join(TEXT)
            for r in rows: z.add(t, ROWS, r)
            return t.items
        check("ten good ones are ten", lambda: [i.word for i in take(*LIST.split("\n"))] == [x[0] for x in WORDS])
        # Use a word actually in sentence 1. A wrong word would hide an invalid index.
        for n in (0, -1, "0", True, False, 1.5):
            bad = json.dumps(dict(n=n, word="factory"))
            check(f"invalid sentence number {n!r} cannot select sentence one", lambda: not take(bad))
        for n in (1, "1"):
            check(f"first sentence {n!r} is valid", lambda: [i.word for i in take(json.dumps(dict(n=n, word="factory")))] == ["factory"])
        huge = '{"n":1e400,"word":"factory"}'
        check("out-of-range JSON exponent is skipped", lambda: not take(huge))
        check("a malformed index does not lose the next word", lambda: [i.word for i in take(huge, line("starch"))] == ["starch"])
        for name, row in {"a word that is not there": line("chlorophyll", n=1), "half a word": json.dumps(dict(n=3, word="chloro")), "a word of the title": json.dumps(dict(n=2, word="leaf")), "an everyday word": json.dumps(dict(n=1, word="a")),
                          "no such sentence": json.dumps(dict(n=99, word="starch")), "sentence zero": json.dumps(dict(n=0, word="starch")), "no JSON": "Sure! Here are the words:", "not even words": '{"n":"x","word":["a"]}', "a list": "[1,2]", "a number": "7", "empty": ""}.items():
            check(f"dropped: {name}", lambda: take(row) == [] or [i.word for i in take(row)])
        check("not twice, and not a word inside of another", lambda: [i.word for i in take(line("carbon dioxide"), line("carbon dioxide"), json.dumps(dict(n=next(n for n, r in enumerate(ROWS, 1) if "carbon" in r[1]), word="carbon")))] == ["carbon dioxide"])
        rows = quiz.lines("It was sold to 1,200,000 people in 1914 by an artist, and art in 19 towns followed it there."); R = lambda w, *a: [m[0] for m in quiz.rule(w).finditer(rows[0][1])]
        check("a number is not found in a longer one, a word not taken for a longer one", lambda: R("200,000") == [] and R("19") == ["19"] and R("1914") == ["1914"] or (R("200,000"), R("19")))
        check("a tip that gives the word away is no tip", lambda: take(line("starch", (), "the plant's starch"))[0].tip == "")

        # ---- right or wrong
        some = take(*LIST.split("\n")); by = {i.word: i for i in some}
        for word, said, want in [("chlorophyll", "Chlorophyll.", True), ("chlorophyll", "chloro fill", None), ("chlorophyll", "it's the chlorophyll I think", True), ("chlorophyll", "that would be chlorophyll then", True), ("chloroplasts", "chloroplast", True), ("stomata", "pores", True), ("carbon dioxide", "C O 2", True),
                                 ("carbon dioxide", "CO2", True), ("carbon dioxide", "carbon", None), ("chlorophyll", "chloroplasts", False), ("starch", "oxygen", False), ("200,000", "two hundred thousand", True), ("200,000", "200,000", True), ("200,000", "300,000", False), ("200,000", "twenty thousand", False),
                                 ("oxygen", "not oxygen", None), ("oxygen", "oxygen or nitrogen", None), ("xylem", "phloem", None), ("starch", "yes", None)]:
            check(f"{word}: {said!r} is {dict([(True, 'right'), (False, 'wrong'), (None, 'for the model')])[want]}", lambda: quiz.same(by[word], said, some) is want or (quiz.same(by[word], said, some),), 50)
        I = lambda w: quiz.Item(w, "x " + quiz.GAP)
        for a, b in (("mitosis", "meiosis"), ("cathode", "anode"), ("nephron", "neuron"), ("hypertension", "hypotension"), ("endothermic", "exothermic"), ("1914", "1918"), ("afferent", "efferent"), ("immigration", "emigration"), ("macrophage", "microphage"), ("sulfate", "sulfite"), ("glucose", "glycose")): check(f"{b} is never taken for {a} by its sound", lambda: quiz.same(I(a), b) is not True)

        for a, b in (("3.5", "thirty five"), ("35", "three point five"), ("12", "twelve point five")): check(f"a decimal is not a whole number: {a} and {b}", lambda: quiz.same(I(a), b) is not True)
        for a, b in (("3.05", "three point five"), ("3.5", "3.05"), ("12.34", "1234"), ("1234", "twelve point thirty four")):
            check(f"the point and the zeros matter: {a} and {b}", lambda: quiz.same(I(a), b) is not True)
        for a, b in (("3.05", "three point zero five"), ("12.34", "twelve point thirty four"), ("3.005", "three point zero zero five"), ("1.200.000", "1200000"), ("3,05", "3.05")):
            check(f"{a} is {b}", lambda: quiz.same(I(a), b) is True or (quiz.bare(a), quiz.bare(b)))
        for a, b in (("200,000", "200 thousand"), ("1914", "nineteen fourteen"), ("1914", "nineteen hundred and fourteen"), ("2001", "two thousand and one"), ("a hundred", "one hundred"), ("3.5", "three point five"), ("25%", "twenty five"), ("Bismarck", "bis mark")): check(f"{a} is {b}", lambda: quiz.same(I(a), b) is True or (quiz.bare(a), quiz.bare(b)))

        # ---- what he says while a question is open, and what becomes of it in the real call
        z = quiz.Quiz(h := Host(tmp)); t = z.test = quiz.Test(None, True, False); t.items = some; t.now, t.put = by["carbon dioxide"], time.monotonic(); on = lambda said: z.quick(reflex.plain(reflex.gist(said)), None) or {}
        t.now, h.asked = I("12.34"), "12.34"
        check("the answer reaches the test with the decimal point", lambda: on(h.asked).get("said") == "12.34")
        check("no point borrowed from a previous answer", lambda: on("1234").get("said") != "12.34")
        t.now, h.asked = by["carbon dioxide"], ""
        check("half of the answer: he may go on. All of it, or something else: at once", lambda: on("carbon")["more"] and not on("carbon dioxide").get("more") and not on("It's nitrogen.")["more"])
        check("only the way to an answer is none", lambda: [on(x).get("act") for x in ("um", "I think it's", "It's the", "maybe")] == ["wait"] * 4 or [on(x) for x in ("um", "I think it's", "It's the", "maybe")])
        check("a stop, a yes and a request are no answers", lambda: [x for x in ("okay", "yes", "yes please", "no", "send it", "delete it", "close this tab", "open Discord", "scroll down") if on(x).get("act") == "say"] == [])
        t.put -= quiz.LEFT - 60; check("fourteen minutes without a word: the test is still on", lambda: z.busy() and z.open() is t and "tested" in z.around() and on("the answer is carbon dioxide").get("act") == "say")
        t.put -= 120; check("a quarter of an hour: one without covers is over by itself, and what he types is his again", lambda: not z.busy() and [x for x in ("next", "show me", "what", "again", "carbon dioxide") if on(x)] == [] and z.around() == "" and z.test is None)
        z.test = t; t.covers = True; check("one with covers stays: they are still there to see", lambda: z.busy() and z.open() is t); t.covers, t.put = False, 0.0; check("and one that has not asked anything yet", lambda: z.busy() and z.open() is t); t.put = time.monotonic()
        check("not heard, and forgotten", lambda: [on(x)["act"] for x in ("Huh?", "What?", "Sorry, what?", "No idea.", "I forgot.", "I can't remember", "not sure")] == ["again"] * 3 + ["show"] * 4)
        h.terppilot.open = True; check("the planner has asked something since: that gets the answer, and the test only the right word", lambda: on("Kim Osei") == {} and on("okay") == {} and on("carbon dioxide")["act"] == "say"); h.terppilot.open = False
        import app, host as hosts, queue
        def call(said, test=True):
            """The real end of a turn, three seconds after the last thing was done."""
            s = app.Session.__new__(app.Session); H = s.host = hosts.Host.__new__(hosts.Host); H.__dict__.update(s=s, desktop=h.desktop, addons=dict(quiz=z), seen={}, asked="", log=lambda *a, **k: None); z.test = t if test else None; s.lane, s.jobs, s.pushed = threading.RLock(), queue.Queue(), []
            s.terppilot, s.ears = types.SimpleNamespace(halted=False, open=False), types.SimpleNamespace(talking=False, level=1); s.push = lambda **m: s.pushed.append(m); s.log = lambda *a, **k: None; s.state, s.epoch, s.pending, s.active, s.head, s.going, s.near, s.recent, s.answered = "live", 1, None, None, None, None, 0, [], 0.0
            s.onset = 0.0
            s.outcome, s.piece = (time.time() - 3, "Quiz me", "", 0), (said, 1.0); s.turn_over(said, 1.0, 1); return s.jobs.qsize()
        check("\"It's phloem.\" right after the question is an answer, and without a test a remark", lambda: (call("It's phloem."), call("It's phloem.", False)) == (1, 0) or (call("It's phloem."), call("It's phloem.", False)))
        def moded(said, left=50):
            """The real moded(), a while after the question: is it dealt with there, how does the call listen now, and has his time begun anew?"""
            s = app.Session.__new__(app.Session); h.quiz, z.test, t.put = z, t, time.monotonic() - left; s.set_mode = lambda to, *a: s.__dict__.update(mode=to)
            s.__dict__.update(mode="", active=None, pending=None, host=h, terppilot=types.SimpleNamespace(roll=types.SimpleNamespace(on=False)), silent_now=lambda _: False); return s.moded(said, "here"), s.mode, time.monotonic() - t.put < 5
        t.now = by["chlorophyll"]; late = quiz.WAITS + 1
        for x in ("Give me a second", "One second.", "Hold on.", "Hold on a second", "Just a minute", "Hold on, let me think", "Wait, hold on, I know this one"): check(f"{x} -> he thinks, and is still heard", lambda: moded(x) == (True, "", True) and on(x).get("act") == "wait" or (moded(x), on(x)))
        for x in ("Be right back.", "Hold on, somebody is at the door", "Stop listening for a minute"): check(f"{x} -> on hold", lambda: moded(x) == (True, "hold", False) and on(x).get("act") != "say" or (moded(x), on(x)))
        check("\"hold on, I think it's chlorophyll\" is an answer, a wrong one as well", lambda: [(moded(x), on(x).get("act")) for x in ("Hold on a second, I think it's chlorophyll", "Hold on, I think it's phloem")] == [((False, "", False), "say")] * 2)
        check("the question is long ago, or there is none: on hold", lambda: moded("Give me a second", late) == (True, "hold", False) and (setattr(t, "asks", False), moded("Give me a second"), setattr(t, "asks", True))[1] == (True, "hold", False)); t.put = time.monotonic()
        check("about the test, and no answer", lambda: [on(x).get("act") for x in ("Let me think for a second", "It's on the tip of my tongue", "I can't think of it", "One more time")] == ["wait", "wait", "show", "again"])
        t.now = quiz.Item("minute", "It takes a ____."); check("the word itself is the answer", lambda: on("a minute").get("act") == "say"); t.now = by["chlorophyll"]
        for c in [c for c in tongue.ALL if c in (sys.argv[1:] or {*tongue.ALL} - tongue.FILES)]:          # the five in languages.toml, or those that are named: all of them take minutes. lab/check.py names them
            tongue.use(c); lost = [(act, x, got) for act, ways in tongue.ALL[c].get("quiz", {}).items() for way in ways for x in tongue.spread(way) if (h.__setattr__("asked", tongue.en(x)), got := on(h.asked).get("act"))[1] != act]
            check(f"{c}: what he says about the test is no answer", lambda: set(tongue.ALL[c].get("quiz", ())) == {act for act, _ in quiz.IN} and not lost or lost[:5])
            check(f"{c}: a moment to think", lambda: moded(dict(es="Un momento", de="Moment", fr="Un instant", pt="Um momento", it="Un attimo").get(c, "One second")) == (True, "", True)); h.asked = ""
        tongue.use("de"); check("Nochmal, Noch mal, Warte: they reach the test through the end of a turn", lambda: [call(x) for x in ("Nochmal", "Noch mal", "N\u00e4chste Frage", "Warte", "Beende den Test")] == [1] * 5); tongue.use("en"); h.asked = ""
        z.test = None

        def covered(front):
            z = quiz.Quiz(Host(tmp)); t = z.test = quiz.Test(types.SimpleNamespace(at=dict(window_id=1)), False); t.items = [quiz.Item("starch", "A ____ B")]
            z.begin = lambda w, asks: (w.at["window_id"], asks)
            return z.serve(dict(do="quiz"), types.SimpleNamespace(at=dict(window_id=front))) or t.asks
        check("quiz me on this page uses the covers here, never those in another window", lambda: (covered(1), covered(2)) == (True, (2, True)))

        def moved():
            z = quiz.Quiz(Host(tmp)); z.host.desktop.front = 2
            here, there = (types.SimpleNamespace(at=dict(window_id=n)) for n in (1, 2))
            t = z.test = quiz.Test(here, True); t.quiet = True
            t.now = quiz.Item("starch", "A ____ B", n=1); t.items = [t.now]
            if z.quick("starch", there) or z.quick("show number one", there):
                return False
            try: z.serve(dict(do="quiz", act="say", said="starch"), there)
            except quiz.Trouble: pass
            else: return False
            z.host.desktop.front = 1
            return not t.now.state and not z.quick("starch", there) and z.quick("starch", here)["act"] == "say"
        check("a hidden answer stays covered through a focus change, including a queued answer", moved)

        def cleared(stop):
            from unittest.mock import patch
            z = quiz.Quiz(Host(tmp)); w = types.SimpleNamespace(at=dict(window_id=1))
            draw = z.host.addons["draw"] = types.SimpleNamespace(made=[], drop=lambda marks: None)
            z.read = lambda t: ROWS
            seen = []
            def add(t, rows, word):
                seen.append(word); t.quiet = True
                i = quiz.Item(word, "A ____ B"); i.marks = [dict(id=word)]
                draw.made.extend(i.marks); t.items.append(i)
            def stream(prompt, feed):
                feed("first\n")
                if stop: z.stop()
                else: draw.made.clear()
                return dict(final="first\nsecond")
            z.add = add; z.host.mind.ask = stream
            with patch.object(quiz.gaming, "closed", return_value=False):
                try: z.begin(w, False)
                except quiz.Halt: pass
            return seen == ["first"] and z.test is None
        check("the last model reply cannot replace cleared covers", lambda: cleared(False))
        check("no new covers after Stop during a streamed question", lambda: cleared(True))

        def interrupted(at):
            from unittest.mock import patch
            h = Host(tmp)
            z = quiz.Quiz(h)
            w = types.SimpleNamespace(at=dict(window_id=1), doc=object(), other_tab=lambda: False)
            h.desktop.look = lambda: 1
            def read(t):
                if at == "read":
                    z.lately(0)
                return ROWS
            z.read = read
            with patch.object(quiz.gaming, "closed", return_value=False), patch.object(quiz.page, "client", return_value=types.SimpleNamespace(CompareElements=lambda a, b: a is b)), patch.object(quiz.Draw, "same_page", return_value=True):
                try:
                    if at == "read":
                        z.begin(w, True)
                    else:
                        t = z.test = quiz.Test(w, True)
                        t.source = types.SimpleNamespace(doc=w.doc)
                        t.now = quiz.Item("starch", "A ____ B", n=1)
                        t.items = [t.now]
                        if at == "grade":
                            def lift(test, items, tone=None):
                                if tone:
                                    z.lately(0)
                            z.lift = lift
                            z.shown(t, t.now)
                        else:
                            quote = h.quote
                            def delayed(*a, **kw):
                                w.doc = object()
                                return quote(*a, **kw)
                            h.quote = delayed
                            z.ask(t)
                except quiz.Halt:
                    return not (h.said or h.mind.asked or z.test or z.load() or z.around() or z.outcome)
            return False
        check("Forget while reading prevents a late model request", lambda: interrupted("read"))
        check("Forget while uncovering a word prevents a late miss", lambda: interrupted("grade"))
        check("a new document while waiting to speak cancels the old question", lambda: interrupted("speech"))

        # ---- what comes back, and when
        day = [datetime.date(2026, 12, 23)]; quiz.today = lambda: day[0]; h = Host(tmp); z = quiz.Quiz(h); t = quiz.Test(None, True, False); it = quiz.Item("starch", "It stores it as ____.", [], "a tip"); f = Path(tmp) / "tests.json"
        t.items = [it]; z.test = t; z.ask(t)
        n = len(h.said); h.mind.text = '{"none":true}'; t.put -= 50; z.answer(t, "was that the door"); check("no answer at all: the question stays open, nothing is said or kept", lambda: t.now is it and not it.state and not it.said and len(h.said) == n and time.monotonic() - t.put < 5 and z.load() == [])
        h.mind.text = '{"right":false}'; z.answer(t, "fat"); due = lambda: [(r["word"], r["due"], r["step"]) for r in z.load()]
        check("missed: it comes back tomorrow", lambda: due() == [("starch", "2026-12-24", 0)] or due())
        check("and that is said with the result", lambda: h.said[-1] == "No, it is starch. A tip. That was it: 0 of 1. Say test me on what I missed, tomorrow or whenever you like." or h.said)
        def again(n, right=True):
            day[0] += datetime.timedelta(n); z.serve(dict(do="quiz", act="missed"), None); asked = h.said[-1]; z.serve(dict(do="quiz", act="say", said="starch" if right else "fat"), None); return asked
        check("practising early is no proof", lambda: again(0) == "Number 1. It stores it as blank." and due() == [("starch", "2026-12-24", 0)] or due())
        check("known a day later: 3 days, then 7, then never again", lambda: (again(1), due())[1] == [("starch", "2026-12-27", 1)] and (again(3), due())[1] == [("starch", "2027-01-03", 2)] and (again(7), due())[1] == [] or due())
        check("nothing left to repeat", lambda: (z.serve(dict(do="quiz", act="missed"), None), h.said[-1])[1] == "There is nothing to repeat.")
        z.keep(t, it, False); again(1); again(3, False); check("missed again: back to tomorrow", lambda: due()[0][2] == 0 and due()[0][1] == (day[0] + datetime.timedelta(1)).isoformat() or due())
        was = f.read_text("utf-8"); z.keep(t, quiz.Item("xylem", "Water climbs in ____ there."), False); z.test, t.last = t, quiz.Item("x", "y"); t.last.state, t.last.said = "missed", "sigh lem"; z.counts(t)
        check("'that's what I said' takes the miss back", lambda: f.read_text("utf-8") == was and h.said[-1] == "Okay, that counts.")
        z.test = t; t.items = [quiz.Item("sun", "It lives on ____ alone.")]; t.last = None; z.ask(t); h.mind.text = '{"right":false}'; z.answer(t, "son of a"); check("also after the last word, when the result is said already", lambda: z.test is None and z.past[1] and z.quick("that's what i said", None) == dict(do="quiz", act="counts") and (z.serve(dict(do="quiz", act="counts"), None), h.said[-1], z.past[1], f.read_text("utf-8") == was)[1:] == ("Okay, that counts.", [], True) or (h.said, z.past))
        t.quiet = True; z.keep(t, quiz.Item("secret", "a ____ b"), False); check("nothing from a private window", lambda: "secret" not in f.read_text("utf-8")); t.quiet = False
        def shared(quiet, stop):
            t = z.test = quiz.Test(None, True, False); t.quiet = quiet; t.items = [quiz.Item("starch", "A ____ B"), quiz.Item("xylem", "C ____ D")]
            z.ask(t); before = z.around(); z.shown(t, t.now); z.stop() if stop else z.end(t)
            return "starch" in before, "starch" in z.around()
        check("no words from a private quiz go to the next request, even after stop", lambda: all(shared(True, stop) == (False, False) for stop in (False, True)))
        def lost_policy():
            from unittest.mock import patch
            q = quiz.Quiz(h)
            writing = []
            q.load, q.write = lambda: [], writing.extend
            test = q.test = quiz.Test(None, True, False)
            item = quiz.Item("canary", "A ____ B")
            test.items = [item]
            with patch.object(privacy.names, "all", return_value=privacy.Names.UNREAD):
                hidden = "canary" not in q.around()
            item.state = "missed"
            q.keep(test, item, False)
            q.stop()
            return hidden and not writing and not q.around()
        check("a list failure during the quiz keeps it private through recovery", lost_policy)
        check("an ordinary quiz can still be talked about", lambda: shared(False, False) == (True, True))
        with open(f, "rb") as held: check("the file is held open: he is told, nothing breaks", lambda: (z.keep(t, quiz.Item("nucleus", "a ____ b"), False), any("not kept" in m.get("text", "") for m in h.notes))[1] or z.load())
        for name, broken in dict(broken='[{"word":', other='{"a":1}', odd='[{"word":1},7]', empty="").items(): f.write_text(broken, "utf-8"); check(f"a file with {name} text in it", lambda: z.load() == [])
        good_ = dict(word="w", gap="a ____ b", also=[], tip="", due="2026-01-01", step=0, at=1); f.write_text(json.dumps([good_, 7, dict(good_, step=None)]), "utf-8"); check("one bad row does not take the others with it", lambda: z.load() == [good_])
        real = Path.read_text; Path.read_text = lambda p, *a, **k: (_ for _ in ()).throw(PermissionError(13, "held")) if p.name == "tests.json" else real(p, *a, **k); z.keep(t, quiz.Item("nucleus", "a ____ b"), False); Path.read_text = real; check("it cannot be read just now: it is not written over", lambda: z.load() == [good_] and "cannot be read" in h.notes[-1]["text"] or h.notes)
        z.write([dict(word=f"w{n}", gap="a ____ b", also=[], tip="", due="2026-01-01", step=0, at=n) for n in range(1500)]); check("1,500 of them: the newest 500 are kept", lambda: len(z.load()) == 500 and z.load()[-1]["word"] == "w1499")
        check("forget the last minutes", lambda: z.lately(1400) == [] and len(z.load()) == 400); check("forget everything", lambda: z.lately(0) == [] and not f.exists()); check("delete everything knows the file", lambda: any(x[0] == "tests.json" and x[2] for x in privacy.FILES))


# ---- the real session, planner, covers and drawing page, on the hidden desktop -----------------------------------------
class Stage:
    def __init__(s, real=False):
        import concurrent.futures, lab_chrome as lc, app, draw, host as hosts; from hands import Hands; from desktop import Desktop; from pilot import TerpPilot; from draw_test import Stand
        class Web(http.server.BaseHTTPRequestHandler):
            log_message = lambda *a: None
            def do_GET(r): b = PDF() if "pdf" in r.path else PAGE.encode() if "leaf" in r.path else MANY.encode() if "many" in r.path else b"<title>Other</title><p>Another page."; r.send_response(200); r.send_header("Content-Type", "application/pdf" if "pdf" in r.path else "text/html"); r.end_headers(); r.wfile.write(b)
        web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web); threading.Thread(target=web.serve_forever, daemon=True).start(); s.url = f"http://127.0.0.1:{web.server_port}/"
        s.lc, s.home, s.u = lc, Path(lc.HOME), lc.u; s.h = Hands(f"{lc.LAB}lab"); s.h.call("set_agent_cursor_enabled", enabled=False); s.p, s.hwnd = lc.start(s.h, s.url + "leaf"); s.u.SetWindowPos(lc.w.HWND(s.hwnd), None, 40, 20, 1300, 1000, 0x10); time.sleep(1)
        s.side = concurrent.futures.ThreadPoolExecutor(1); tab = s.side.submit(lc.Tab, next(p for p in lc.pages() if "leaf" in p["url"])["webSocketDebuggerUrl"]).result(); s.js = lambda x: s.side.submit(tab.js, x).result()      # playwright keeps a loop on this thread
        r, all_ = draw.frame(s.hwnd), hosts.screens(); s.screen = next(m for m in all_ if m["x"] <= (r[0] + r[2]) / 2 < m["x"] + m["w"] and m["y"] <= (r[1] + r[3]) / 2 < m["y"] + m["h"]); s.glass = Stand(s.screen, s.h, voice=False)
        s.d = Desktop(s.h, only={s.p.pid}); s.d.front = s.hwnd; s.d.front_of = lambda x: s.d.at((s.p.pid, s.hwnd))
        a = s.app = app.Session.__new__(app.Session); a.data = s.home / "data"; a.data.mkdir(exist_ok=True); a.logs = a.data / "calls"; s.spoken, s.logs = [], []
        a.push = lambda **m: m.get("t") == "draw" and s.glass.push(**m); a.log = lambda kind, **f: s.logs.append((kind, f)); a.approve = lambda *x: False; a.asking = threading.Lock(); a.voice = types.SimpleNamespace(know=lambda x: None)
        a.hands, a.desktop, a.state, a.active, a.pending, a.hush, a.recent, a.mode, a.pictures = s.h, s.d, "live", None, None, False, [], "", 0
        a.dictation = types.SimpleNamespace(on=False); a.speaking, a.playing, a.wrote, a.raw, a.ears = False, 0.0, 0.0, "", types.SimpleNamespace(talking=False); a.searcher, a.warming, a.terppilot = None, types.SimpleNamespace(join=lambda *x: 0), None
        a.notes = a.timers = types.SimpleNamespace(text="", add=lambda *x: None); a.shell = lambda *x, **k: None; a.speak = lambda text: s.spoken.append((P(), text.removeprefix("[read] ")))
        a.host = hosts.Host(a).load(["quiz", "draw", "reader", "redpen", "weather"]); a.host.shell = lambda *x, **k: None; a.host.screens = lambda: s.glass.all; s.quiz, s.draw, s.mind, s.planner = a.host.quiz, a.host.draw, Mind(LIST), Planner(); s.glass.draw = s.draw; s.glass.open(); o = s.d.current().steady().doc.CurrentBoundingRectangle; s.corner = o.left - s.screen["x"], o.top - s.screen["y"]
        if not real: a.host.minds["fast"] = s.mind
        s.L = a.terppilot = TerpPilot(s.h, s.planner, a.approve, lambda *x, **f: None); s.L.host, s.L.services = a.host, {}
    def tell(s, text):
        s.spoken.clear(); s.start = P(); r = s.L.run(text, s.d.current(), 6, s.d, []); s.took = 1000 * (P() - s.start); return r
    def said(s): return " ".join(x for _, x in s.spoken)
    def wait(s, f, sec=3):
        end = P() + sec
        while not (x := f()) and P() < end: s.glass.page.wait_for_timeout(5)
        return x
    def look(s, name):
        """The page with the covers over it, as he sees it."""
        import draw
        x0, y0, x1, y1 = draw.frame(s.hwnd); shot = s.h.call("get_window_state", pid=s.p.pid, window_id=s.hwnd, include_accessibility_tree=False, max_image_dimension=0); s.glass.behind(shot["image"], x0 - s.screen["x"], y0 - s.screen["y"], x1 - x0); s.glass.page.wait_for_timeout(250); s.glass.shot(name)
    def truth(s, some):
        """Where the page itself says these words are, every time one stands there in full, in pixels of the monitor: [(word, rectangle of a line)]."""
        r = s.js("""((some)=>{const w=document.createTreeWalker(document.querySelector('main'),4),out=[],k=devicePixelRatio;let e;while(e=w.nextNode())for(const q of some){let i=-1;while((i=e.data.indexOf(q,i+1))>=0){const r=document.createRange();r.setStart(e,i);r.setEnd(e,i+q.length);
          for(const b of r.getClientRects())if(b.top>0&&b.bottom<innerHeight)out.push([q,[b.left*k,b.top*k,b.right*k,b.bottom*k]])}}return out})(%s)""" % json.dumps(some))
        x0, y0 = s.corner; return [(q, (a + x0, b + y0, x + x0, y + y0)) for q, (a, b, x, y) in r]
    def lids(s):
        """What the drawing page really shows: the covers in its own picture, in the same pixels."""
        k = s.screen["scale"]; return [[v * k for v in r] for r in s.glass.page.evaluate("[...document.querySelectorAll('g.cover')].filter(g=>!g.classList.contains('away')&&getComputedStyle(g).opacity>.99&&getComputedStyle(g).display!='none').flatMap(g=>[...g.querySelectorAll('rect')].map(r=>r.getBoundingClientRect()).map(b=>[b.left,b.top,b.right,b.bottom]))")]
    def bare(s, left):
        """The covered words of which some can be read on the page now, and how far a cover stands from its word at most."""
        lids, out, off = s.lids(), [], 0.0
        for word, (a, b, x, y) in s.truth(left):
            over = [r for r in lids if r[0] <= a + 1 and r[2] >= x - 1 and r[1] <= b + 3 and r[3] >= y - 3]
            if over: off = max(off, min(max(abs(r[0] - a), abs((r[1] + r[3] - b - y) / 2)) for r in over))
            else: out.append(word)
        return out, round(off, 1)
    def end(s):
        s.app.host.close(); s.glass.close(); s.lc.stop(); s.h.close(); time.sleep(.5); shutil.rmtree(s.home, ignore_errors=True)


def window():
    s = Stage()
    try:
        r = s.tell("Cover the important words and test me"); check("covered and asked, without the planner", lambda: r["status"] == "done" and s.planner.asked == [] and len(s.quiz.test.items) == 10 or (r, s.logs)); print(f"      {s.took:.0f} ms to the last cover, the first question after {1000 * (s.spoken[0][0] - s.start):.0f} ms, 300 of it the scripted brain")
        left = [x[0] for x in WORDS]; s.wait(lambda: s.bare(left)[0] == [], 2); check("none of the ten can be read, at none of their places", lambda: s.bare(left)[0] == [] or s.bare(left)); s.look("quiz-covered")
        check("the first question, with a gap", lambda: s.said() == "Number 1. The green color comes from blank, a pigment that catches red and blue light and throws the green light back." or s.said())
        check("the planner is told not to give them away", lambda: "never say them" in s.quiz.around() and "covers" not in s.draw.around())
        lifts, wrong = [], []           # when the drawing page took a cover away, by its own clock: after an answer the page may scroll, and other covers come
        s.glass.page.evaluate("window.lifted=[];new MutationObserver(all=>{for(const m of all)if(m.target.matches('g.cover.away'))lifted.push(Date.now())}).observe(document,{subtree:true,attributes:true,attributeFilter:['class']})")
        for said, right in SAID:
            item, asked = s.quiz.test.now, time.time() * 1000; s.glass.page.evaluate("lifted=[]"); s.mind.text = json.dumps(dict(right=bool(right))); s.mind.wait = .1; s.tell(said)
            if right is None: check("a hint: its first letter, and it stays covered", lambda: s.said() == "It begins with R." and not item.state or s.said()); continue
            if gone := s.wait(lambda: s.glass.page.evaluate("lifted"), 2): lifts.append(gone[0] - asked)
            left.remove(item.word)
            if (item.state == "right") != right: wrong.append((said, item.word, item.state))
            if s.quiz.test and s.wait(lambda: s.bare(left)[0] == [], 1) is not True: wrong.append(("can be read", s.bare(left)))
            if said == "phloem": check("wrong: the word, and what it is", lambda: s.said().startswith("No, it is xylem. Thin pipes for water. Number 6. ") or s.said()); s.look("quiz-half")
        check("10 of 10 judged right, and what is left stays covered", lambda: wrong == [] or wrong)
        print(f"      from the answer to the cover gone: median {statistics.median(lifts):.0f} ms, most {max(lifts):.0f} ms, {len(lifts)} answers: {[round(x) for x in lifts]}")
        check("a cover goes within 300 ms, and 100 more where the scripted model is asked", lambda: len(lifts) == 10 and max(lifts) < 300 + 100 or lifts)
        check("the result", lambda: "That was it: 8 of 10." in s.said() or s.said()); check("the test is over, no cover is left", lambda: s.quiz.test is None and s.wait(lambda: s.lids() == []) or s.lids())
        s.wait(lambda: len(s.spoken) > 1, 3); check("then a few words about the two mistakes", lambda: "phloem" in s.mind.asked[-1] and "fat" in s.mind.asked[-1] and len(s.spoken) == 2 or s.mind.asked[-1]); s.wait(lambda: 0, .3); s.look("quiz-done")

        # ---- the next day
        quiz.today = lambda: datetime.date.today() + datetime.timedelta(1); s.tell("Test me on what I missed"); check("a day later the two come back, by voice alone", lambda: [i.word for i in s.quiz.test.items] == ["xylem", "starch"] and s.said().startswith("Number 1. ") and s.lids() == [] or s.said())
        s.tell("xylem"); s.tell("starch"); check("both known", lambda: "That was it: 2 of 2." in s.said() or s.said()); quiz.today = datetime.date.today

        # ---- the page moves
        s.js("scrollTo(0,0)"); s.draw.clear(); s.mind.text = LIST; s.tell("Cover the key words"); check("only covers: nothing is asked", lambda: s.said() == "10 words are covered. Say one, and its cover goes." or s.said()); offs = []
        left = [x[0] for x in WORDS]
        for y in (260, 700, 120, 0):
            s.js(f"scrollTo(0,{y})"); t = P(); ok = s.wait(lambda: s.bare(left)[0] == [], 2); offs.append((y, ok, round(1000 * (P() - t)), s.bare(left)))
        check("scrolled: every word is covered again, within 3 pixels", lambda: all(ok and off <= 3 for _, ok, _, (_, off) in offs) or offs); print("      where to, covered, ms until then, pixels off:", offs)
        s.tell("starch"); check("he says one, and only it goes", lambda: s.wait(lambda: s.bare(["starch"])[0] or not s.truth(["starch"])) and [i.word for i in s.quiz.test.items if i.state] == ["starch"]); left.remove("starch")
        s.js("scrollTo(0,300)"); s.wait(lambda: s.bare(left)[0] == []); s.tell("show number three"); left.remove("stomata"); check("or its number", lambda: s.bare(left)[0] == [] and s.bare(["stomata"])[0] == ["stomata"] or s.bare(left))
        s.tell("Quiz me"); check("then a test on what is still covered", lambda: s.said().startswith("Number 1. ") and len(s.quiz.test.items) == 10 or s.said())
        check("another request in between goes where it always goes", lambda: all(s.app.host.quick(x, s.d.current()) is None for x in ("open Discord", "scroll down", "what time is it", "search for chlorophyll", "what is chlorophyll", "next tab", "close this tab", "delete the file")) and s.app.host.quick("circle that", s.d.current()) != dict(do="quiz", act="say", said="circle that"))
        s.app.host.stop(); check("stop: all gone, and no answer is taken any more", lambda: s.wait(lambda: s.lids() == []) and s.app.host.quick("chlorophyll", s.d.current()) is None)

        # ---- what can go wrong
        s.js("scrollTo(0,0)"); s.mind.text = None; r = s.tell("Quiz me"); check("no model: said so, nothing is left behind", lambda: r["status"] != "done" and s.quiz.test is None and s.lids() == [] or r)
        s.mind.text = "I would rather not."; r = s.tell("Quiz me"); check("an answer without words", lambda: s.said() == "There is too little text here for a test." and s.quiz.test is None or (r, s.said()))
        s.mind.text = LIST; s.tell("Quiz me"); s.mind.text = None; s.tell("phloem"); check("no model for an answer: wrong, but he may say that it counts", lambda: s.said().startswith("No, it is chlorophyll.") or s.said()); s.tell("that's what I said"); check("and it counts", lambda: s.said() == "Okay, that counts." and s.quiz.test.items[0].state == "right" or s.said())
        s.js(f"location.href='{s.url}other'"); s.wait(lambda: not s.quiz.open(), 4); check("another page: the test is over and an answer is no answer", lambda: s.quiz.open() is None and s.lids() == [] and s.app.host.quick("chloroplasts", s.d.current()) is None or [(m["id"], m["show"]) for m in s.draw.made])
        s.js(f"location.href='{s.url}many'"); s.wait(lambda: 0, 1)
        s.js("scrollTo(0,1e6)"); s.wait(lambda: 0, .5)
        def after(r): r.MoveEndpointByUnit(1, 0, 4); return r.GetText(-1)[-3:]
        check("one word three times in a line, far down: each of its places, and none twice", lambda: (got := [(len(quiz.boxes(r)), after(r)) for r in s.quiz.places(s.d.current().steady().doc, "mitral", quiz.rule("mitral"))]) == [(1, "val"), (1, "two"), (1, "thr")] or got)
        s.mind.text = LIST; r = s.tell("Quiz me"); check("too little text", lambda: s.said() == "There is too little text here for a test." or (r, s.said()))
        s.js(f"location.href='{s.url}leaf.pdf'"); s.wait(lambda: 0, 4); r = s.tell("Quiz me"); check("a PDF: asked without covers, and he is told", lambda: s.said().startswith("I cannot cover anything in this window, so I only ask. Number 1. The green color comes from blank, a pigment") and s.lids() == [] or (r, s.said()))
        s.tell("chlorophyll"); check("and it goes on", lambda: s.said().startswith("Right. Number 2. ") or s.said()); r = s.tell("Cover the key words"); check("only covers there: it says that it cannot", lambda: r["status"] != "done" and s.quiz.test is None or r)
    finally: s.end()


def judged():
    """What code cannot say. The last seven are not from the article, and nothing in the question was written for them."""
    import host; mind = host.Mind("brain"); z = quiz.Quiz(Host(".")); z.host.mind, T = mind, quiz.Test(None, True, False); own = {w: next(x for _, x in ROWS if w in x) for w, *_ in WORDS}
    own |= {"myocardial infarction": "A blocked artery can end in a myocardial infarction.", "ascorbic acid": "Scurvy comes from a lack of ascorbic acid in the food.", "Istanbul": "The Bosporus runs through the middle of Istanbul.", "inflation": "When prices rise everywhere, that is called inflation."}
    for w, said, right in (("xylem", "phloem", False), ("xylem", "zylum", True), ("carbon dioxide", "carbon monoxide", False), ("carbon dioxide", "c o two", True), ("stomata", "pores", True), ("rubisco", "ribosome", False), ("rubisco", "roo bisco", True), ("starch", "sugar", False), ("chlorophyll", "a pigment", False),
                           ("myocardial infarction", "heart attack", True), ("myocardial infarction", "stroke", False), ("ascorbic acid", "vitamin C", True), ("ascorbic acid", "an acid", False), ("ascorbic acid", "vitamin D", False), ("Istanbul", "Constantinople", True), ("inflation", "deflation", False)):
        t0 = P(); got = z.judge(T, quiz.Item(w, quiz.gapped(own[w], quiz.rule(w))), said); check(f"{said!r} for {w} is {'right' if right else 'wrong'} ({1000 * (P() - t0):.0f} ms)", lambda: got is right)
    mind.close()


def claude():
    s = Stage(True)
    try:
        for n in range(2):
            s.js("scrollTo(0,0)"); s.tell("Cover the key words"); t = s.quiz.test; print(f"      {s.took:.0f} ms, words:", [(i.word, i.also, i.tip) for i in t.items] if t else s.logs); check("5 or more words that stand there", lambda: len(t.items) >= 5)
            s.wait(lambda: 0, .4); s.look(f"quiz-real{n}"); s.app.host.stop()
        def it(w): return next(quiz.Item(w, quiz.gapped(x, quiz.rule(w))) for _, x in ROWS if w in x)
        judged()
        wrong = [it("xylem"), it("starch")]; wrong[0].said, wrong[1].said = "phloem", "fat"; print("      the talk:", s.app.host.brain("fast").ask(quiz.talk(wrong))["final"])
    finally: s.end()


if __name__ == "__main__":
    dict(window=window, claude=claude, judged=judged).get((sys.argv[1:] or [""])[0], plain)()
    print(f"{sum(good)} of {len(good)}"); sys.exit(sum(good) != len(good))
