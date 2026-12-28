"""Questions about what a window says: reader.py. Practice pages, a practice PDF and practice windows only.

    python lab/reader_test.py                                   which words it takes, long texts, what changed, what it admits it did not read. No window, no model
    python lab/aside.py lab/reader_test.py pages                reads a 30 page PDF, a long page, a picture, a log and an error box on the hidden desktop. No model
    python lab/aside.py lab/reader_test.py claude               the same with the real planner and models: is the answer right, when is its first sentence there
"""
from here import LAB, ROOT, SCRATCH
import os, re, sys, threading, time, types, urllib.request
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
from reader_pages import BOOK, LOG, OUT, P, serve, show, shut
import reader, pc, reflex
good = []


def check(name, do, most=None):
    t = P()
    try: ok, why = do(), ""
    except Exception as e: ok, why = False, repr(e)[:300]
    ms = 1000 * (P() - t); ok = bool(ok) and (most is None or ms <= most); good.append(ok)
    print(f"{'ok  ' if ok else 'BAD '} {ms:7.0f} ms  {name} {why}", flush=True); return ok
def until(f, wait=5):
    end = P() + wait
    while not (x := f()) and P() < end: time.sleep(.01)
    return x
def done(): print(f"{sum(good)} of {len(good)}"); sys.stdout.flush(); os._exit(sum(good) < len(good))


class Mind:
    """A model that writes what it is given, a few letters at a time."""
    real = None
    def __init__(s, text="", pace=.002): s.lock = threading.Lock(); s.text, s.pace, s.asked, s.dropped = text, pace, [], 0
    def ask(s, text, on_text=None, picture=None):
        s.asked.append((text, picture)); out = s.text.pop(0) if isinstance(s.text, list) else s.text
        for i in range(0, len(out), 5): on_text(out[i:i + 5]); time.sleep(s.pace)
        return dict(text=out, final=out)
    def drop(s): s.dropped += 1
    def warm(s): pass

class Host:
    """Stands in for the app: a voice that talks for a moment after each line."""
    def __init__(s, mind=None, hands=None, addons=None):
        s.mind, s.hands, s.addons, s.said, s.live, s.shown, s.spoken, s.secret = mind or Mind(), hands, addons or {}, "", True, 0, [], 0
        s.s = types.SimpleNamespace(active=None, pending=None, speaking=False, playing=0.0, mode="", ears=types.SimpleNamespace(talking=False)); s.desktop = types.SimpleNamespace(front=None)
    def brain(s, kind): return s.mind
    def talk(s): return []
    def private(s): s.secret += 1
    def say(s, text, exact=False):
        s.spoken.append((P(), text)); s.s.speaking = True; threading.Timer(.3, lambda: setattr(s.s, "speaking", False)).start()
    def words(s): return " | ".join(t for _, t in s.spoken)


def plain():
    H = Host(); S = reader.Reader(H); win = types.SimpleNamespace(at=dict(window_id=0)); ask = lambda t: (S.quick(reflex.plain(t), win) or {}).get("about", "page" if S.quick(reflex.plain(t), win) else None)
    for text, want in (("What is this error and how do I fix it?", "error"), ("What's this error?", "error"), ("Hey Terp, what does this error mean", "error"), ("How do I fix this error", "error"), ("explain this error to me", "error"), ("why am I getting this error", "error"),
                       ("Sum this up", "sum"), ("Can you sum this page up for me please", "sum"), ("Summarize this PDF", "sum"), ("tldr", "sum"), ("give me the short version of this page", "sum"), ("give me the short version", None), ("sum it up", None), ("Sum up this whole article for me", "sum"), ("summarize this email thread", "sum"),
                       ("What changed since I last looked?", "change"), ("What's new since I was last here?", "change"), ("what's changed on this page since I last checked", "change"), ("Did anything change on this page?", "change"), ("What changed here", "change"), ("Has anything changed", "change"), ("What changed", None), ("What happened since I left?", None),
                       ("Explain the part I marked", "marked"), ("what does the text I highlighted mean", "marked"), ("sum up the part that I've selected", "marked"), ("explain the highlighted sentence", "marked"),
                       ("What does this contract say about pets?", "page"), ("How big is the deposit in this PDF?", "page"), ("when can I cancel according to this lease", "page"), ("Does the document mention a late fee", "page"),
                       ("What's wrong here", None), ("What should I eat", None), ("Explain how a rocket works", None), ("What's new on X", None), ("Open the summary tab", None), ("what is in the news", None), ("Circle this error", None), ("Delete this error", None), ("Send this summary to Ada", None),
                       ("What did he say in this video", None), ("Write a summary of this and post it", None), ("Click on this page", None), ("Sum up my day", None), ("Highlight this sentence", None), ("Is my name on this site", None), ("What does this email say?", "page"), ("How do I add a table in this document", None), ("Can you delete the second line in this document", None), ("Do a search in this page", None), ("What should I change in this contract", None), ("What did you change in this file", None), ("Why is the button red on this page", None), ("Does the site have a dark mode", None)):
        check(f"{text} -> {want}", lambda: ask(text) == want)
    check('"how do I fix it" as the very first words is a request, not the rest of one', lambda: not S.doing("how do i fix it") and not S.doing("how can i fix this"))
    for text in ("What does this page say and send it to Ada", "What does this email say, reply that I'm coming", "Can I buy it from this page", "What changed since I last looked and post it on X", "What does this email say and then make a reminder"):
        check(f"{text} -> the planner, there is more to do", lambda: ask(text) is None)
    tube = types.SimpleNamespace(tube=lambda w: True); H.addons = dict(listen=tube); H.listen = tube
    check("over a video, summing up is left to the part that knows its words", lambda: ask("sum this up") is None and ask("what is this error") == "error"); H.addons = {}
    t = P(); [S.quick("what is the third one on the list and can you open it in a new tab for me", win) for _ in range(500)]; each = 2 * (P() - t); check(f"no time lost on other words: {each:.3f} ms", lambda: each < .5)

    long = reader.tidy(re.sub(r"<[^>]+>", "\n", BOOK)); room = 24_000
    check("a question about a long text finds its one line", lambda: (lambda r: "9th of every month" in r[0] and len(r[0]) < room * 1.1 and r[1] < .5)(reader.pick(long, "when does the guest wifi password change", "", room)), 200)
    check("a summary takes it from everywhere", lambda: (lambda n: n[0] == 1 and n[-1] == 1000 and max(b - a for a, b in zip(n, n[1:])) < 150)([int(x) for x in re.findall(r"^Part (\d+)$", reader.pick(long, "", "", room, True)[0], re.M)]))
    check("what shows right now is always in it", lambda: "In part 555 " in reader.pick(long, "what is this", "In part 555 we talk about how the team works together, week after week, and nothing else of note.", room)[0])
    pdf = "\n".join(f"[Page {i}]\n" + "\n".join(f"line {j} of the usual terms and nothing else worth a look" for j in range(80)) + (f"\nThe zebra clause costs 77 dollars.\n" if i == 23 else "") + "\nend" for i in range(1, 60))
    check("a part from the middle of a PDF page still says which page it is", lambda: re.findall(r"^\[Page (\d+)\]$", (lambda t: t[:t.index("zebra")])(reader.pick(pdf, "what does the zebra clause cost", "", room)[0]), re.M)[-1] == "23")
    long_ = "x" * 100_000; check("two endless lines are compared in no time", lambda: reader.differ(long_ + "a", long_ + "b")[1:] == ([long_ + "b"], [long_ + "a"]), 300)
    check("a short text is left as it is", lambda: reader.pick("a\nb", "x", "", room) == ("a\nb", 1.0))
    check("one endless line does not get lost", lambda: "needle" in reader.pick("x" * 200_000 + " needle " + "y" * 200_000, "where is the needle", "", room)[0])

    old = "Orders\nUpdated 2 minutes ago\nMaya, desk lamp, packed\nTheo, monitor arm, waiting\nTotal: 412"
    check("what became what, what is new, what is gone", lambda: reader.differ(old, "Orders\nUpdated 5 minutes ago\nMaya, desk lamp, sent\nTotal: 512\nAda, two brass gears, new") == ([("Maya, desk lamp, packed", "Maya, desk lamp, sent"), ("Total: 412", "Total: 512")], ["Ada, two brass gears, new"], ["Theo, monitor arm, waiting"]))
    check('"2 minutes ago" becoming "5 minutes ago" is nothing new', lambda: reader.differ(old, old.replace("2 min", "5 min")) == ([], [], []))
    check("a clock time is", lambda: reader.differ("Meeting at 14:00", "Meeting at 15:00")[0])

    import random; dice = random.Random(1); words_ = lambda: "\n".join(" ".join(f"w{dice.randrange(60)}" for _ in range(20)) for _ in range(200))
    check("a page that is new from top to bottom does not hold everything up", lambda: (lambda r: len(r[0]) + len(r[1]) == 200)(reader.differ(words_(), words_())), 900)

    # ---- the planner's own ending behind an answer
    import pilot; F = types.SimpleNamespace
    def ends(lines, asked=0):
        """The planner does these steps and then ends without a check. Gives how that comes out."""
        said = F(DO={"page"}, outcome="", told=lambda s: "Read all of it"); said.serve = lambda step, w: setattr(said, "outcome", "It is about lamps.")
        brain = F(long=10 ** 9, name="b", drop=lambda: True, gone=lambda: False, ask=lambda text, on_text=None, picture=None: [on_text(x + "\n") for x in lines] and dict(final="", text=""))
        win_ = F(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="", app="x.exe")
        L = pilot.TerpPilot(F(call=lambda *a, **k: dict(ok=True, data={}, image=None)), brain, lambda *a: False); L.host = F(owner=lambda do: said if do == "page" else None, quick=lambda *a: None); L.pointed = lambda g: ""; L.reflex = lambda *a, **k: None
        def act(step, w, meant=None): L.steps.append(dict(step, ms=1)); L.waited += asked
        L.act = act; return L.run("open that mail and sum it up", win_, 4, F(describe=lambda w: "", current=lambda: None), [])
    CLICK, PAGE, DONE = '{"do":"click","id":1}', '{"do":"page","ask":"x","about":"sum"}', '{"do":"done"}'
    check("he heard the answer, so nothing about a missing confirmation comes after it", lambda: (lambda r: (r["status"], r["say"], r["quick"]) == ("done", "It is about lamps.", True))(ends([CLICK, PAGE, DONE])))
    check("but after something he had to agree to, a check is still wanted", lambda: ends([CLICK, PAGE, DONE], asked=1)["status"] == "unproven")

    # ---- earlier looks
    page_ = lambda text, key="http://x/a": (lambda r: (setattr(r, "key", key), r)[1])(reader.Read("Orders", text, text))
    S.read = lambda window, wait=0: S.now
    def change(text): S.now = page_(text); H.spoken.clear(); H.mind.asked.clear(); S.serve(dict(do="page", about="change", ask="what changed"), types.SimpleNamespace(blind=False)); return H.words()
    check("never seen: it says so and asks no model", lambda: "not seen this one before" in change(old) and not H.mind.asked)
    S.keep("http://x/b", "somewhere else"); check("nothing changed: said without a model", lambda: change(old).startswith("Nothing changed here since I last saw it, a moment ago") and not H.mind.asked)
    S.keep("http://x/b", "somewhere else"); S.keep("http://x/a", old.replace("412", "700")); H.mind.text = "The total went from 412 to 900. That is it."
    check("he came back, it changed again while he was here: compared with the time before", lambda: "412 to 900" in change(old.replace("412", "900")) and "WAS: Total: 412\nNOW: Total: 900" in H.mind.asked[0][0])
    check("what he was told once is not told again", lambda: change(old.replace("412", "900")).startswith("Nothing changed"))
    at_ = lambda url: S.key(types.SimpleNamespace(url=url, title="Gmail", at=dict(window_id=1))); box_, mail_ = "https://mail.google.com/mail/u/0/#inbox", "https://mail.google.com/mail/u/0/#inbox/FMfcgzQx"
    S.keep(at_(box_), old); S.keep(at_(mail_), "Ada writes that the lamps are on their way"); S.keep("http://x/b", "somewhere else")
    def back(): S.now = page_(old, at_(box_)); H.spoken.clear(); H.mind.asked.clear(); S.serve(dict(do="page", about="change", ask="what changed"), types.SimpleNamespace(blind=False)); return H.words()
    check("a mail he opened in between is not what the inbox was before", lambda: back().startswith("Nothing changed here since I last saw it") and not H.mind.asked)
    check("a place on the page is the same page", lambda: at_("https://x.example/a#pricing") == at_("https://x.example/a") != at_("https://x.example/a#/pricing") and at_(box_) != at_(box_.replace("inbox", "sent")) and at_(box_) == at_(box_ + "?compose=new"))
    check("compose cannot consume the mailbox route", lambda: at_(box_.replace("#", "?compose=new#")) == at_(box_) != at_(box_.replace("#inbox", "?compose=new#sent")))
    check("only the compose parameter is ignored", lambda: at_(box_ + "?view=one&compose=new") == at_(box_ + "?view=one") == at_(box_ + "?compose=new&view=one") != at_(box_ + "?compose=new&view=two"))
    def secret(title): S.now = page_("Balance 12", "http://x/p"); S.now.title = title; H.spoken.clear(); S.serve(dict(do="page", about="change", ask="what changed"), types.SimpleNamespace(blind=False)); return "I keep nothing" in H.words() and "http://x/p" not in S.places
    check("private windows and password managers are not remembered, not even when he asks", lambda: all(map(secret, ("Bank - Google Chrome (Incognito)", "Banco - Google Chrome (Incógnito)", "Bank - [InPrivate] - Microsoft Edge", "Vault - Bitwarden"))) and not secret("Bank - Google Chrome"))
    [S.keep(f"http://x/{i}", "t") for i in range(60)]; check("only the last places are kept", lambda: len(S.places) == reader.PLACES)

    # ---- the answer
    def answer(text, got, hold=False, **step): H.mind.text = text; H.spoken.clear(); H.mind.asked.clear(); S.now = got; S.serve(dict(do="page", **step), types.SimpleNamespace(blind=False, body=[], at=dict(window_id=0))); until(lambda: not H.s.speaking and P() - H.spoken[-1][0] > .7, 4); return H.words()
    lease = page_("The deposit is 3,150 dollars.\n" + "More text. " * 30)
    book = page_("\n".join(["Rent", "The rent is 940 euros. " + "It is due early. " * 60, *["Nothing of note stands in this line, whatever he is looking for."] * 400, "Deposit", "2,350 euros", "Pets", "None", *["The rent again."] * 400]))
    def find(got, words): S.now = got; H.spoken.clear(); H.mind.asked.clear(); return S.serve(dict(do="page", find=words), types.SimpleNamespace(blind=False))
    check("to work with it: what stands anywhere on the page goes to the planner, nothing is said, no model asked", lambda: all(x in find(book, "deposit, Rent") for x in ("940 euros", "Deposit\n2,350 euros")) and S.UNSEEN and not H.spoken and not H.mind.asked)
    check("it never gets more than there is room for, and hears that there is more", lambda: len(find(book, "rent")) < 6000 and "more places are not listed" in find(book, "rent") and "2,350" in find(book, ["rent", "deposit"]))
    check("a book of 60,000 lines with the word in each", lambda: len(find(page_("\n".join(f"line {i} rent" for i in range(60_000))), "rent, line")) < 6000, 1500)
    check("one line from end to end: every place in it is found, not only the first", lambda: all(x in find(page_("word " * 3000 + "deposit 2,350 " + "word " * 3000 + "deposit back in May " + "word " * 3000), "deposit") for x in ("deposit 2,350", "back in May")))
    check("a word that is not there is named, a short page comes whole", lambda: "Nowhere on it: kaution" in find(book, "Kaution; deposit") and find(lease, "x") == lease.text)
    check("an answer that he hears is not for the planner", lambda: answer("Yes.", lease, ask="x") and not S.UNSEEN)
    check("the first sentence at once, the rest behind it, no word twice", lambda: answer("The deposit is 3,150 dollars. You get it back in 45 days. It is on page 23.", lease, ask="how big is the deposit") == "The deposit is 3,150 dollars. | You get it back in 45 days. It is on page 23." and .3 < H.spoken[1][0] - H.spoken[0][0] < 1.5)
    check("all of it is there for whoever asked in writing", lambda: S.outcome == "The deposit is 3,150 dollars. You get it back in 45 days. It is on page 23." and H.secret)
    H.s.mode = "hush"; check("quiet: all of it stands in the bar in the end", lambda: answer("One. The second one is longer.", lease, ask="x").endswith("One. The second one is longer.")); H.s.mode = ""
    check("the mark for not there is never said", lambda: answer("NOT THERE: it says nothing about pets.", lease, ask="pets?") == "It says nothing about pets.")
    part = page_(lease.text); part.gaps, part.pages = ["only the first 40 of 300 pages, because the rest is still loading"], 40
    check("not found, and not all of it was read: it says that", lambda: "I read only the first 40 of 300 pages" in answer("NOT THERE: It says nothing about pets.", part, ask="pets?"))
    check("a part of it was read: the model may only say it did not find it", lambda: (answer("NOT THERE: I did not find pets.", page_("filler words here\n" * 20_000), ask="pets?"), "what you did not find in the parts you read" in H.mind.asked[0][0] and "I read only about" in H.words())[1])
    check("found: no excuses", lambda: "I read" not in answer("The deposit is 3,150 dollars.", part, ask="deposit?"))
    check("a summary of a part of it says so", lambda: re.search(r"I read only about \d+ percent of it", answer("It is a handbook. It is long.", page_(long * 3), about="sum", ask="sum this up")))
    check("the model knows what is missing", lambda: "You have only the first 40 of 300 pages" in (answer("X is so. Yes.", part, ask="deposit?"), H.mind.asked[0][0])[1])
    H.mind.real = types.SimpleNamespace(gone=lambda: False); check("a second question about the same text does not send it again", lambda: (answer("Yes. It is.", lease, ask="deposit?"), "More text" in H.mind.asked[0][0], answer("Yes. It is.", lease, ask="and when?"), "same as with the last question" in H.mind.asked[0][0] and "More text. More" not in H.mind.asked[0][0].split("same as")[1])[1::2] == (True, True)); H.mind.real = None
    H.mind.real = types.SimpleNamespace(gone=lambda: False); answer("Yes. It is.", lease, ask="deposit?"); H.mind.real.gone = lambda: True
    check("but a model that was started anew gets all of it", lambda: (answer("Yes. It is.", lease, ask="and when?"), "same as with" not in H.mind.asked[0][0] and "More text" in H.mind.asked[0][0])[1]); H.mind.real = None
    big = "row\n" * 200_000
    check("too long to compare all of it: it says so", lambda: (S.keep("http://x/big", big), S.keep("http://x/b", "else"), setattr(S, "now", page_(big + "new at the end", "http://x/big")), H.spoken.clear(), S.serve(dict(do="page", about="change", ask="what changed"), types.SimpleNamespace(blind=False)), H.words().startswith("Nothing changed") and "only the first part" in H.words())[-1])
    H.mind.pace = .05; H.mind.text = "This is a long answer. " * 20; H.spoken.clear(); out = []; S.now = lease
    def job():
        try: S.serve(dict(do="page", ask="x"), types.SimpleNamespace(blind=False, body=[], at=dict(window_id=0)))
        except pc.Trouble as e: out.append(str(e))
    threading.Thread(target=job).start(); until(lambda: H.spoken); S.stop(); check("stop ends it, and the rest is never said", lambda: until(lambda: out, 1) == ["stopped"] and H.mind.dropped and (time.sleep(.6), len(H.spoken))[1] == 1); H.mind.pace = .002
    S.read, was = lambda window, wait=0: (time.sleep(.4), S.now)[1], S.read; H.spoken.clear(); H.mind.asked.clear(); out.clear(); threading.Thread(target=job).start(); time.sleep(.1); S.stop()
    check("stopped while it still reads: no model is asked and nothing is said", lambda: until(lambda: out, 2) == ["stopped"] and not H.mind.asked and not H.spoken); S.read = was
    class Reset(Mind):              # a conversation that is full after each question, as Mind in host.py does it
        def ask(s, *a): s.real = types.SimpleNamespace(gone=lambda: False); r = Mind.ask(s, *a); s.real = None; return r
    H.mind, keep = Reset(["NOT THERE: It does not say.", "May was best."]), H.mind; H.hands = types.SimpleNamespace(call=lambda *a, **k: dict(ok=True, image="x")); S.now = lease; H.spoken.clear()
    S.serve(dict(do="page", ask="when were sales best"), types.SimpleNamespace(at=dict(window_id=0)))
    check("the picture is asked about in a new conversation: that one gets the text too", lambda: len(H.mind.asked) == 2 and H.mind.asked[1][1] and "More text" in H.mind.asked[1][0]); H.mind = keep
    H.mind.text, H.mind.pace = "The disk is full. Empty the bin first, then try again.", .02; H.s.speaking = False; H.spoken.clear(); S.now = lease
    threading.Thread(target=lambda: S.serve(dict(do="page", about="error", ask="what is this error"), types.SimpleNamespace(blind=False, body=[], at=dict(window_id=0)))).start(); until(lambda: H.spoken)
    check('"and how do I fix it?" behind "what is this error" is on its way already', lambda: S.doing("and how do i fix it") and not S.doing("and how do i cook it"))
    check("asked again after the answer, it counts as a new question", lambda: until(lambda: len(H.spoken) == 2) and until(lambda: not S.doing("and how do i fix it"), 1)); H.mind.pace = .002
    done()


def pages(real):
    import lab_chrome as lc, page; from hands import Hands; from desktop import Desktop
    base = serve(); h = Hands("readerlab"); h.call("set_agent_cursor_enabled", enabled=False); (OUT / "log.txt").write_text(LOG, newline="")
    p, hwnd = lc.start(h, base + "/orders"); log = show(h, "Build log", File=OUT / "log.txt"); box = show(h, "Setup failed", Say="Could not write to D:" "\\data. Error 0x80070005: access is denied.")
    d = Desktop(h, only={p.pid, log["pid"], box["pid"]}); d.watching, d.front = False, hwnd
    d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]
    def js(x): t = lc.Tab(lc.pages()[0]["webSocketDebuggerUrl"]); got = t.js(x); t.close(); return got
    def visit(path, wait=1.0, tries=3):
        d.front = hwnd
        try: page.Page(h, p.pid, hwnd).visit(base + path)
        except reader.Stop:                       # a busy PC: the address bar was not ready
            if not tries: raise
            time.sleep(1); return visit(path, wait, tries - 1)
        time.sleep(wait); return d.current()
    def at(x): d.front = x["window_id"]; return d.current()
    MARK = "(()=>{let r=document.createRange();r.selectNodeContents(document.querySelectorAll('p')[500]);getSelection().removeAllRanges();getSelection().addRange(r)})()"
    NEXT = "document.querySelector('#l').children[1].textContent='Theo, monitor arm, sent';document.querySelector('#n').textContent='655';document.querySelector('#t').textContent='Updated 9 minutes ago';document.querySelector('#l').insertAdjacentHTML('beforeend','<li>Ada, two brass gears, new</li>')"
    try:
        (live if real else read)(types.SimpleNamespace(**locals()))
    finally:
        shut(); lc.stop(); d.watching = False; h.close()
    done()


def read(t):
    import system
    H = Host(Mind("Fine. That is all."), t.h, dict(system=1)); H.desktop = t.d; H.system = system.System.__new__(system.System); S = reader.Reader(H); H.live = False
    got = []; prompt = lambda: H.mind.asked[-1][0]
    def ask(win, **step): H.mind.asked.clear(); H.spoken.clear(); S.serve(dict(do="page", **step), win); return True
    fox = __import__("gecko").ours(t.hwnd)
    if fox:                                     # it only has the words of the pages around the one that shows, so one that lies on this PC is read from there
        w = t.visit("/lease.pdf", .5); check("a PDF on a website: what there is of it, line by line, and it says how much that is", lambda: (lambda x: "1. Parties\nThis part sets out" in x.text and 0 < x.pages < 30 and x.gaps == [f"only {x.pages} of 30 pages, because Firefox has only those around the one that shows"])(S.read(w)), 3000)
        with urllib.request.urlopen(t.base + "/lease.pdf") as f: (OUT / "a lease.pdf").write_bytes(f.read())
        old = t.lc.pages()[0]["id"]; t.lc.tab((OUT / "a lease.pdf").as_uri(), False); t.lc.api("/json/close/" + old); time.sleep(1.5); w = t.d.current()
    else: w = t.visit("/lease.pdf", .5)
    check("a PDF of 30 pages, right after it opened", lambda: got.append(S.read(w)) is None and got[0].pages == 30 and not got[0].gaps and "[Page 23]\n23. Deposit" in got[0].text and "3,150" in got[0].text, 7000)
    check("and once it is loaded", lambda: S.read(w).pages == 30, 900)
    check("it knows which page shows", lambda: S.read(w).near.startswith("Page 1 is showing.\n1. Parties"))
    fox or check("a part of it only: it knows how much", lambda: (lambda x: x.gaps and re.fullmatch(r"only the first \d+ of 30 pages, because the rest is still loading", x.gaps[0]))((w.travel("reload"), time.sleep(.7), S.read(w, .3))[2]))
    S.read(w); w.chord("ctrl+a"); time.sleep(.5); check("marked text in a PDF", lambda: "Parties" in S.marked(w))
    w = t.visit("/book"); check("a page with a thousand parts", lambda: "9th of every month" in S.read(w).text, 2500 if fox else 900)
    check("none marked: it says so", lambda: ask(w, about="marked", ask="explain the part i marked") and "Nothing is marked" in H.words() and not H.mind.asked)
    t.js(t.MARK); time.sleep(.3); check("the marked part, with what stands around it", lambda: ask(w, about="marked", ask="explain the part i marked") and "He marked this:\nIn part 501 we" in prompt() and "Part 502" in prompt() and len(prompt()) < 8000)
    check('"sum this up" with something marked is about that', lambda: ask(w, about="sum", ask="sum this up") and "He marked this:" in prompt() and ask(w, about="sum", ask="sum this page up") and "He marked this:" not in prompt())
    w = t.visit("/canvas"); check("a page that is one picture is looked at", lambda: ask(w, about="error", ask="what is this error") and H.mind.asked[-1][1])
    w = t.visit("/chart"); H.mind.text = ["NOT THERE: It does not say when.", "Sales were best in May."]; check("not in the text, but there is a picture on the page: it looks", lambda: ask(w, ask="when were sales best") and len(H.mind.asked) == 2 and H.mind.asked[1][1] and "It does not say" not in H.words() and "May" in H.words()); H.mind.text = "Fine. That is all."
    w = t.at(t.log); check("a log of 3000 lines in an older window", lambda: ask(w, about="error", ask="what is this error") and "address already in use 0.0.0.0:5432" in prompt(), 1500)
    w = t.at(t.box); check("an error box", lambda: ask(w, about="error", ask="what is this error") and "0x80070005: access is denied" in prompt() and not H.mind.asked[-1][1])

    import subprocess; from reader_pages import SIDE, window
    SIDE.append(subprocess.Popen([r"C:\Windows\System32\conhost.exe", "cmd.exe", "/k", "title Practice shell & for /l %i in (1,1,60) do @echo step %i ok & echo npm ERR! missing script: build"], creationflags=0x10)); shell = window(t.h, "Practice shell"); t.d.only.add(shell["pid"]); time.sleep(1.5)
    w = t.at(shell); check("a terminal, also what has scrolled away", lambda: ask(w, about="error", ask="what is this error") and "npm ERR! missing script: build" in prompt() and "step 2 ok" in prompt(), 1500)
    check("the same text by itself and when asked", lambda: (S.peek(shell["window_id"]), S.places[S.key(w)]["now"][1] == S.read(w).text)[1])
    H.live, reader.AGAIN = True, 0; w = t.visit("/orders"); check("it remembers the place in front by itself", lambda: until(lambda: any("Theo, monitor arm, waiting" in str(p) for p in S.places.values()), 6))
    t.visit("/book"); check("he goes to another page", lambda: until(lambda: any("Team handbook" in str(p["now"][1][:40]) for p in S.places.values()), 6))
    w = t.visit("/orders"); t.js(t.NEXT); time.sleep(3.5)
    check("back: compared with how it was before he left", lambda: ask(w, about="change", ask="what changed since i last looked") and all(x in prompt() for x in ("WAS: \u2022 Theo, monitor arm, waiting for stock\nNOW: \u2022 Theo, monitor arm, sent", "655", "NEW: \u2022 Ada, two brass gears, new", "I last saw it, a moment ago")) and "Updated" not in prompt().split("The differences")[1])
    if not good[-1]: print(prompt()[-2500:] if H.mind.asked else H.words(), [(k, v["last"] and v["last"][1][:200], v["now"][1][:300]) for k, v in S.places.items()])
    x = P(); [S.peek(t.hwnd) for _ in range(20)]; print(f"     one look at this page: {50 * (P() - x):.1f} ms"); w = t.visit("/book"); x = P(); [S.peek(t.hwnd) for _ in range(20)]; print(f"     one look at the long page: {50 * (P() - x):.1f} ms")
    H.live = False; time.sleep(1.2); S.places.clear(); t.visit("/orders", 3.5); check("without a call nothing is kept", lambda: not S.places); S.close()


def live(t):
    """The real planner and the real models, with everything the app has loaded. The voice only writes down when it would say what."""
    import app, brain as brains, host as hosts, parts; from pilot import TerpPilot
    s = app.Session.__new__(app.Session); s.data = OUT / "data"; s.data.mkdir(exist_ok=True); s.logs = s.data / "calls"; spoken, start = [], [0]
    s.push = lambda **m: None; s.log = lambda kind, **f: kind == "note" and print("       note:", str(f)[:200]); s.approve = lambda *a: False; s.voice = types.SimpleNamespace(know=lambda x: None)
    s.hands, s.desktop, s.state, s.active, s.pending, s.hush, s.recent, s.mode, s.pictures = t.h, t.d, "live", None, None, False, [], "", 0
    s.speaking, s.playing, s.wrote, s.raw, s.ears = False, 0.0, 0.0, "", types.SimpleNamespace(talking=False); s.searcher, s.warming, s.terppilot = None, types.SimpleNamespace(join=lambda *a: 0), None
    s.speak = lambda x: spoken.append((P() - start[0], x.removeprefix("[read] "))); s.notes, s.timers = pc.Notes(s.data / "memory.md"), pc.Timers(s.data / "timers.json", lambda *a: 0)
    s.host = hosts.Host(s).load(); t.d.more = s.around; s.thinker = brains.make("thinker", app.THINK + parts.about()).warm(); b = s.new_brain(); s.host.brain("deep" if "deep" in sys.argv else "read").warm()
    if "deep" in sys.argv: s.host.minds["read"] = s.host.minds["deep"]
    L = s.terppilot = TerpPilot(t.h, b, s.approve, lambda *a, **f: None); L.host, L.services = s.host, dict(pc=s.pc)
    def go(goal, win, want, never="(?!)"):
        spoken.clear(); start[0] = P(); s.host.shown = 0; r = L.run(goal, win, 8, t.d, [])
        if r["status"] == "think": r = dict(r, say=s.think(goal, [], r.get("needs")))
        end = P() - start[0]; until(lambda: len(" ".join(x for _, x in spoken)) >= len(r["say"]) - 2, 4); first = next((x for x in spoken if x[1] not in app.PONDER + app.LOOK), (end, ""))
        ok = bool(re.search(want, r["say"], re.S | re.I)) and not re.search(never, r["say"], re.I); good.append(ok)
        print(f"{'ok  ' if ok else 'BAD '} first sentence {first[0]:5.2f} s, all written {end:5.2f} s, {r['calls']} planner calls | {goal} | {r['say'][:600]}", flush=True); return r
    only = [a for a in sys.argv[2:] if a != "deep"]; want = lambda name: not only or name in only
    if want("pdf"):
        w = t.visit("/lease.pdf", 5)
        go("How big is the deposit, and when do I get it back?", w, r"3,?150.*(?:45|forty)"); go("Sum this up", w, r"1,?480|3,?150"); go("What does this lease say about pets?", w, r"\b(?:no|not|nothing|doesn't)\b", "percent.*percent"); go("How much notice do I have to give according to this lease?", w, "90|ninety")
        r = go("Should I sign this, or is there anything in it that worries you?", w, r"deposit|notice|rent|late|45|90|repeat|page"); print("       that one was answered by", r["calls"] and "the thinker or the planner")
    if want("page"):
        w = t.visit("/book"); go("When does the guest wifi password change?", w, "9th|ninth"); t.js(t.MARK); time.sleep(.3); go("Explain the part I marked", w, "team|work")
    if want("error"):
        go("What is this error and how do I fix it?", t.at(t.log), r"5432|postgres"); go("What is this error and how do I fix it?", t.at(t.box), r"access|permission|allowed|rights|write"); go("What is this error and how do I fix it?", t.visit("/canvas", 4), r"\b(?:12|twelve|9|nine|3|three)\b")
    if want("change"):
        t.visit("/orders", 4); t.visit("/book", 5); w = t.visit("/orders", 4); t.js(t.NEXT); time.sleep(.3); go("What changed since I last looked?", w, r"Theo.*|655", "Updated"); go("What changed since I last looked?", w, "Nothing changed")
    b.kill(); s.thinker.kill(); s.host.close()


pages("claude" in sys.argv) if len(sys.argv) > 1 else plain()
