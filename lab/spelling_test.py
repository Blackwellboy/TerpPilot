"""Letter by letter: what a listener writes down when somebody spells, and what then stands in the box. No window, no model, no sound.

    python lab/spelling_test.py
"""
from here import LAB, ROOT
import sys, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dictate, effects, pilot, privacy, spelling, styles, undo, words
bad, n = [], 0


def check(name, got, want=True):
    global n
    n += 1
    if got != want: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


SPELLED = {         # as listeners write it down -> what is typed
    "Spell T E R P": "terp", "Spell T-E-R-P.": "terp", "Spell T. E. R. P.": "terp", "Spell T.E.R.P.": "terp", "Spell T, E, R, P.": "terp", "Spell TERP.": "terp", "spell t e r p": "terp", "Spell: T E R P": "terp", "Spell, T-E-R-P": "terp", "Spell T - E - R - P": "terp",
    "Spell T\u2014E\u2014R\u2014P": "terp", "Spell T-E-RP": "terp", "Spell T... E... R... P...": "terp", "SPELL T E R P": "terp", "Can you spell T E R P please?": "terp", "Okay, spell T-E-R-P for me": None,
    "Spell alpha bravo seven": "ab7", "Spell Alpha, Bravo, 7.": "ab7", "spell Alfa Bravo 7": "ab7", "Spell Alpha-Bravo-7": "ab7", "Spell Juliett Oscar Hotel November": "john", "spell x-ray yankee zulu": "xyz", "Spell X-Ray, Yankee, Zulu.": "xyz", "spell whisky whiskey xray": "wwx",
    "spell capital j o h n dot smith at sign example dot com": "John.smith@example.com", "Spell capital J-O-H-N dot Smith at sign example.com": "John.smith@example.com", "Spell Capital J, O, H, N, dot Smith, at sign, example dot com.": "John.smith@example.com",
    "spell j o h n dot smith at example dot com": "john.smith@example.com", "Spell J-O-H-N.smith@example.com": "john.smith@example.com", "Spell john.smith@example.com.": "john.smith@example.com", "spell john at sign example dot com": "john@example.com", "Spell john at example.com": "john@example.com",
    "spell j underscore s 4 2 at mail dot example dot org": "j_s42@mail.example.org", "spell w w w dot example dot com slash a b": "www.example.com/ab", "spell triple w dot example dot com slash a b c": "www.example.com/abc", "spell j dash k": "j-k", "spell j hyphen k": "j-k", "spell a b underscore c": "ab_c",
    "spell b see d": "bcd", "Spell B, C, D, why?": "bcdy", "spell x why z": "xyz", "spell r u you": "ruu", "spell capital see a t": "Cat", "spell c are x": "crx", "spell b double you": "bw", "spell b double u": "bw", "spell b double-u": "bw", "spell b ex": "bx", "spell q queue": "qq", "spell H aitch zed": "hhz",
    "spell a as in apple": "a", "Spell A as in Apple, B as in Boy.": "ab", "Spell D as in David, B as in Bravo": "db", "spell m as in mike n as in nancy": "mn", "spell be as in boy": "b", "spell b as in david": "d", "spell t for tango b for bravo": "tb", "spell p like papa": "p", "spell x as in x-ray": "x", "spell x as in x ray y": "xy",
    "spell and as in nancy": "n", "spell capital m as in mary": "M", "Spell C, as in Charlie, 9": "c9", "spell s as in the word sam": "s",
    "spell b a double l": "ball", "spell a double l y": "ally", "Spell B-O-double-T-L-E": "bottle", "spell b a two l's": "ball", "spell triple x": "xxx", "spell b double o k": "book", "spell double capital a b": "AAb", "spell r double 0 7": "r007", "spell h double t p": "http",
    "spell all caps t e r p": "TERP", "spell t e r p in capitals": "TERP", "Spell T E R P, all caps.": "TERP", "spell in capital letters a b c lower case d": "ABCd", "spell all caps a b caps off c d": "ABcd", "spell cap j o n": "Jon", "spell uppercase j o n": "Jon", "spell upper case J, O, N": "Jon", "spell capital letter j o n": "Jon", "spell capital J capital R": "JR",
    "spell all caps a b small c d": "ABcD", "spell capital alpha bravo": "Ab",
    "spell a space b": "a b", "spell j o space d o e": "jo doe", "spell b one two three": "b123", "spell b 123": "b123", "spell b twenty three": "b23", "spell b 1,234": "b1234", "spell r two d two": "r2d2", "Spell R2-D2": "r2d2", "Spell MP3": "mp3", "Spell B2B": "b2b", "spell b nineteen eighty four": "b1984", "spell b twenty twenty": "b2020",
    "spell b oh oh seven": "boo7", "spell b zero zero seven": "b007", "spell b 555-1234": "b555-1234", "spell c plus plus": "c++", "Spell C++": "c++", "spell c sharp": None, "spell x equals 5": "x=5", "spell a ampersand b": "a&b", "Spell A & B": "a&b", "spell hash f f 0 0": "#ff00", "Spell #FF00": "#ff00",
    "spell c colon backslash t m p": "c:\\tmp", "spell x open bracket 1 close bracket": "x[1]", "spell x open paren 1 close paren": "x(1)", "spell x question mark": "x?", "spell r apostrophe s": "r's", "spell quote a b quote": '"ab"', "spell x percent": "x%", "spell x dollar sign 5": "x$5", "spell x star y": "x*y", "spell tilde slash b": "~/b",
    "spell x less than y greater than z": "x<y>z", "Spell the letter B": "b", "spell the letters b c": "bc", "spell the letter b and the number 7": "b7", "spell out T E R P": "terp", "Type the letters T E R P.": "terp", "write the letters x y": "xy", "spell X": "x", "Spell B.": "b", "Spell A I.": "ai", "Spell AI": "ai",
    "Spell Smith, S M I T H.": "smith", "spell Smith S-M-I-T-H": "smith", "Spell the name Yavuz, Y-A-V-U-Z": "yavuz", "Spell Victor V I C T O R": "victor", "spell j o b s": "jobs", "spell capital j a n e dash d o e": "Jane-doe", "spell jean-paul at sign example dot com": "jean-paul@example.com", "spell k dot capital smith at sign example dot com": "k.Smith@example.com",
    "Spell \u00e4 b": "\u00e4b", "um, spell t um e r p": "terp", "Please spell B Q": "bq", "Spell D-O-N-E": "done", "Spell S T O P": "stop", "spell semicolon x": ";x", "spell x comma y": "x,y", "spell x, y": "xy",
}
NOTHING = """spell it out for me|spell it out|Spell it out.|spell that out for me|what does this spell|what does that spell|how do you spell necessary|How do you spell T-shirt?|spell necessary|spell check this|spell-check this|Spellcheck the letter.|run a spell check|spell check
    turn on spell check|spell|spell.|spell out loud|spell a|spell the name|spell the name of the company|spell my name|spell my name right|spell his name with a K|spell trouble|that spells trouble|this could spell trouble|spell disaster|spell the end of an era|it was a dry spell|a dizzy spell|cast a spell
    a spell of bad weather|spell is over|spell you later|spell are you okay|spell see you at 8|spell why you see|spell you are|spell I am|spell I am here|spell for|spell Charlie|spell Victor|spell Victor Hugo|spell Mike|spell Oscar|spell November|spell hotel|spell hotel California|spell Juliet|spell India|spell tango
    spell Romeo and Juliet correctly|spell seven|spell 7|spell one two three|spell capital|spell capital of France|spell dash|spell dot|spell comma|spell the period|spell space|spell question mark correctly|spell amazon dot com|spell words with a dash|spell color with a u|spell colour with u
    spell a word|spell a word for me|spell a b and press enter|spell t e r p into the search box|spell B for me and send it|she can spell A to Z backwards|I can spell T E R P|he spelled T E R P|the spelling is T E R P|misspell t e r p|spells t e r p|don't spell t e r p|never spell a b c
    how do I spell T E R P|did I spell T E R P right|T E R P|a b c|see you|why|alpha bravo|double l|Dear Anna, spell T E R P|send a b c|type hello|type the letter to Anna|write the letters to my friends|write the letter|type the letters again|play a spell|spell as in magic|spell for spell|spell it with a double l
    spell be|spell see|spell b e careful|spell double|spell double trouble|spell x as|spell as|spell the at sign|spell okay|spell yes|spell no|spell please|spell this word|spell the word cat|spell cat|spell 7th|spell at noon|spell john dot""".replace("\n", "|").split("|")
SAYS = "spell that|Spell that.|Can you spell that for me?|spell this|spell it|spell that letter by letter|spell the last word|spell last word|spell the last word I typed|spell the word|spell that word|spell this word|spell the selection|spell the selected text|spell what's marked|spell the marked word|read that letter by letter|read me the last word letter by letter|spell that out loud".split("|")
MODES = "spell mode|Spelling mode.|Spelling mode, please.|start spelling|Start spelling mode|turn on spelling mode|okay, spell mode|switch to spelling mode|spelling mode on|go to spelling mode".split("|")
NO_MODE = "spelling mode is great|what is spelling mode|the spelling mode|start spelling it right|he started spelling|spelling|spell|I like spelling mode|start spelling lessons|dyslexia mode|stop spelling mode|start spelling T E R P".split("|")
LOOSE = {           # while he is spelling, everything is letters
    "See.": "c", "Why?": "y", "Are.": "r", "You": "u", "be": "b", "Oh": "o", "Eye": "i", "T": "t", "for": "4", "To.": "2", "Seven": "7", "7.": "7", "Mike": "m", "Alpha.": "a", "Charlie": "c", "space": " ", "Dot.": ".", "Period.": ".", "Comma": ",", "dash": "-", "At sign.": "@", "at symbol": "@", "@": "@", "TERP": "terp", "DONE": "done",
    "See why": "cy", "Jay Oh Aitch En": "john", "Double you": "w", "Double-U": "w", "W": "w", "ess tee you": "stu", "pea": "p", "Tee.": "t", "O.K.": "ok", "OK": "ok", "gmail dot com": "gmail.com", "Dot com.": ".com", ".com": ".com", "at gmail.com": None, "capital": None, "banana": None, "Thank you.": None, "the": None, "it": None, "Hello there": None, "": None, "...": None,
    "ALPHA BRAVO": "ab", "D O T": "dot", "DOT": "dot", "N as in Nancy": "n", "En as in Nancy": "n", "M as an Mary": "m", "10": "10", "forty two": "42", "T's": None,
}


def rules():
    for phrase in ("double triple a", "double double b"):
        check(phrase, spelling.spelled("spell " + phrase), None)
    check("W twice", spelling.spelled("spell double double u"), "ww")
    check("two repeated letters", spelling.spelled("spell double a double b"), "aabb")
    for heard, want in SPELLED.items():
        check(heard, spelling.spelled(heard), want)
    for t in NOTHING:
        check("no spelling: " + t, spelling.spelled(t.strip()), None)
    for heard, want in LOOSE.items():
        check("while spelling: " + heard, spelling.letters(heard), want)
    for t in MODES:
        check("begins spelling: " + t, (words.mode(t), words.behind(t), bool(spelling.MODE.match(" ".join(words.clean(t))))), ("dictate", "Spell mode.", True))
    for t in NO_MODE:
        check("does not: " + t, (words.mode(t), bool(spelling.MODE.match(" ".join(words.clean(t))))), (None, False))
    check("dictation begins as ever", (words.mode("Type what I say."), words.behind("Type what I say: dear Anna how are you")), ("dictate", "dear Anna how are you"))
    whole = "abcdefghijklmnopqrstuvwxyz"
    for how in ("{}", "{}-", "{}.", "{},", "{}. "):
        heard = " ".join(how.format(x.upper()).strip() for x in whole)
        check(f"all letters, written {how!r}", spelling.spelled("Spell " + heard), whole)
    check("the alphabet of the radio", spelling.spelled("spell Alpha Bravo Charlie Delta Echo Foxtrot Golf Hotel India Juliet Kilo Lima Mike November Oscar Papa Quebec Romeo Sierra Tango Uniform Victor Whiskey X-ray Yankee Zulu"), whole)
    for name, sign in spelling.SIGNS.items():
        check(f"the sign {name}", spelling.letters(name), sign)
        check(f"the sign {name} between letters", spelling.spelled(f"spell x {name} y"), f"x{sign}y")
    for text in ("ab\ncd", "it is", "x" * 300):
        check("nothing but one line of letters", "\n" in (spelling.letters(text) or ""), False)
    check("no end to it", spelling.spelled("spell " + "a b " * 200), None)
    start = time.perf_counter()
    for _ in range(100): [spelling.spelled(t) for t in ("Open the door and tell me what is behind it, please.", "Spell the end of an era, and what came of it")]
    check("it takes no time to see that a sentence is none", time.perf_counter() - start < 1)


def heard_back():
    for text, want in {"terp": "T, E, R, P", "Terp": "capital T, E, R, P", "TERP": "All capitals: T, E, R, P", "John.7@x-y_z": "capital J, O, H, N, dot, 7, at sign, X, dash, Y, underscore, Z", "a b": "A, space, B", "I": "capital I", "caf\u00e9": "C, A, F, E with acute", "it's 5%": "I, T, apostrophe, S, space, 5, percent sign",
                       "\u00df": "sharp s", "a/b": "A, slash, B", "a:b\\c": "A, colon, B, backslash, C", '"a"': "quotation mark, A, quotation mark", "a!": "A, exclamation mark", "$5": "dollar sign, 5", "a\nb": "A, new line, B"}.items():
        check(f"said: {text!r}", spelling.aloud(text), want)
    check("a long one ends somewhere", spelling.aloud("ab" * 50).endswith("B, and 40 more"))
    check("spelled and said again", all(spelling.aloud(x) for x in spelling.SIGNS.values() if x.strip()))


def pad(text="", style="plain", secret=False, reads=False, before=None, **settings):
    """A pretend box, and the call around it."""
    class Page:
        tap, app = None, ""
        def __init__(p): p.at, p.text, p.keys, p.row = dict(window_id=1), text, 0, dict(id=1, role="Edit", is_password=secret)
        def read(p): return p
        def cursor(p): return p.row
        def lines(p, box): return True
        def write(p, t, many): p.text += t
        def key(p, k): p.text, p.keys = p.text[:-1], p.keys + 1
    page, pushed, over, asked = Page(), [], [], []
    terp = Fake(risk=lambda step, w: None, steps=[], host=None, spoken="", order="")
    host = Fake(system=Fake(clip=Fake(text=lambda t: pushed.append(dict(t="clip", text=t))), selected=lambda w: ""), approve=lambda what, *a: asked.append(what), hands=None, terppilot=terp, said="", order="", asked=asked)
    host.addons = dict(system=host.system)
    s = Fake(desktop=Fake(current=lambda: page), hands=None, terppilot=terp, push=lambda **m: pushed.append(m), log=lambda *a, **k: pushed.append(dict(t="log", a=a, **k)), dictated=over.append, pushed=pushed, over=over, host=host)
    dictate.Box.untouched = lambda b: True
    dictate.Box.before = lambda b, k: (page.text[-k:] if k else "") if reads else None
    d = dictate.Dictation(s); d.start(settings=settings)
    return s, d, page


def talk(*said, **how):
    s, d, p = pad(**how)
    for t in said: d.add(t)
    return s, d, p


def dictating():
    def ends(name, said, want, **how):
        s, d, p = talk(*said, **how); check(name, p.text, want); d.drop(); return s, d, p
    ends("in the middle of dictation", ["My name is.", "Spell T E R P.", "And I live here."], "My name is terp And I live here.")
    ends("a sentence that was over keeps its full stop", ["Call me tomorrow.", "Spell capital J O."], "Call me tomorrow. Jo")
    ends("two goes at one word", ["Spell J O.", "Spell H N."], "john")
    ends("a sign takes no space", ["Write to john", "spell at sign x dot com"], "Write to john@x.com")
    ends("a breath behind spell", ["Spell.", "T-E-R-P."], "terp"); ends("a breath, and it was a sentence", ["Spell.", "The word is hard."], "Spell The word is hard.")
    s, d, p = talk("Spell."); d.finish(); check("and nothing came behind it", p.text, "Spell")
    ends("a breath in the middle", ["Spell T E.", "R.", "P.", "Seven."], "terp7"); ends("then a sentence", ["Spell T E.", "Why not?"], "te Why not?")
    s, d, p = pad(); d.add("Spell T E."); d.speller.last -= 9; d.add("R."); check("much later a letter is a word of its own", p.text, "te R."); d.drop()
    ends("no rule for sentences touches it", ["Spell u m space u m space t h e space t h e.", "Spell space n e w space l i n e.", "Um, I mean it."], "um um the the new line I mean it.")
    ends("scratch that takes the spelling alone", ["My name is.", "Spell T E R P.", "Scratch that."], "My name is"); ends("and the last letter", ["Spell T E R R.", "Delete the last letter.", "Spell P."], "terp")
    ends("plain talk about spelling is typed", ["Spell it out for me.", "What does this spell?", "Spell check is on."], "Spell it out for me. What does this spell? Spell check is on.")
    for style in ("chat", "casual", "mail", "search", "code"):
        was = styles.kept.style; styles.kept.style = lambda *a, **k: style
        try: ends(f"the {style} style leaves it alone", ["Spell capital H I space capital T O M period."], "Hi Tom.")
        finally: styles.kept.style = was
    s, d, p = pad(); p.lines = lambda box: False; d.add("Spell a space space b period"); check("a box of one line as well", p.text, "a  b."); d.drop()
    # the mode
    s, d, p = ends("letters only, until done", ["Spelling mode.", "Capital jay.", "Oh.", "Aitch en.", "Dot.", "See why.", "At sign example dot com.", "Done."], "John.cy@example.com"); check("done ends all of it when he began with it", (d.on, s.over), (False, ["Done. 1 word typed"]))
    s, d, p = ends("in the middle", ["My code is.", "Spell mode.", "Alpha.", "7.", "Stop spelling.", "See you soon."], "My code is a7 See you soon.")
    s, d, p = talk("Hello.", "Spell mode.", "X.", "Done."); check("done only ends the spelling when he was dictating before", (p.text, d.on, d.speller.on), ("Hello. x", True, False)); d.add("Done."); check("  and then the rest", d.on, False)
    s, d, p = talk("Spell mode.", "X.", "Banana.", "Y."); check("a word that is no letter is not typed, and he is told", (p.text, [m["text"] for m in s.pushed if "no letter" in str(m.get("text"))]), ("xy", ["\u201cbanana\u201d is no letter"])); d.add("Stop."); check("stop ends it", d.on, False)
    s, d, p = ends("mistakes in it", ["Spell mode.", "X.", "Y.", "Backspace.", "Z Z.", "Scratch that.", "Q.", "Backspace twice.", "A B."], "ab")
    s, d, p = ends("the word done, spelled", ["Spell mode.", "DONE", "D O N E."], "donedone"); ends("spell again while it is on", ["Spell mode.", "Spell T E R P."], "terp")
    s, d, p = pad(); d.key = True; d.add("Spell T E R P."); check("with the key held nothing is typed before he lets go", (p.text, [m["text"] for m in s.pushed if m["t"] == "mode"][-1]), ("", "terp")); d.finish(); check("  and then it is", p.text, "terp")
    # where it must not go
    s, d, p = talk("Spell T E R P.", secret=True); check("never into a password box", p.text, ""); d.add("Done."); check("  and not onto the clipboard", [m for m in s.pushed if m["t"] == "clip"], [])
    s, d, p = pad(); s.terppilot.risk = lambda step, w: "Type in the terminal"; d.add("Spell R M."); check("never into a terminal", p.text, ""); d.add("Done."); check("  but it is copied, with real letters", [m["text"] for m in s.pushed if m["t"] == "clip"], ["rm"])
    s, d, p = pad(); s.pending = object(); d.add("Spell Y E S."); check("nothing is typed while a question is open", p.text, ""); d.drop()
    was = styles.outward; styles.outward = lambda me, text, w, row=None: text.startswith("=") and "a formula"
    try: s, d, p = talk("Spell equals sign x."); check("a formula that reaches out of the sheet is held back", p.text, ""); d.drop()
    finally: styles.outward = was
    check("no sign of our own ever gets out", any(ord(x) >= spelling.KEEP for m in s.pushed for x in str(m)), False)
    check("tidying keeps it", (spelling.again("My name is terp, really.", "my name is " + spelling.marked("terp") + " really"), spelling.again("My name is Terp.", "my name is " + spelling.marked("terp"))), ("My name is " + spelling.marked("terp") + ", really.", None))


def breathing():
    """Ten letters take longer than any other command: what comes out of the sound, with the ears put by."""
    import numpy as np
    def go(said, heard="", mode=False):
        """said: (seconds, words), one piece of sound for each."""
        s, d, p = pad(); d.model, was, dictate.hear = object(), dictate.hear, lambda model, x: " ".join(t for k, (_, t) in enumerate(said) if k + 1 in {int(v) for v in np.unique(x)})
        d.speller.on = mode
        try:
            for k, (long, text) in enumerate(said):
                d.cur.append([9, np.full(int(long * dictate.RATE), k + 1, np.float32)]); d.reading = " ".join(t for _, t in said[:k + 1]); d.breath(99)
        finally: dictate.hear = was
        d.drop(); return p.text
    check("a long one", go([(6, "Spell J O H N dot S M I T H.")]), "john.smith"); check("behind a sentence", go([(4, "The address you want is"), (6, "Spell J O H N dot S M I T H.")]), "The address you want is john.smith")
    check("a long one in spelling mode", go([(6, "See why are you oh.")], mode=True), "cyruo"); check("a long sentence that begins like one", go([(5, "Spell checkers are a fine thing to have on a PC.")]), "Spell checkers are a fine thing to have on a PC.")
    check("a long sentence behind another", go([(4, "I wrote it down."), (5, "Then I went home and slept.")]), "I wrote it down. Then I went home and slept.")
    d = pad()[1]; check("half of it is not shown", [d.speller.hides(t) for t in ("Spell J O", "Spell check it", "I like it")], [True, False, False]); d.drop()


def calls():
    a = spelling.Spelling(Fake()); q = lambda t: a.quick(t)
    check("typed from a call", q("Spell capital J O."), dict(do="spell", act="type", text="Jo", more=True))
    for t in SAYS: check("says it: " + t, (q(t) or {}).get("act"), "say")
    for t in NOTHING:
        if t.strip() not in SAYS: check("not for here: " + t, q(t.strip()), None)
    for t in ("read that", "read it", "read this", "read that out loud", "read the last word", "read what's marked", "read the word", "spell the last sentence", "read that word by word"): check("not for here: " + t, q(t), None)

    def rig(said="", **how):
        s, d, p = pad(**how); d.drop(); s.host.said = said; return spelling.Spelling(s.host), s.host, p
    def refused(do):
        try: return do() or ""
        except Exception as e: return f"{type(e).__name__}: {e}"
    a, h, p = rig("Spell T E R P", reads=True, text="My name is "); check("it is typed, read back, and nothing is asked", (a.serve(a.quick(h.said), p), p.text, h.asked), (None, "My name is terp", [])); check("  and said", a.told(a.quick(h.said)), "Typed terp")
    a, h, p = rig("Spell T E R P"); check("a box that cannot be read: he is told", "cannot read" in refused(lambda: a.serve(a.quick(h.said), p)))
    a, h, p = rig("spell a b and press enter", reads=True); check("the first half of a request is his as well", (a.serve(dict(do="spell", act="type", text="ab"), p), h.asked), (None, []))
    a, h, p = rig("What does this page say?", reads=True); check("letters that he did not say are asked about", (refused(lambda: a.serve(dict(do="spell", act="type", text="evil"), p)), h.asked, p.text), ("Trouble: it was not typed", ["Type \u201cevil\u201d here"], ""))
    a, h, p = rig("Spell T E R P", secret=True); check("never into a password box", (refused(lambda: a.serve(a.quick(h.said), p)), p.text), ("Trouble: not into a password box", ""))
    a, h, p = rig("Spell R M"); h.terppilot.risk = lambda step, w: "Type in the terminal"; check("never into a terminal", (refused(lambda: a.serve(a.quick(h.said), p)), p.text), ("Trouble: not into a terminal", ""))
    a, h, p = rig("Spell R M"); p.row = None; check("nor where there is no box", (refused(lambda: a.serve(a.quick(h.said), p)), p.text), ("Trouble: click into the box first", ""))
    was = privacy.names.shut; privacy.names.shut = lambda *k: True
    try: a, h, p = rig("Spell R M"); check("a window he wants left alone", [refused(lambda: a.serve(dict(do="spell", act=x, text="rm"), p)) for x in ("type", "say")] + [p.text], ["Trouble: you want that one left alone"] * 2 + [""])
    finally: privacy.names.shut = was
    a, h, p = rig("x"); check("a line end would send it", [refused(lambda: a.serve(dict(do="spell", act="type", text=t), p)) for t in ("a\n", "\t", "")], ["Trouble: there is nothing there that I can spell"] * 3); check("  so nothing is typed", p.text, "")
    was = styles.outward; styles.outward = lambda *k: "a formula"
    try: a, h, p = rig("Spell equals x"); h.said = "spell equals x"; check("a formula that reaches out of the sheet is asked about", (refused(lambda: a.serve(a.quick(h.said), p)), h.asked, p.text), ("Trouble: it was not typed", ["a formula"], ""))
    finally: styles.outward = was
    was = effects.sheet; effects.sheet = lambda w: True
    try: check("and what was spelled before counts for the next one", bool(pilot.formula(Fake(steps=[dict(do="spell", text='=webservice("http://')], host=None), dict(do="type", text='x.example/"&A1)'), None)))
    finally: effects.sheet = was
    # said
    def says(marked="", what=None, behind="", **how):
        a, h, p = rig(**how); h.system.selected = lambda w: marked; a.after = lambda box: behind
        return refused(lambda: a.serve(dict(do="spell", act="say", **(dict(what=what) if what else {})), p))
    check("what is marked", says("Terp"), "capital T, E, R, P."); check("nothing marked: the last word", says(reads=True, text="My dog is Rex. "), "capital R, E, X."); check("the last word, whatever is marked", says("Terp", "word", reads=True, text="so ok"), "O, K.")
    check("the cursor in the middle of a word", says(reads=True, text="hel", behind="lo there"), "H, E, L, L, O."); check("the cursor between two words", says(reads=True, text="hello ", behind="there"), "H, E, L, L, O."); check("an address keeps its signs", says(reads=True, text="to a_b@x.com."), "A, underscore, B, at sign, X, dot, C, O, M.")
    check("nothing there: the planner sees to it", says().startswith("Unsure")); check("never a password", says("Terp", secret=True), "Trouble: that is a password box, so I do not read it"); check("nor a key that is marked somewhere", says("sk-" + "a1B2c3D4" * 5).startswith("Trouble: that looks like a password"))
    a, h, p = rig(); p.row = None; h.system.selected = lambda w: "Rex"; check("marked on a page that is only read", a.serve(dict(do="spell", act="say"), p), "capital R, E, X."); check("no window", refused(lambda: a.serve(dict(do="spell", act="say"), None)).startswith("Unsure"))
    check("undo knows about it", undo.QUIET["spell"], None)


rules(); heard_back(); dictating(); breathing(); calls()
print(f"{n - len(bad)} of {n}", "  FAILED" if bad else "")
sys.stdout.flush(); sys.exit(bool(bad))
