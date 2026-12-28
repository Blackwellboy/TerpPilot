"""Being read to: "read the next paragraph", "that again", "read from here", "how much is left", and "speak slower" as a setting that lasts.

    python lab/readalong_test.py        no sound, no window, no model. The voice, the pages and the text boxes are pretend ones
"""
from here import LAB, ROOT, SCRATCH
import re, sys, tempfile, threading, time, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import access, choices, gaming, listen, parts, pc, privacy, readalong, reflex, speech, words
bad, clock = [], time.perf_counter
parts.FILE, parts.NOW = Path(tempfile.mkdtemp()) / "setup.toml", None            # nobody's own setup is touched


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else more, flush=True)
    bad.append(what) if not ok else None
def until(f, wait=8):
    end = clock() + wait
    while not (x := f()) and clock() < end: time.sleep(.01)
    return x
def trouble(do, *a):
    try: return f"no trouble, but {do(*a)!r}"
    except pc.Trouble as e: return str(e)


# ---- his words -------------------------------------------------------------------
read = lambda **k: dict(do="listen", act="read", **{"from" if a == "from_" else a: b for a, b in k.items()})
ANY = {"Read what is selected.": read(from_="marked"), "read me what I have highlighted": read(from_="marked"), "can you read the selected text out loud": read(from_="marked"), "read the selection": read(from_="marked"),
       "Read from here.": read(from_="here"), "read from the cursor": read(from_="here"), "start reading from here": read(from_="here"), "read from where the cursor is": read(from_="here"), "read on from here": read(from_="here"),
       "read the next paragraph": read(to="next paragraph"), "Read me the previous paragraph, please.": read(to="previous paragraph"), "read this paragraph": read(to="this paragraph"), "read the last sentence": read(to="last sentence"), "read the next sentence": read(to="next sentence")}
LATER = {"read that again": read(to="again"), "read it once more": read(to="again"), "read that sentence again": read(to="last sentence"), "read that paragraph again": read(to="again paragraph"), "repeat that sentence": read(to="last sentence"), "how much is left?": dict(do="listen", act="left", aloud=True),
         "how much is left to read": dict(do="listen", act="left", aloud=True), "how much longer is it" : None, "how far along are we": dict(do="listen", act="left", aloud=True), "next paragraph": read(to="next paragraph"), "go back a sentence": read(to="previous sentence"), "read it from the beginning": read(from_="start"), "read the last paragraph": read(to="previous paragraph")}
ONLY = {"pause": dict(do="listen", act="stop"), "say that again": read(to="again"), "skip this paragraph": read(to="next paragraph"), "skip that sentence": read(to="next sentence")}
plain = reflex.plain
for t, want in ANY.items(): check(t, readalong.asks(plain(t)) == want, readalong.asks(plain(t)))
for t, want in LATER.items():
    check(f"after a reading: {t}", readalong.asks(plain(t), since=20) == want, readalong.asks(plain(t), since=20)); check(f"not without one: {t}", readalong.asks(plain(t)) is None, readalong.asks(plain(t)))
for t, want in ONLY.items(): check(f"while it reads: {t}", readalong.asks(plain(t), True, 0) == want and (t.startswith("skip") or not readalong.asks(plain(t), since=20)), readalong.asks(plain(t), True, 0))
check("without a window there is no cursor", not readalong.asks("read from here", there=False) and not readalong.asks("read what is selected", there=False))
SPEAK = {"Speak slower.": dict(speed="slower"), "read slower": dict(speed="slower"), "talk a bit faster please": dict(speed="faster", by="little"), "speak much slower": dict(speed="slower", by="much"), "can you speak more slowly": dict(speed="slower"), "talk slower from now on": dict(speed="slower"),
         "Speak louder": dict(loud="louder"), "talk quieter": dict(loud="quieter"), "speak up": dict(loud="louder"), "talk more quietly": dict(loud="quieter"), "turn your voice down": dict(loud="quieter"), "you talk too fast": dict(speed="slower"), "you're speaking way too slow": dict(speed="faster", by="much"),
         "your voice is too quiet": dict(loud="louder"), "speak at normal speed": dict(speed="normal"), "talk at your normal volume": dict(loud="normal"), "back to your normal speed": dict(speed="normal"), "speak normally": dict(speed="normal", loud="normal"), "speak at 80 percent": dict(speed=80), "talk at a hundred and twenty percent speed": dict(speed=120),
         "set your volume to fifty percent": dict(loud=50), "talk twice as fast": dict(speed=200), "speak at half speed": dict(speed=50), "make your voice louder": dict(loud="louder")}
for t, want in SPEAK.items(): check(t, readalong.voice(plain(t)) == want, (plain(t), readalong.voice(plain(t)))); check(f"no way of listening is meant: {t}", words.mode(t) in (None, "back") and not words.is_stop(t), words.mode(t))
for t, want in {"slower": dict(speed="slower"), "a bit faster": dict(speed="faster", by="little"), "slow down": dict(speed="slower"), "speed up a bit": dict(speed="faster", by="little"), "normal speed": dict(speed="normal")}.items():
    check(f"while it reads: {t}", readalong.voice(t, True) == want, readalong.voice(t, True)); check(f"else that is the video or the scrolling: {t}", readalong.voice(t) is None)
ALIKE = """I read the next paragraph|read the next chapter of my book tomorrow|I will read from here|read|read this|read the next email|read the last message|read that word by word|read what he selected for the team|did you read what is selected|the next paragraph is too long|delete the next paragraph
the last sentence|read the headings|how much is left on my disk|how much money is left|how much time is left on the timer|what is left|louder|quieter|turn it up|volume up|speak to Anna slower next time|he should talk slower|talk to Marlo louder|scroll slower|scroll down slower|play it slower|speak|talk faster than him
speak at the meeting|talk at 5 percent of the people|set the volume to 50 percent|make it louder|you're too slow|you talk too much|read faster books|don't read that again|don't speak slower|why do you talk so fast|read the selected emails to Anna|pause the video|continue shopping|read each step|say every step out loud|back to normal|back to normal speed
he said speak louder|speak louder when I say so|read it from the top of the list|from the start|read from here to the end of June|read the next sentence and delete it|normal|over the last sentence|skip the intro|the volume of your voice""".replace("\n", "|").split("|")
for t in ALIKE: got = readalong.asks(plain(t), since=20) or readalong.voice(plain(t)); check(f"left alone: {t}", not got, got)
check("it reads on after these", all(readalong.on_after(t) for t in ("slower", "speak louder", "how much is left")) and not any(readalong.on_after(t) for t in ("who is that", "read that again", "stop")))

# ---- how much slower ---------------------------------------------------------------
L_ = readalong.level
check("steps", [L_(100, "slower"), L_(100, "faster"), L_(100, "faster", "little"), L_(100, "slower", "much")] == [85, 120, 110, 65], [L_(100, "slower"), L_(100, "faster"), L_(100, "faster", "little"), L_(100, "slower", "much")])
check("never past the ends", L_(55, "slower", "much") == 50 and L_(290, "faster") == 300 and L_(24, "quieter", "", 100, readalong.LOUD) == 20 and L_(100, "1e999") == 300)
check("normal is no number of its own", L_(150, "normal") is None and L_(150, 100) is None and L_(90, 100, "", 112) is None)
for odd in ("soon", "nan", -5, 0, [], {}):
    try: check(f"no speed: {odd!r}", False, L_(100, odd))
    except ValueError: check(f"no speed: {odd!r}", True)

# ---- places --------------------------------------------------------------------------
BLOCKS = [(True, "Opening day"), (False, "The doors opened at seven. Nobody came until nine that day. That receipt still hangs behind the bar."),
          (True, "What it costs"), (False, "Rent is the largest cost by far. Beans come second every month."), (False, "We raised the price once, in March."), (False, "A second shop opens in June. It will be smaller than this one.")]
book = lambda last=0, at=None: (lambda b: (setattr(b, "last", last), setattr(b, "at", last if at is None else at), b)[2])(listen.Book("Coffee", "http://x/", BLOCKS))
b = book(); check("a heading belongs to what is below it", readalong.units(b) == [0, 4, 7, 8] and len(b.rows) == 10, (readalong.units(b), b.rows))
for (last, at, way, going), want in {(2, 2, "next paragraph", False): (4, 7), (2, 2, "next paragraph", True): (4, 10), (5, 5, "previous paragraph", False): (0, 4), (0, 0, "previous paragraph", False): None, (9, 10, "next paragraph", False): None, (6, 7, "next paragraph", False): (7, 8),
                                     (5, 6, "last sentence", False): (5, 6), (5, 5, "last sentence", True): (4, 10), (0, 0, "last sentence", True): (0, 10), (5, 6, "next sentence", False): (6, 7), (5, 6, "previous sentence", False): (4, 5), (0, 1, "previous sentence", False): None, (9, 0, "last sentence", False): (9, 10),
                                     (5, 5, "again", True): (4, 10), (9, 0, "again", False): (8, 10), (5, 6, "again paragraph", False): (4, 7), (5, 5, "this sentence", False): (5, 6)}.items():
    got = readalong.goto(book(last, at), way, going); check(f"sentence {last}{'' if at != last else ', half said'}, {way}{', the page goes on' * going}", got == want, got)
b = book(5, 6); b.span = 4, 6; check("again is what he asked for alone", readalong.goto(b, "again") == (4, 6))
text = "Dear Anna,\r\n\r\nThe van is late. It comes on Friday. Please tell Marlo.\r\n\r\nBest wishes from the shop"; P = listen.Listen.paragraphs
def at(mark, after=False):
    n = text.index(mark) + len(mark) * after; blocks, k, letters = readalong.around(text[:n], text[n:], P); one = listen.Book("Letter", "", blocks); return one, *readalong.sentence(one, k, letters)
one, this, last = at("comes on"); check("the cursor in the middle of a sentence", one.rows[this] == one.rows[last] == "It comes on Friday.", (this, last, one.rows))
one, this, last = at("It comes"); check("in front of one: that is this, and the last one is before it", (one.rows[this], one.rows[last]) == ("It comes on Friday.", "The van is late."), (this, last))
one, this, last = at("Marlo.", True); check("behind the last word of a paragraph", one.rows[last] == "Please tell Marlo.", (this, last, one.rows))
one, this, last = at("the shop", True); check("at the very end", one.rows[last] == "Best wishes from the shop." or one.rows[last] == "Best wishes from the shop", (this, last, one.rows))
one, this, last = at("\r\nBest"); check("on an empty line", (one.rows[this], one.rows[last]) == ("Best wishes from the shop", "Please tell Marlo."), (this, last))
one, this, last = at("Dear"); check("at the very start", (this, last) == (0, 0))
check("nothing at all", readalong.around("", "", P) == ([], 0, -1))
page_text = "Home\nShop\nLog in\n" + "The first paragraph of this page is long enough to be one that people read.\nAnother paragraph that is long enough follows it here, with a full stop.\nA third one ends the page, and it is as long as the others are."
n = page_text.index("Another"); blocks, k, _ = readalong.around(page_text[:n], page_text[n:], listen.article, False); check("a page from what is in view: no menus, and the place is right", k == 2 and len(blocks) == 4 and (False, "Home") not in blocks and blocks[k][1].startswith("Another"), (k, blocks))
b = book(4, 4); check("how much is left", readalong.left(b, 10, .3) == "About 2 minutes, 3 paragraphs. 40 percent is done." and readalong.left(b, 10, 2.9).startswith("Less than a minute") and readalong.left(b, 10, 1, False).startswith("3 paragraphs"), readalong.left(b, 10, .4))
check("nothing is left", readalong.left(book(9, 0), 10, 3).startswith("Nothing"))

# ---- reading, with a pretend voice of 40 words a second ----------------------------------
class Voice:
    kind, want, engine = "local", None, None
    def __init__(s, h): s.h, s.said = h, []
class Host:
    live, said = True, ""
    def __init__(s):
        s.data, s.quiet, s.known, s.pushed, s.addons, s.secret = Path(tempfile.mkdtemp()), False, [], [], {}, 0
        s.s = types.SimpleNamespace(active=None, pending=None, speaking=False, playing=0.0, wrote=0.0, raw="", recent=[], rest=None, terppilot=types.SimpleNamespace(guest=None), ears=types.SimpleNamespace(model=None, talking=False, failed=None))
        s.v = s.s.voice = Voice(s); s.server = types.SimpleNamespace(session=None)
        s.choices = choices.Choices.__new__(choices.Choices)
        s.choices.one, s.choices.server, s.choices.good = threading.Lock(), s.server, {}
        s.listen = listen.Listen(s)
    def say(s, t, exact=False): s.v.said.append(t); threading.Thread(target=s.go, args=(t.split(),), daemon=True).start()
    def go(s, all_):
        time.sleep(.03); s.s.speaking = s.s.playing = True
        for n in range(len(all_)):
            if s.quiet: break
            s.listen.heard(" ".join(all_[:n + 1])); time.sleep(.025)
        s.s.speaking = False; time.sleep(.05); s.s.playing = 0.0
    def know(s, t): s.known.append(t)
    def private(s): s.secret += 1
    def log(s, *a, **k): pass
    def push(s, **m): s.pushed.append(m); m["t"] == "own voice" and choices.Choices.tune(s.choices, **{k: m[k] for k in ("speed", "loud") if k in m})
class Win:
    """A page or a document, with a cursor in it."""
    def __init__(s, web=True, id=5, url="http://x/", rows=()):
        s.at, s.url, s.title, s.rows, s.reads = dict(window_id=id), url, "Coffee", {n: r for n, r in enumerate(rows)}, 0
        if web: s.tap = 1
    def read(s): s.reads += 1; return s
listen.PACE = listen.USUAL = 60; gaming.closed = lambda *_: None; listen.Listen.tube = lambda self, window: getattr(window, "video", False)
H = Host(); L = H.listen; web = Win(); rows = book().rows
def opens(window): b = book(); b.hwnd, b.url = window.at["window_id"], window.url; return b
L.open = opens; serve = lambda window=web, **k: L.serve(read(**k), window); said = lambda: " ".join(H.v.said); over = lambda: until(lambda: not L.reading)
def fresh(): H.quiet = True; L.pause(); time.sleep(.15); H.quiet = False; H.v.said.clear(); H.s.speaking, H.s.playing = False, 0.0
quick = lambda t, window=web: L.quick(plain(t), window)
for t in ("Read this web page aloud for me.", "Can you read aloud this article?", "Read out loud the entire story.", "Read me the whole webpage."):
    check(t, quick(t) == read() and not quick(t, Win(False)), quick(t))
for t in ("Read this web page and tell me the main point.", "Read the article about speaking aloud."):
    check(f"not the whole page: {t}", not quick(t), quick(t))
H.goal = "Could you read this page and tell me the main point?"
H.asked = reflex.parts(reflex.gist(H.goal))[0]
check("the question needs a model, not the whole page read out", not quick(H.asked), quick(H.asked))
for g in ("In the News tab. Read this web page aloud.", "In the other window. Read this web page aloud.", "On the News tab. Read this web page aloud.", "In Chrome. Read this web page aloud.", "In the News tab. Read this web page aloud. Bye."):
    H.goal, H.asked = g, reflex.parts(reflex.gist(g))[0]
    check(f"another tab or window before the sentence: {g}", not quick(H.asked), quick(H.asked))
H.goal, H.asked = "Gotcha. Read this web page aloud.", "Read this web page aloud."
check("harmless chatter before the sentence still works", quick(H.asked) == read(), quick(H.asked))
H.goal, H.asked = "Open the News tab", "Read this web page aloud."
check("a stale earlier goal does not block reading the page in front", quick(H.asked) == read(), quick(H.asked))
for g in ("In the News tab. Read from here.", "In the other window. Read what is selected."):
    H.goal, H.asked = g, reflex.parts(reflex.gist(g))[0]
    check(f"other place before readalong: {g}", not quick(H.asked), quick(H.asked))
H.goal, H.asked = "", "Read what is selected in the News tab."
check("other place behind readalong", not quick(H.asked), quick(H.asked))
vid = Win(); vid.video = True; H.goal, H.asked = "In the News tab. Summarize this video.", "Summarize this video."
check("other place before video summary", not quick(H.asked, vid), quick(H.asked, vid))
H.goal = ""
for t, ok in (("Read the web page in the News tab.", False), ("Read this page in the other tab.", False), ("Read the article on that page.", False), ("Read the web page in Chrome.", False), ("Read the web page in the News tab. Bye.", False),
              ("Read the page in the News tab. Thank you for watching.", False), ("Read the page in the browser.", False), ("Read the page in the active tab.", False), ("Read the article there.", False), ("Read the page in ten minutes.", False),
              ("Read this web page. Bye.", True), ("Read this web page, please.", True), ("Uh, could you please read this article to me now, thanks?", True), ("Read the whole page out loud. Thank you for watching.", True),
              ("Read this web page aloud, Terp", True), ("Read this web page aloud right now", True), ("Read this web page aloud quickly", True), ("Read this web page aloud, Terp.", True)):
    H.asked = t
    check(f"{'the page in front' if ok else 'more than the page in front, so the model reads it'}: {t}", bool(quick(t)) == ok, quick(t))
H.asked = ""
one = Win(); one.doc, one.title = object(), "Set up the coffee app - Example"
key, pem, long = "sk-proj-" + "a1B2c3D4" * 5, "\n".join(("-----BEGIN" + " PRIVATE KEY-----", "MIIEvQIBADANBg" * 5, "kqhkiG9w0BAQEF" * 5, "-----END" + " PRIVATE KEY-----")), "The app asks for a name first, then for the shop. " * 6
listen.whole, listen.main, was = lambda _: f"{long}\n\nThe secret one is hunter-under-test here. Then put API_KEY={key} into the file.\n\nYour verification code is 987654.\nAuthorization: Bearer  MADE_UP_ONLY_123456\nThe copied one is BLUE\u00a0MARKER.\n{pem}\n\n{long}", lambda _: [], (listen.whole, listen.main)
privacy.typed.update(("hunter-under-test", "BLUE MARKER"))
got = " ".join(listen.Listen.open(L, one).rows); listen.whole, listen.main = was; privacy.typed.clear()
check("a page read aloud leaves out what he typed into a password box, and keys", not re.search(r"hunter|sk-proj|987654|MADE_UP|MARKER|MIIE|kqhki", got) and privacy.GONE in got, got)
check("and nothing else of it", got.count("then for the shop.") == 12 and "into the file." in got, got)
split_page = (f"{long}\n\nYour verification code is:\n825914\nEnter this code on the sign-in screen within ten minutes to finish signing into your account.\n\n"
              f"Authorization: Bearer\nMADE_UP_SPLIT_123456\nUse that header for the staging API when Priya tests the bakery checkout.\n\n"
              f"Authorization: Bearer MADE_UP_HALF1_\nHALF2_789012\nKeep that token private on the staging server.\n\n"
              f"Your verification code is:\ufffc734819. Keep it away from shared screens.\n"
              f"Authorization: Bearer\ufffcMADE_UP_FFFC1_123456 is valid for one hour.\n"
              f"Authorization: Bearer \ufffc MADE_UP_FFFC2_123456 is valid for one hour.\n"
              f"Authorization: Bearer MADE_UP_\ufffcFFFC3_123456 is valid for one hour.\n"
              f"Your verification code is:\n\ufffc\n619204\nTom checks the counter before opening each morning.\n\n"
              f"554433\nis your verification code for the bakery portal today.\n\n"
              f"Your password is:\nTulip 4 garden.\n\n"
              f"4242 4242\n4242 4242\n\n"
              f"-----BEGIN\nPRIVATE KEY-----\nMIIEvQIBADANBg\n-----END PRIVATE KEY-----\n\n"
              f"Mia is at the front desk when the doors open at seven.\n\n{long}")
listen.whole, listen.main = lambda _: split_page, lambda _: []
sb = listen.Listen.open(L, one); listen.whole, listen.main = was
sgot = " ".join(sb.rows)
check("split codes, split bearer values and U+FFFC secrets are hidden before Book", not re.search(r"825914|734819|619204|554433|Tulip|4242|MIIE|MADE_UP|HALF1|HALF2|FFFC", sgot) and sb.head("825914") is None and sb.head("619204") is None and privacy.GONE in sgot, (sgot, sb.heads))
check("split-secret page keeps ordinary sentences around them", "Priya tests the bakery checkout." in sgot and "Tom checks the counter" in sgot and "front desk when the doors open at seven." in sgot, sgot)
for item, hidden in (("Your verification code\nis:\n723951", "723951"), ("Your verification code is:\n723\n951", "723|951"),
                     ("Your password is:\nTulip\n451", "Tulip|451"), ("Your password\nis:\nTulip451", "Tulip451"),
                     ("Your verification code\nis:\n7\n2\n3\n9\n5\n1", "[723951]")):
    listen.whole, listen.main = lambda _: long + "\n" + item + "\n" + long, lambda _: []
    split = " ".join(listen.Listen.open(L, one).rows)
    listen.whole, listen.main = was
    check("a label, separator and value on separate rows stay private", not re.search(hidden, split) and "shop" in split, item)
check("an ordinary sentence after the split value stays readable",
      listen.across(["Your verification code", "is:", "723951. Keep this sentence."])[-1] == privacy.GONE + ". Keep this sentence.")
check("ordinary columns are unchanged", listen.across(["Postcode", "is:", "4000"]) == ["Postcode", "is:", "4000"])
t_body = Win(); t_body.doc, t_body.title = object(), "Your verification code is: - Example"
listen.whole, listen.main = lambda _: f"991122. Keep this message private on your desk.\n{long}", lambda _: []
tb0 = listen.Listen.open(L, t_body); listen.whole, listen.main = was
check("code split between title and first body row is hidden", "991122" not in " ".join(tb0.rows) and privacy.GONE in " ".join(tb0.rows), tb0.rows[:3])
for label, ws in (("double space", "  "), ("no-break space", "\u00a0"), ("tab", "\t"), ("ideographic space", "\u3000")):
    t_win = Win(); t_win.doc, t_win.title = object(), f"Authorization: Bearer{ws}MADE_UP_TITLE_123456 - Example - Google Chrome"
    listen.whole, listen.main = lambda _: f"{long}\n\n{long}", lambda _: []
    tb = listen.Listen.open(L, t_win); listen.whole, listen.main = was
    check(f"title hides Bearer after {label}", "MADE_UP_TITLE" not in tb.title and "MADE_UP_TITLE" not in " ".join(tb.rows) and privacy.GONE in tb.title, (tb.title, tb.rows[:2]))
ordinary = (f"Prices and fixtures for 2026\n\nCoffee costs $4.20, a grinder costs $1,299.00, and the budget is $4000 or €1999 for the cafe.\n"
            f"Call the ticket office on 305 555 0142\nThe 2023 season tickets include all home matches on 2026-12-27 and 27/12/2026.\n"
            f"Office line +61 7 3000 4000\n3000 4001 is the backup reception desk, or ring 0412 345 678.\n"
            f"Football results: Arsenal 2-1 Chelsea, Liverpool 3-0 Everton, and the final score was 104-98 after 14-10 at half-time.\n"
            f"The developers reviewed the source code.\nIn 2026 the team shipped faster builds.\n"
            f"Posted on 2026-05-04\nStrong passwords keep your account safe when signing in from shared computers.\n\n"
            f"Code\n4000 — Basel central business district covers the main post office and surrounding streets.\n"
            f"Error code 404 means the requested web page could not be found on the server.\n"
            f"Postcode 4000 is used across central Basel, and postcode 4001 covers post office boxes.\n")
listen.whole, listen.main = lambda _: ordinary, lambda _: []
ob = listen.Listen.open(L, one); listen.whole, listen.main = was
ogot = " ".join(ob.rows)
check("ordinary page keeps prices, phones, dates, scores and code tables", privacy.GONE not in ogot and all(w in ogot for w in ("$4.20", "$1,299.00", "$4000", "305 555 0142", "2023", "2026-12-27", "27/12/2026", "+61 7 3000 4000", "3000 4001", "0412 345 678", "2-1", "3-0", "104-98", "14-10", "In 2026", "2026-05-04", "Error code 404", "Postcode 4000", "4000 — Basel")), ogot)
yt, seen_yt, was_yt = Win(), [], (L.script, L.ask)
yt.url, yt.title = "https://www.youtube.com/watch?v=abcdefghijk", "Authorization: Bearer\u00a0MADE_UP_YT_99 - YouTube"
L.script, L.ask = lambda window: "transcript", lambda q, *a: (seen_yt.append(q), "ok")[1]
L.about(dict(ask="short version"), yt)
check("YouTube video title hides Bearer after no-break space", "MADE_UP_YT" not in seen_yt[-1] and privacy.GONE in seen_yt[-1], seen_yt[-1])
yt.title = "Secret code 1234 walkthrough - YouTube"; L.about(dict(ask="short version"), yt)
check("ordinary YouTube video title stays intact", "Secret code 1234 walkthrough" in seen_yt[-1], seen_yt[-1])
L.script, L.ask = was_yt
serve(); over(); check("the whole page", said() == " ".join(rows), said())
fresh(); serve(to="last sentence"); over(); check("the last sentence, and only that", said() == rows[9], said())
fresh(); serve(to="previous paragraph"); over(); check("the paragraph before", said() == rows[7], said())
fresh(); serve(to="previous paragraph"); over(); check("and the one before that, with its heading", said() == " ".join(rows[4:7]), said())
fresh(); serve(to="again"); over(); check("that again", said() == " ".join(rows[4:7]), said())
fresh(); serve(to="next paragraph"); over(); serve(to="next paragraph"); over(); check("next, and next", said() == " ".join(rows[7:10]), said())
check("after the last one it says so", trouble(lambda: serve(to="next paragraph")) == "that was the last one")
check('"next paragraph" goes on from there', quick("next paragraph") == read(to="next paragraph") and quick("go on") == read(from_="on"))
fresh(); serve(to="previous paragraph"); over(); fresh(); L.serve(read(from_="on"), web); over(); check("go on after one paragraph: the rest of the page", said() == " ".join(rows[8:10]), said())
fresh(); serve(); until(lambda: len(H.v.said) == 2 and L.voice); serve(to="previous paragraph"); H.quiet = True; time.sleep(.1); H.quiet = False; n = len(H.v.said); over(); check("while it reads the page, a step back goes on to the end", H.v.said[-1].endswith(rows[9]) and len(H.v.said) > 2, H.v.said)
def cuts(text, then=None):
    """He says something while it reads. Gives whether it read on, and what it said then."""
    fresh(); serve()
    check("the second sentence is underway", until(lambda: len(H.v.said) == 2 and len(L.voice.split()) > 4), text)
    H.quiet = True; H.s.raw, H.s.recent, H.s.wrote = text, [("user", text)], clock()
    check("speech was interrupted before dispatching the next command", until(lambda: L.cut and not H.s.playing), text)
    H.quiet = False; n, place = len(H.v.said), L.book.at
    out = then and then(); time.sleep(.2); until(lambda: len(H.v.said) > n or not L.reading); return out, L.reading, place, H.v.said[n:]
out, on, place, more = cuts("Read slower.", lambda: L.serve(dict(quick("read slower")), web)); check('"read slower" in between: it says so, and goes on where he cut in', out == "Okay, slower." and on and rows[place] in more[0], (out, on, place, more)); over()
out, on, place, more = cuts("How much is left?", lambda: L.serve(dict(quick("how much is left")), web)); check('"how much is left": told, and it goes on', "paragraph" in out and on and more, (out, on, more)); over()
out, on, place, more = cuts("Pause reading.", lambda: (L.serve(quick("pause reading"), web), L.book.at)); check("pause keeps the place he cut in at, and does not count it twice", out[1] == place and not on and not more, (out, on, place, more))
check("go on, after the pause", quick("go on") == read(from_="on") and quick("Continue.") == read(from_="on")); fresh(); L.serve(quick("go on"), web); over(); check("from the sentence that was cut off", said() == " ".join(rows[place:]), said())
L.book.at = 5; L.book.when = time.monotonic(); H.s.rest = dict(at=time.time() + 5, text="It rains tomorrow in Oslo.", after=""); check('"go on" is about what it was saying since', not quick("go on")); H.s.rest = None
H.s.pending = 1; check("and never while a question is open", not quick("go on")); H.s.pending = None
check("nor when a button is called that", not quick("continue", Win(rows=[dict(label="Continue", role="Button")]))); w_ = Win(); w_.video = True; check("nor over a video", not quick("continue", w_))
L.book.when -= 1000; check("nor a quarter of an hour later", not quick("go on") and not quick("read that again") and not quick("next paragraph"))

# ---- his cursor, and what he marked ------------------------------------------------------
def cursor(mark, box=True, sure=True): n = text.index(mark); L.cursor = lambda window: (L.look(window), (text[:n], text[n:], (sure, box)))[1]
doc = Win(False, 9); real = L.cursor
for mark, way, want in (("comes on", dict(from_="here"), "It comes on Friday. Please tell Marlo. Best wishes from the shop"), ("comes on", dict(to="this sentence"), "It comes on Friday."), ("comes on", dict(to="this paragraph"), "The van is late. It comes on Friday. Please tell Marlo."), ("It comes", dict(to="last sentence"), "The van is late."),
                        ("comes on", dict(to="next paragraph"), "Best wishes from the shop"), ("comes on", dict(to="previous paragraph"), "Dear Anna,"), ("\r\nBest", dict(to="next paragraph"), "Best wishes from the shop")):
    L.book = None; cursor(mark); fresh(); serve(doc, **way); over(); check(f"in a document, the cursor at {mark.strip()!r}: {way}", said() == want, said())
check("two minutes later the cursor counts again", L.stays(L.book, doc) and not (setattr(L.book, "when", L.book.when - 200) or L.stays(L.book, doc))); check("in another window as well", not L.stays(opens(web), doc) and not L.stays(opens(web), Win(url="http://y/")) and L.stays(opens(web), web))
A, B, C = "The pond was still. It is deep.", "The ridge was dry.", "The park was full."
for where, typed, ways in (("on the empty line behind what he wrote", f"{A}\r\n{B}\r\n|", {"previous paragraph": [B], "previous sentence": [B], "last sentence": [B], "this paragraph": [B]}), ("on an empty line between two", f"{A}\r\n{B}\r\n|\r\n{C}", {"previous paragraph": [B], "previous sentence": [B], "next paragraph": [C], "next sentence": [C]}),
                           ("on an empty line above the first", f"|\r\n{A}\r\n{B}", {"next paragraph": ["The pond was still.", "It is deep."], "next sentence": ["The pond was still."]}),
                           ("behind the last word and a space", f"{C}\r\n{A} |\r\n{B}", {"this paragraph": ["The pond was still.", "It is deep."], "previous paragraph": [C], "next paragraph": [B], "this sentence": ["It is deep."], "previous sentence": ["It is deep."], "next sentence": [B]})):
    L.cursor = lambda window: (*typed.split("|"), (True, True))
    for way, want in ways.items(): L.book = None; one, i, j = L.part("", way, doc, False); check(f"{where}: {way}", one.rows[i:j] == want, one.rows[i:j])
L.book = None; cursor("Dear"); check("nothing before the first one", trouble(lambda: serve(doc, to="previous paragraph")) == "there is nothing before the cursor"); check("nothing read yet", trouble(lambda: serve(doc, to="again")) == "I have not read anything yet")
H.addons["system"] = types.SimpleNamespace(selected=lambda window: "Rent is due.\nCall Ben."); fresh(); H.secret = 0; serve(doc, from_="marked"); over(); check("what he marked, and it stays out of the logs", said() == "Rent is due. Call Ben." and H.secret, said())
fresh(); serve(doc, to="again"); over(); check("that again: all of it", said() == "Rent is due. Call Ben.", said()); cursor("comes on"); check("after that the next paragraph is the one behind the cursor", not L.stays(L.book, doc))
fresh(); serve(Win(False, 33), to="again"); over(); check("switching windows alone still allows repeat", said() == "Rent is due. Call Ben.", said())
H.addons["system"].selected = lambda window: ""; check("nothing marked", "nothing is selected" in trouble(lambda: serve(doc, from_="marked")))
fresh(); other_doc = Win(False, 44)
check("a new empty selection", "nothing is selected" in trouble(lambda: serve(other_doc, from_="marked")))
for again in ("again", "again paragraph"):
    check("a failed selection must not repeat the previous text", "selection" in trouble(lambda: serve(other_doc, to=again)) and not L.reading and not said(), said())
H.addons["system"].selected = lambda window: "Paper flowers."
serve(other_doc, from_="marked"); over(); fresh(); serve(other_doc, to="again"); over()
check("a successful new selection can be repeated", said() == "Paper flowers.", said())
H.addons["system"].selected = lambda window: ""
for what, row in dict(password=dict(role="Edit", label="Password", focused=True, is_password=True), hidden=dict(role="Edit", label="", focused=True, is_password=True), code=dict(role="Edit", label="Security code", focused=True), card=dict(role="Edit", label="Card number", focused=True)).items():
    for way in (dict(from_="here"), dict(from_="marked"), dict(to="this sentence")): fresh(); check(f"never out of a box like that: {what}, {way}", "secret" in trouble(lambda: serve(Win(rows=[row]), **way)) and not H.v.said)
gaming.closed = lambda *_: "that window is private"; shut = Win(); fresh(); check("never a window he keeps private, and it is not even read", all("private" in trouble(lambda: serve(shut, **way)) for way in (dict(from_="here"), dict(from_="marked"), dict(to="this paragraph"))) and not shut.reads and not H.v.said); gaming.closed = lambda *_: None
import page
class Closed(Win):
    def read(s): raise page.Private("that site is private")
check("nor a private site", "private" in trouble(lambda: serve(Closed(), from_="here")) and "private" in trouble(lambda: serve(Closed(), from_="marked"))); check("no window", "no window" in trouble(lambda: serve(None, from_="here")))

# the text pattern of Windows, as a stand-in: a range is two places in one text, a cursor is one without length
class Range:
    def __init__(s, t, a, b): s.t, s.e = t, [a, b]
    def Clone(s): return Range(s.t, *s.e)
    def GetText(s, n): return s.t[s.e[0]:s.e[1]]
    def CompareEndpoints(s, mine, other, its): return s.e[mine] - other.e[its]
    def MoveEndpointByRange(s, mine, other, its): s.e[mine] = other.e[its]
class List:
    def __init__(s, *x): s.x, s.Length = x, len(x)
    def GetElement(s, n): return s.x[n]
class Text:
    def __init__(s, t, sel=None, seen=None): s.t, s.sel, s.seen, s.DocumentRange = t, sel, seen, Range(t, 0, len(t))
    def GetCurrentPattern(s, n): return s
    def QueryInterface(s, x): return s
    def GetSelection(s): return List(*[Range(s.t, *s.sel)] if s.sel else [])
    def GetVisibleRanges(s): return List(*[Range(s.t, *x) for x in s.seen or []])
class Site(Win):
    def __init__(s, doc, box=None): super().__init__(); s.doc, s.box = doc, box
    def cursor(s): return s.box and dict(role="Edit", el=s.box, focused=True, label="Notes")
a, n = page_text.index("Another"), page_text.index("A third"); L.cursor = real; page.client = lambda: None; seen = [(a, a + 20), (a + 21, n - 1)]
def there(site): before, after, how = L.cursor(site); return after[:9], before + after == page_text, how
check("a page where he clicked in view: there", there(Site(Text(page_text, (a + 8, a + 8), seen)))[0::2] == ("paragraph", (True, False)), there(Site(Text(page_text, (a + 8, a + 8), seen))))
check("he clicked far above, and scrolled on: from what shows", there(Site(Text(page_text, (5, 5), seen))) == ("Another p", True, (False, False))); check("he never clicked: from what shows", there(Site(Text(page_text, None, seen))) == ("Another p", True, (False, False)))
check("in a box on the page: in the box", L.cursor(Site(Text(page_text, None, seen), Text("One. Two.", (5, 9)))) == ("One. ", "Two.", (True, True))); check("an empty search box: the page", there(Site(Text(page_text, None, seen), Text("", (0, 0))))[0] == "Another p")
check("no text anywhere", "cannot see any text" in trouble(lambda: L.cursor(Site(Text("", None, [])))))
L.book = None; fresh(); serve(Site(Text(page_text, None, seen)), from_="here"); over(); check("and that is what it reads", said() == page_text[a:].replace("\n", " "), said())
pt = Win(False, 11); pt.title = "Authorization: Bearer\u00a0MADE_UP_PART_123456 - Google Chrome"
L.book = None; L.cursor = lambda window: ("", "First line.\nYour verification code is:\n825914\nAuthorization: Bearer MADE_UP_HALF1_\nHALF2_789012\nLast line.", (True, True))
fresh(); serve(pt, from_="here"); over()
check("read from here hides split codes, split bearer values and title secrets", not re.search(r"825914|HALF1|HALF2|MADE_UP_PART", said() + " " + L.book.title + " " + L.around()) and "First line." in said() and "Last line." in said() and privacy.GONE in L.book.title, (said(), L.book.title))
L.book = None; L.cursor = lambda window: ("Your verification code is:\n", "825914\nLast line.", (True, True))
check("read this paragraph refuses a code whose cue is on the previous row", "password or a key" in trouble(lambda: serve(doc, to="this paragraph")))
for label, raw in (("split code", "Your verification code is:\n825914"), ("split bearer", "Authorization: Bearer HALF1_\nHALF2_789012"), ("long split bearer", "Authorization: Bearer MADE_UP_HALF1_\nHALF2_789012"), ("U+FFFC between", "Authorization: Bearer\ufffcMADE_UP_MARK_123456")):
    H.addons["system"].selected = lambda window, r=raw: r
    check(f"read what is selected refuses {label}", "password or a key" in trouble(lambda: serve(doc, from_="marked")))
L.cursor = real

# ---- beside a screen reader -----------------------------------------------------------------
b, was = access.beside, access.reads; access.reads = lambda: True; b.name = "NVDA"; long = listen.Book("Long", "", [(False, " ".join(f"This is sentence number {n} of a long page that goes on." for n in range(8)))]); begun = []
def hand(t, exact=False): begun.append((clock(), t)); L.heard(t); threading.Thread(target=lambda: [(time.sleep(.05), setattr(b, "heard", clock())) for _ in range(12)], daemon=True).start()
H.say, usual = hand, H.say; L.begin(long, 0); until(lambda: len(begun) > 2, 9); check("the screen reader gets it part by part, each when it is through with the last", len(begun) > 2 and all(y[0] - x[0] > 1.4 for x, y in zip(begun, begun[1:])) and all(len(t) <= 180 for _, t in begun), begun)
L.serve(dict(act="stop"), web); n = len(begun); time.sleep(1.8); check("stop: no more parts, and the place is kept", len(begun) == n and long.rows[long.at] in begun[-1][1], (long.at, begun)); check("how much is left, without minutes nobody can know", "minute" not in L.left(), L.left()); H.say = usual
check("slower, beside it: said that its speed is its own", "NVDA" in L.serve(dict(act="voice", speed="slower"), web)); access.reads, b.name = was, ""

# ---- how it talks, kept -------------------------------------------------------------------------
parts.FILE.write_text('# mine\n[voice]\nuse = "local"\nname = "Zira"\n', "utf-8"); parts.NOW = None; change = lambda **k: L.serve(dict(act="voice", **k), None); kept = lambda: {k: v for k, v in parts.read()["voice"].items() if k in ("speed", "loud")}; table = parts.now()["voice"]
check("slower", change(speed="slower") == "Okay, slower." and kept() == dict(speed=85) and parts.now()["voice"] is table and table["speed"] == 85, (kept(), table)); check("his notes stay", "# mine" in parts.FILE.read_text("utf-8") and 'name = "Zira"' in parts.FILE.read_text("utf-8"), parts.FILE.read_text("utf-8"))
check("louder", change(loud="louder") == "Okay, louder." and kept() == dict(speed=85, loud=130), kept()); check("at the next start as well", parts.read()["voice"]["loud"] == 130)
check("as slow as it goes", [change(speed="slower", by="much") for _ in range(3)][-1] == "That is as slow as I can talk." and kept()["speed"] == 50, kept()); check("normal again", change(speed="normal", loud="normal") == "Okay, my normal speed. Okay, my normal volume." and kept() == {}, kept()); check("and once more", change(speed="normal") == "That is how I talk already.")
check("nonsense from a model", "no speed" in trouble(lambda: change(speed="soon")) and "say slower" in trouble(lambda: change()) and kept() == {})
H.v.engine = types.SimpleNamespace(usual=112); check("slower than Windows' voice is by itself, which is 112", change(speed="slower") == "Okay, slower." and kept() == dict(speed=95), kept()); change(speed="normal"); H.v.engine = None
parts.FILE.write_text("[voice", "utf-8"); check("with a mistake in the file it holds until the end, and the file stays", change(speed="faster") == "Okay, faster." and table["speed"] == 120 and parts.FILE.read_text("utf-8") == "[voice"); check("and it says why", "mistake" in choices.Choices.tune(H.choices, speed=None) and "speed" not in table)
parts.FILE.write_text("", "utf-8"); H.choices.one.acquire(); check("while another part is on trial", "being changed" in choices.Choices.tune(H.choices, speed=80) and table["speed"] == 80 and parts.FILE.read_text("utf-8") == ""); H.choices.one.release(); choices.Choices.tune(H.choices, speed=None)
H.s.terppilot.guest = "another program"; check("only he can change it", not quick("speak slower") and "only the user" in trouble(lambda: change(speed="slower"))); H.s.terppilot.guest = None
H.v.kind = "none"; check("typing only", "switched off" in trouble(lambda: change(speed="slower"))); H.v.kind = "chatgpt"; H.known.clear(); out = change(speed="slower", loud="louder")
check("the live voice is asked, now and in every call", "Okay, slower." in out and "turn up the volume" in out and "more slowly" in H.known[-1] and "louder" in H.known[-1] and speech.wish(parts.now()["voice"]) in H.known[-1], (out, H.known)); change(speed="normal", loud="normal"); check("and told when it is over", "normal pace" in H.known[-1] and speech.wish({}) == ""); H.v.kind = "local"

for t in ("slow", 0, 19, 999):
    try: parts.read(said=dict(voice=dict(loud=t))); check(f"loud = {t!r}", False)
    except parts.Wrong as e: check(f"loud = {t!r} is refused in plain words", "loud" in str(e), e)
x = (np.sin(np.arange(4000) / 9) * 20000).astype(np.int16); check("softer is half", abs(int(np.abs(speech.louder(x, 50)).max()) - 10000) < 3); top = speech.louder(x, 250); check("much louder, and nothing wraps round or is cut flat", 30000 < top.max() <= 32767 and top.min() >= -32768 and (np.sign(top) == np.sign(x)).mean() > .99 and len(np.unique(top)) > 1000, (top.max(), top.min())); check("as it is: the same samples", speech.louder(x, 100) is x)
class Tone(speech.Reader):
    at = 0
    def pace(s, speed): s.at = speed
    def sound(s, text): return x, 22050
sent, tone = [], Tone(); speech.choose = lambda *_: tone; v = speech.LocalVoice(lambda *a: None, lambda **m: sent.append(m)); v.live = True; table.update(speed=70, loud=50); v.say("One sentence."); until(lambda: [m for m in sent if m.get("wav")])
import base64
wave_ = lambda m: np.abs(np.frombuffer(base64.b64decode(m["wav"])[44:], "<i2")).max(); check("the voice takes it over with its next sentence", sent and tone.at == 70 and abs(int(wave_(sent[-1])) - 10000) < 3, (tone.at, len(sent)))
table.pop("speed"); table.pop("loud"); n = len(sent); v.say("Another sentence."); until(lambda: len(sent) > n); check("and goes back", tone.at == 100 and wave_(sent[-1]) > 19000, tone.at)
check("the steps have names", L.told(read(from_="marked")) == "Reading what you marked" and L.told(read(to="next paragraph")) == "Reading the next paragraph" and L.told(read(to="again")) == "Reading that again" and L.told(dict(act="voice")) == "Changed how I talk")
print(f"{len(bad)} wrong" if bad else "all good", flush=True)
import os; os._exit(bool(bad))
