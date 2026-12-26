"""Yes, no, stop, spoken numbers and taking something back, over thousands of made-up sentences: a yes is never read out of a no, in any language it knows.
Also what slips.py says about numbers and weekdays in a letter: quiet when they are right, and not when they are wrong. No window, no model, no sound.

    python lab/wordsdeep_test.py               English, the five in languages.toml, and everything that is no matter of a language
    python lab/wordsdeep_test.py nl pl sv      yes, no and stop in these languages. lab/check.py runs them all, in three parts

The sentences come out of a fixed seed, so a failure is the same one the next time. tongue_test.py has the hand-written answers of each language.
"""
from here import LAB, ROOT, SCRATCH
import datetime, random, sys, unicodedata
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import slips, tongue, words
bad, R, LANGUAGES = [], random.Random(20261225), ["en", *tongue.ALL]
TODAY = datetime.date(2026, 12, 23)


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else more, flush=True)
    bad.append(what) if not ok else None


def none(what, wrong, of):
    """wrong: the cases that went wrong, out of so many. Without any cases it proves nothing."""
    wrong = list(wrong); check(f"{what} ({of})", not wrong and of, f"{len(wrong)} wrong, such as {wrong[:4]}")


def every(what, cases, test): cases = list(cases); none(what, [c for c in cases if not test(c)], len(cases))


YES = {"en": sorted(words.YES)} | {c: d["yes"] for c, d in tongue.ALL.items()}
NO = {"en": sorted(words.AGAINST)} | {c: d["no"] for c, d in tongue.ALL.items()}
STOP = {"en": ["stop", "cancel", "stop it", "never mind", "forget it"]} | {c: d["stop"] for c, d in tongue.ALL.items()}
SOFT = {"en": ["please", "just", "so", "thanks", "well"]} | {c: d["please"] for c, d in tongue.ALL.items()}
FINE = {"en": ["why not", "no problem", "no worries"]} | {c: d.get("agrees", []) for c, d in tongue.ALL.items()}
SOLID = {"ja", "th", "zh"}         # no spaces between their words, so nothing here tells a short sentence from a long one, and a long one is asked again
OLD = {"en", "de", "es", "fr", "pt", "it"}
# Words that are a no in another language, and something of its own in this one: a yes ("ja ja", "tak"), or only a small word beside one ("hej", "ya"). Looked at one by one, and no others may get through
OWN = {c: set(x.split("|")) for c, x in dict(es="bueno|ya hey|ya terp|ya ya|hey ya", de="ja ja|ja hey", fr="et", pt="ei", bg="слушай", ca="ja ja|ei", cs="hej|tak|hej tak", da="tak|ja hey|nu", hr="hej|ej", nl="ja nu|en|nu", no="ja ja|ja kan du|ja kunne du|ja vil du|ja du kan",
                                               pl="hej|tak", sk="hej|tak|teraz tak|hej tak", sv="ja ja|hej|ja nu|nu", uk="я хочу").items()}
DOUBLE = dict(no="ja ja|ja ok|ja okay|ja du|ja nå")         # behind another "ja" they are the grumbling "ja ja", which may mean anything
# The same with a stop: "seis" is a six in Spanish, "alt" a key in Danish, "para" money in Turkish
ELSE = {c: set(x.split("|")) for c, x in dict(es="seis|termină", fr="pari|dur", pt="seis|termină", da="alt", no="alt", fi="pari", hr="para", id="para", pl="para|pare", ro="para|alt", ru="отказ", sv="basta|lasă", tr="para|basta|alt|dost|dosť").items()}
ONLY = [c for c in LANGUAGES if c in (sys.argv[1:] or OLD)]
MARKS = [", ", ". ", "! ", " ", "\u2026 ", " \u2014 ", "; ", "... ", "\n"]
# A no the way people say it. Each has to be a clear one.
SAID = dict(en="No, don't do it.|do not send it|Don\u2019t.|yes, wait|sure, but not yet|go ahead and cancel|yeah, no|never|no, why not|no no problem|absolutely not|definitely not|of course not|send it? no!|no thanks|NOPE|don't you do it",
            de="Nein, mach das nicht|ja, aber nicht jetzt|ja nein|bloß nicht|schick es nicht ab|nein, kein Problem|nein, warum nicht|noch nicht|ja, warte|NEIN|nein danke|ja, lass das|besser nicht",
            es="no, hazlo no|no lo envíes|sí, pero no|no, claro|no, no hay problema|claro que no|por supuesto que no|todavía no|no, por qué no|jamas|no gracias|¿sí? no",
            fr="ne le fais pas|n'envoie pas|n\u2019y va pas|absolument pas|bien sûr que non|oui, mais non|pas maintenant|non, pourquoi pas|non, pas de problème|oui, attends|oui non|oui, laisse tomber",
            pt="não faz isso|pode não|sim, mas não|claro que não|com certeza não|ainda não|não, por que não|não, sem problema|NÃO|sim, espera|não obrigado",
            it="non farlo|certo che no|assolutamente no|sì, ma no|no, perché no|no, nessun problema|meglio di no|non ancora|sì, aspetta|sì, lascia perdere")


def yes_and_no():
    check("there are six languages", set(LANGUAGES) >= {"en", "de", "es", "fr", "pt", "it"} and not tongue.WRONG and {*sys.argv[1:]} <= {*LANGUAGES}, tongue.WRONG)
    for c in ONLY:
        tongue.use(c)
        every(f"{c}: a yes is one, in capitals, with marks, and with its accents taken apart", [f(y) for y in YES[c] for f in (str, str.upper, lambda y: f" {y}! ", lambda y: unicodedata.normalize("NFD", y))], lambda t: words.verdict(t) is True)
        every(f"{c}: asked, it is no yes", [y + "?" for y in YES[c]], lambda t: words.verdict(t) is not True)
        every(f"{c}: a no is one", [f(n) for n in NO[c] for f in (str, str.upper, lambda n: f"\u2026{n}.", lambda n: unicodedata.normalize("NFD", n))], lambda t: words.verdict(t) is False)
        every(f"{c}: whole sentences that say no", [f(t) for t in SAID.get(c, "no").split("|") for f in (str, str.upper, lambda t: unicodedata.normalize("NFD", t))], lambda t: words.verdict(t) is False)
        # one no, anywhere among yeses and politeness, short or long
        mixed = []
        for _ in range(300):
            row = [R.choice(R.choice((YES, YES, SOFT))[c]) for _ in range(R.randint(1, 4))]
            row.insert(R.randint(0, len(row)), R.choice(NO[c])); mixed.append("".join(x + R.choice(MARKS) for x in row).strip())
        every(f"{c}: a yes with a no anywhere in it is none", mixed, lambda t: words.verdict(t) is not True)
        every(f"{c}: and if it is short, it is a no", [t for t in mixed if len(words.clean(t)) < 9], lambda t: words.verdict(t) is False or c in SOLID and words.verdict(t) is None)
        # "why not" and "no problem" take only their own no away
        every(f"{c}: a no stays one in front of 'why not' and 'no problem'", [f"{n}{m}{f}" for n in NO[c] for f in FINE[c] for m in (", ", " ", ". ") if (c, n, f) != ("ca", "sí ja", "pots fer-ho")], lambda t: words.verdict(t) is False or c not in OLD and words.verdict(t) is None)         # "sí, ja pots fer-ho" is a yes. The newer languages may ask again as well: many of their noes are a doubt, "ได้หรือเปล่า"
        every(f"{c}: a yes stays one", [f"{YES[c][0]}, {f}" for f in FINE[c] if f not in (unsure := [*tongue.ALL.get(c, {}).get("unsure", []), *DOUBLE.get(c, "").split("|")])], lambda t: words.verdict(t) is True)
        every(f"{c}: and with words that can turn it around it is asked again", [f"{YES[c][0]}, {f}" for f in unsure if f] or [""], lambda t: words.verdict(t) is None)
        every(f"{c}: a yes is not stopped by one, and a stop is no yes", [(y, s) for y in YES[c] for s in STOP[c]], lambda x: not words.is_stop(x[0]) and words.is_stop(x[1]) and words.verdict(x[1]) is not True and words.verdict(f"{x[0]}, {x[1]}") is not True and words.verdict(f"{x[1]}, {x[0]}") is not True)
        # he speaks another language than the one that is set, or mixes two
        across = [R.choice((f"{y}, {n}", f"{n}, {y}", f"{y} {n}", f"{y}. {n}! {y}")) for a in LANGUAGES for b in LANGUAGES for y in YES[a] for n in R.sample(NO[b], 1) if n not in OWN.get(c, ())]
        across = across if c in OLD else R.sample(across, 3000)         # all of them in 32 languages take longer than a test may
        every(f"{c}: a yes of one language with a no of another is none", across, lambda t: words.verdict(t) is not True)
        every(f"{c}: nothing, marks and strange letters are no answer", ["", " ", "?!", "...", "\u200b", "\u0301", "\U0001f44d", "\u0000", "'", "\u00bf\u00a1", "\ud83d", "9" * 50, *["\u0434\u0430"] * ("\u0434\u0430" not in YES[c])], lambda t: words.verdict(t) is None and not words.is_stop(t))
        every(f"{c}: soft words alone are no yes", SOFT[c], lambda t: words.verdict(t) is not True)
    tongue.use("en")
    every("in doubt it is no yes", "You sure?|are you sure|you sure, delete it|wait, you sure|send it?|not sure|I can't confirm|cannot confirm|I wouldn't do it|do it later|yes and then open Paint|yes yes yes yes yes yes yes yes yes|don`t do it|don\u2018t send it|unsure|yesterday|surely you are joking|go".split("|"), lambda t: words.verdict(t) is not True)
    check("you sure? no", words.verdict("You sure? No!") is False and words.verdict("You sure? Yes.") is None)
    check("a no with something behind it is more than an answer", words.only_answer("no, stop") and words.only_answer("yes please") and not words.only_answer("No, delete the lamp order instead"))


def stops():
    # "non-stop" is not in here: "non, stop" is a French stop, and those are heard in every language
    keep = dict(en="don't stop|do not stop|never stop|stop the music|the bus stop|don't cancel it|stop and think|when does it stop|stop button|unstoppable|cancel the order|nonstop|stopwatch",
                de="hör nicht auf|nicht stoppen|stopp nicht|nicht abbrechen|halt das fest|Haltestelle|stopp die Musik", es="no pares|no canceles|para Ana|no para|para mañana|no te detengas", fr="n'arrête pas|ne t'arrête pas|arrête la musique|n'annule pas",
                pt="não para|não pare|para a Ana|não cancela|para amanhã", it="non fermarti|non smettere|ferma la musica|non annullare")
    for c in ONLY:
        tongue.use(c)
        every(f"{c}: these do not stop it", keep.get(c, "42").split("|"), lambda t: not words.is_stop(t) and words.called_off(t, "job") is None)
        theirs = sorted({s for d in tongue.ALL.values() for s in d["stop"]})
        every(f"{c}: the stop of every language", [f(s) for s in theirs if s not in ELSE.get(c, ()) for f in (str, lambda s: "".join(x if x == "\u00df" else x.upper() for x in s), lambda s: s + "!")], lambda t: words.is_stop(t) and words.called_off(t, "job") == "")
    tongue.use("en"); front = "no wait okay hey oh please uh um whoa shit well terp actually".split()
    behind = ["please", "now", "it", "right now", "immediately", "bro", "thanks", "everything", "stop"]
    every("en: a stop between any other small words", [" ".join([*R.choices(front, k=R.randint(0, 6)), R.choice(["stop", "cancel", "stop it", "abort"]), *R.choices(behind[:6], k=R.randint(0, 3))]) for _ in range(300)], words.is_stop)


def numbers():
    ones, tens = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), "twenty thirty forty fifty sixty seventy eighty ninety".split()
    name = lambda n: ones[n] if n < 20 else tens[n // 10 - 2] + (f" {ones[n % 10]}" if n % 10 else "")
    every("a number in a name is that number", [("invoice 42", "Invoice 42", 1), ("invoice 42", "Invoice 142", 0), ("invoice 42", "Invoice 142, issue 42", 0), ("invoice 42", "Invoice 42 of 2026-03-05", 1), ("invoice 42", "invoice_42_final", 1), ("version 2.2", "Version 2.3", 0),
                                                 ("invoice 42", "Invoice No. 142, issue 42", 0), ("invoice 42", "Invoice No 42, issue 142", 1), ("invoice 42", "Invoice number 142, issue 42", 0),
                                                 ("order B13", "Order C13", 0), ("order B13", "Order B13", 1), ("order B13", "Order B14, issue 13", 0), ("version 2.2", "Version 2_2", 1),
                                                 ("version 2 2", "Version 2.2.1", 0), ("2.2", "Version 2.2.1", 0), ("version 2.2.1", "Version 2.2.1 notes of 12 May", 1),
                                                 ("invoice 42", "Invoice 42 2026-03-05", 1), ("order B13", "Order B13 2025", 1), ("version 2", "Version 2 2025", 0),
                                                 ("invoice 42", "Invoice 42 2025", 1), ("order 42", "Order 42 2025", 1), ("room 2", "Room 2 2025", 0), ("version 2 2", "Version 2.2.2025", 0),
                                                 ("invoice 42", "Invoice_42_2026-03-05.pdf", 1), ("invoice 42", "Invoice 42, 2026-03-05.pdf", 1), ("invoice 42", "Invoice_142_2026-03-05.pdf", 0),
                                                 ("invoice 42", "Invoice 42 29/02/2028", 1), ("invoice 42", "Invoice 42 12/31/2026", 1), ("invoice 42", "Invoice 42 2026-02-29", 0),
                                                 ("version 2.2", "Version 2.2 2025", 0), ("version 2.2", "Version 2.2 2026-13-05", 0), ("version 2.2", "Version 2.2 2026-03/05", 0),
                                                 ("version 2.2", "Version 2.2.1_2026-03-05", 0), ("version 2.2", "Version 2.2.2026-03-05", 0), ("version 2.2", "Version 2.2 2028-02-29", 1),
                                                 ("version 2 2", "version 2 2 2025", 0), ("version 2 2", "Version 2.2 2026-03-05", 1),
                                                 ("version 2 2", "Version 2.2 notes of 12 May", 1), ("version 2.2", "Version 22", 0), ("budget 2025", "Budget Q3 2025", 1), ("budget 2025", "Budget 2026", 0), ("order B13", "Order B133", 0), ("rider42", "rider142", 0),
                                                 ("room 12", "open room 120 at 12", 0), ("the lease", "Lease 7", 1), ("page 2 of report 7", "Report 7, page 2", 1), ("invoice 42", "Invoice", 0)], lambda c: words.same_numbers(c[0], c[1], filename=True) == bool(c[2]))
    every("a dated name cannot stand in for a shorter control label",
          [("invoice 42", "Invoice 42 2025"), ("order B13", "Order B13 2025"), ("version2", "Version2_2025"),
           ("version 2.2", "Version 2.2 2028-02-29"), ("invoice 42", "Invoice 42 2026-03-05")],
          lambda c: words.same_numbers(c[0], c[0]) and not words.same_numbers(c[0], c[1]))
    every("0 to 99, with a space, a hyphen or in capitals", [(n, f(name(n))) for n in range(100) for f in (str, lambda t: t.replace(" ", "-"), str.upper)], lambda x: words.numbers(x[1]) == [str(x[0])])
    every("and among other words", range(100), lambda n: words.numbers(f"Add {name(n)} lamps, and {name(99 - n)} more.") == ["add", str(n), "lamps", "and", str(99 - n), "more"])
    # digits one after the other stay apart: a code and a phone number are no sum
    every("single digits one after the other", [[R.randint(0, 9) for _ in range(R.randint(2, 9))] for _ in range(100)], lambda d: words.numbers(" ".join(ones[x] for x in d)) == [str(x) for x in d])
    for t, want in {"twenty ten": "20 10", "ten one": "10 1", "nineteen one": "19 1", "twenty zero": "20 0", "thirty forty": "30 40", "twenty one two": "21 2", "fifty five five": "55 5", "twenty and one": "20 and 1", "half past ten thirty": "half past 10 30", "someone won": "someone won", "": ""}.items():
        check(f"numbers in {t!r}", " ".join(words.numbers(t)) == want, words.numbers(t))
    every("the same number written in another way is the same request", range(1, 100), lambda n: words.same_request(f"add {name(n)} lamps", f"Add {n} lamps.") and words.same_request(f"add {n} lamps", f"add {name(n)} lamps") and not words.heard_better(f"add {name(n)} lamps", f"add {n} lamps"))
    every("another number is another request", [(a, b) for a in range(1, 100) for b in R.sample(range(1, 100), 5) if a != b], lambda x: not words.same_request(f"add {x[0]} lamps", f"add {name(x[1])} lamps") and words.heard_better(f"add {name(x[0])} lamps", f"add {x[1]} lamps"))
    for (text, before), want in {("make it for", "4 lamps"): "make it four", ("make it for", ""): "make it for", ("change that to", "add six chairs"): "change that two", ("set it to too", "9"): "set it to two", ("send it to", "4 lamps"): "send it to", ("make it won", "a dozen"): "make it one", ("make it four", "3"): "make it four"}.items():
        check(f"the end of {text!r} after {before!r}", words.ended(text, before) == want, words.ended(text, before))
    # what the numbers of the other languages are worth
    count = dict(es="cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete dieciocho diecinueve veinte", de="null eins zwei drei vier fünf sechs sieben acht neun zehn elf zwölf dreizehn vierzehn fünfzehn sechzehn siebzehn achtzehn neunzehn zwanzig",
                 fr="zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept dix-huit dix-neuf vingt", pt="zero um dois três quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis dezessete dezoito dezenove vinte",
                 it="zero uno due tre quattro cinque sei sette otto nove dieci undici dodici tredici quattordici quindici sedici diciassette diciotto diciannove venti")
    round_ = dict(es="treinta cuarenta cincuenta sesenta setenta ochenta noventa cien", de="dreißig vierzig fünfzig sechzig siebzig achtzig neunzig hundert", fr="trente quarante cinquante soixante soixante-dix quatre-vingts quatre-vingt-dix cent", pt="trinta quarenta cinquenta sessenta setenta oitenta noventa cem", it="trenta quaranta cinquanta sessanta settanta ottanta novanta cento")
    for c in count:
        have = tongue.known(c).numbers; every(f"{c}: 0 to 20, and the tens to 100", [*enumerate(count[c].split()), *zip(range(30, 101, 10), round_[c].split())], lambda x: have.get(tongue.plain(x[1])) == x[0])


def takes_back():
    tongue.use("en")
    pairs = [("save the file", "don't save the file"), ("send it", "never send it"), ("open the file with me", "open the file without me"), ("play the song", "wait play the song"), ("close all tabs", "close all tabs except mail"), ("open the red one", "open the blue one instead")]
    every("a request that says the opposite is never the same one", [(a, b) for p in pairs for a, b in (p, p[::-1])], lambda x: not words.same_request(*x) and not words.truer(*x))
    pairs = [(f"{a} it", f"{b} it") for a, b in (x.split("/") for x in "mute/unmute lock/unlock check/uncheck install/uninstall like/unlike subscribe/unsubscribe select/deselect connect/disconnect move/remove do/undo".split())]
    pairs += [("turn the lamp on", "turn the lamp off"), ("scroll up", "scroll down"), ("zoom in", "zoom out"), ("sort it ascending", "sort it descending")]
    pairs += [("it does save", "it doesn't save"), ("it does save", "it doesnt save"), ("it should open", "it shouldn\u2019t open"), ("I can see it", "I cannot see it"),
              ("send it do not close it", "do not send it do not close it"), ("send it, do not close it", "do not send it, close it")]
    every("nor with one that only sounds like it", [(a, b) for p in pairs for a, b in (p, p[::-1])], lambda x: not words.same_request(*x))
    every("but another way to write it is", [("play some lofi", "play some lo-fi"), ("don't add forty lamps", "Don\u2019t add 40 lamps."), ("do not, uh, close it", "do not close it"), ("unmute the tab", "Unmute the tabs"), ("open the calendar", "open the calender")], lambda x: words.same_request(*x))
    tongue.use("de"); check("de: one no more of the same word", not words.same_request("schick es ab, mach es nicht zu", "schick es nicht ab, mach es nicht zu")); tongue.use("en")
    for c in tongue.ALL:
        tongue.use(c); n = tongue.ALL[c]["no"][0]; every(f"{c}: nor with a no of this language", ["Discord Zebra Kiwi", "Zebra Kiwi Lima Alpha"], lambda t: not words.same_request(t, f"{n} {t}") and not words.same_request(f"{n} {t}", t) and words.same_request(t, t.upper() + "!"))
    tongue.use("en")
    every("nothing and the same words are the same", ["", "open Paint", "Öffne Zürich"], lambda t: words.same_request(t, t.upper()))
    # said while a job runs: what is it that he wants now?
    back = {"Stop. Open Paint": "Open Paint", "cancel that and go home": "go home", "scratch that, open the calculator": "open the calculator", "no, forget the form": "", "actually, open the calculator instead": "open the calculator", "stop, stop, stop": "", "never mind": "", "don't bother": "", "stop, please": "", "that's wrong, stop": "", "no wait, stop, open Paint": "open Paint",
            "stop the music": None, "Stop . the music": None, "stop and think": None, "don't stop": None, "forget the milk": None, "stop, no, keep going": None, "scratch that, write stop to Sam": "write stop to Sam", "": None, "open Paint": None}
    for t, want in back.items(): check(f"while the form is being filled: {t!r}", words.called_off(t, "fill the form") == want, words.called_off(t, "fill the form"))
    check("while a question is open only a stop counts", words.called_off("scratch that, open Paint", asked=True) is None and words.called_off("stop, open Paint", asked=True) == "open Paint")
    check("stop, everybody", words.stops_all("stop everything") and words.stops_all("Stop everybody, open Paint") and not words.stops_all("stop") and not words.stops_all("stop, then cancel everything on Friday"))
    every("he goes on with something else", "No, the other one|No, just open the folder|No, Anna|wait, the blue one|actually make it five|sorry, Friday|no, five|no, at five|no, for Anna|no, Friday's".split("|"), words.instead)
    every("he does not", "no|no, leave it|no, don't open it|no, I'm on the phone|no, in a minute|no, that's the wrong one|no, keep it|No. No!|".split("|"), lambda t: not words.instead(t))
    every("wait, not that points back at the running job", ["Wait, not that.", "Wait, not that one.", "Wait, not this one."], lambda t: words.corrects(t) and words.goes_on("Open the first one.", t))
    every("this corrects what runs", "No, the other one|wait, the blue one|actually make it five|don't save it|but please do not press send|I meant Friday|not that one|no, five".split("|"), words.corrects)
    every("this does not", "no problem|no worries|not bad|no idea|not really|don't worry|don't forget the milk|open Paint|yes|no|".split("|"), lambda t: not words.corrects(t))


def letters():
    ones, tens = list(slips.ONES), list(slips.TENS)
    def name(n, and_=False):
        if n >= 1000: return name(n // 1000) + " thousand" + (" " + name(n % 1000, and_) if n % 1000 else "")
        if n >= 100: return ones[n // 100] + " hundred" + (" and " * and_ or " ") * bool(n % 100) + (name(n % 100) if n % 100 else "")
        return ones[n] if n < 20 else tens[n // 10 - 2] + (f"-{ones[n % 10]}" if n % 10 else "")
    kinds = lambda text, kind: [s.quote for s in slips.checks(slips.Letter(text), TODAY) if s.kind == kind]
    some = [n for n in [*range(0, 131), *R.sample(range(131, 1000), 60), *R.sample(range(1000, 1000000), 80), 1000, 100000, 999999] if not 1900 <= n < 2100]
    every("a number in words with the right one behind it", [f"We order {name(n, n % 2)} ({n:,}) lamps." for n in some], lambda t: not kinds(t, "sum"))
    every("and with a wrong one", [(n, n + R.choice((1, 10, 100))) for n in some if not 1799 <= n < 2100], lambda x: kinds(f"We order {name(x[0], x[0] % 2)} ({x[1]:,}) lamps.", "sum") == [f"{name(x[0], x[0] % 2)} ({x[1]:,})"])
    every("with a, with millions, and where it is only about", ["a hundred and twenty (120)", "a thousand and five (1,005)", "two million five hundred thousand (2,500,000)", "a million two thousand (1,002,000)", "three billion and one (3,000,000,001)", "two thousand million (2,000,000,000)", "Hundred and twenty (120)",
          "several thousand (4,000)", "several hundred and twenty (320)", "half a million (500,000)", "over a hundred (104)", "two and a half million (2,500,000)", "one point five million (1,500,000)", "2.5 million (2,500,000)"], lambda t: not kinds(f"We order {t} lamps.", "sum"))
    every("and the same with a wrong one", ["a hundred and twenty (130)", "a thousand and five (1,050)", "two million five hundred thousand (2,050,000)", "two million (200,000)"], lambda t: kinds(f"We order {t} lamps.", "sum") == [t])
    # amounts, the way different countries write them
    amounts = [R.randint(1, 10 ** R.randint(3, 11)) / 100 for _ in range(200)]
    ways = [lambda x: f"{x:,.2f}", lambda x: f"{x:,.2f}".translate(str.maketrans(",.", ".,")), lambda x: f"{x:,.2f}".translate(str.maketrans(",.", " ,")), lambda x: f"{x:,.2f}".replace(",", "'")]
    every("an amount is read the same however it is written", [(x, w(x)) for x in amounts for w in ways], lambda x: slips.value(x[1]) == x[0] and slips.value(f"€{x[1]}") == x[0] and slips.close(x[0], x[1]) and not slips.close(x[0] + .02, x[1]))
    every("and written again the way he did", [(x, w(y), w(x)) for x, y in zip(amounts, amounts[1:]) for w in ways if min(x, y) >= 1000], lambda x: slips.written(x[0], x[1] + " €") == x[2] + " €")
    sums = [(R.randint(2, 999), R.randint(2, 999)) for _ in range(60)]
    every("a sum that is right", [f"That is {a} {o} {b} = {r}." for a, b in sums for o, r in (("x", a * b), ("+", a + b), ("-", a - b)) if r > 0], lambda t: not kinds(t, "sum"))
    every("a sum that is wrong, and what it makes", [(a, b, o, r) for a, b in sums for o, r in (("x", a * b), ("+", a + b))], lambda x: [s.note for s in slips.checks(slips.Letter(f"That is {x[0]} {x[2]} {x[1]} = {x[3] + 3}."), TODAY)] == [f"= {x[3]}"])
    # a weekday with its whole date, in six languages
    form = dict(en="{w}, {d} {m} {y}", de="{w}, {d}. {m} {y}", fr="{w} {d} {m} {y}", es="{w}, {d} de {m} de {y}", pt="{w}, {d} de {m} de {y}", it="{w} {d} {m} {y}")
    for c, f in form.items():
        day = [datetime.date(2024, 1, 1) + datetime.timedelta(R.randrange(1500)) for _ in range(40)]
        write = lambda d, off=0: f.format(w=slips.DAYS[c].split()[(d.weekday() + off) % 7], d=d.day, m=slips.MONTHS[c].split()[d.month - 1], y=d.year)
        every(f"{c}: the right weekday", [write(d) for d in day], lambda t: not kinds(t + ".", "day"))
        every(f"{c}: the wrong weekday", [write(d, R.randint(1, 6)) for d in day], lambda t: kinds(t + ".", "day") == [t])
    every("a day that never comes", ["31 April 2027", "30 February 2027", "29 February 2027", "31. Juni 2027", "31 de septiembre de 2027"], lambda t: kinds(f"See you on {t}.", "day"))
    check("the 29th of February in a leap year", not kinds("See you on 29 February 2028.", "day"))
    every("nothing to say about an odd letter", ["", " ", "\n\n", "\u200b", "(", "= 5", "total", "() (5)", "2 x = 4", "\U0001f44d (3)", "0 x 0 = 0", "ten"], lambda t: not slips.checks(slips.Letter(t), TODAY))


try:
    for part in (yes_and_no, stops) if sys.argv[1:] else (yes_and_no, stops, numbers, takes_back, letters): part()
finally: tongue.use("en")
print(f"{len(bad)} failed" if bad else "all good"); sys.exit(1 if bad else 0)
