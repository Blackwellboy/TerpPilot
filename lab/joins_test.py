"""Dictation: nothing he says is lost, and new text joins cleanly to what stands on both sides of the cursor. On a stand-in for a box, no window.

    python lab/joins_test.py                 all of it
"""
from here import LAB, ROOT
import sys, threading, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dictate, joins, lastsaid, styles
bad, n = [], 0


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


class Range:
    """A piece of the text of a box, as Windows' accessibility hands it out."""
    def GetEnclosingElement(self): return type("El", (), dict(CurrentFrameworkId="Win32"))
    def __init__(r, box, a, b): r.box, r.a, r.b = box, a, b
    def Clone(r): return Range(r.box, r.a, r.b)
    def Compare(r, other): return r.box is other.box and (r.a, r.b) == (other.a, other.b)
    def Select(r): r.box.mark(r.a, r.b)
    def GetText(r, most): t = r.box.text[r.a:r.b]; return t if most < 0 else t[:most]
    def MoveEndpointByUnit(r, end, unit, by):
        old = r.b if end else r.a
        at = max(0, min(len(r.box.text), (r.b if end else r.a) + by))
        if end: r.b = at; r.a = min(r.a, at)
        else: r.a = at; r.b = max(r.b, at)
        return at - old
    def CompareEndpoints(r, mine, other, its): return (r.b if mine else r.a) - (other.b if its else other.a)
    def MoveEndpointByRange(r, mine, other, its):
        at = other.b if its else other.a
        if mine: r.b = at; r.a = min(r.a, at)
        else: r.a = at; r.b = max(r.b, at)


class Page:
    """A page with one box, which has a cursor, something marked, and faults of its own. "|" is the cursor, "[...]" what is marked."""
    tap = None
    def __init__(p, text="|", most=None, swallow=0, many=True, tells=True, slow=0, window_id=1, **row):
        marked = "[" in text and "|" not in text; p.a = text.index("[" if marked else "|") if marked or "|" in text else len(text)
        p.b, p.text = text.index("]") - 1 if marked else p.a, text.replace("[", "").replace("]", "") if marked else text.replace("|", "")
        p.most, p.swallow, p.many, p.keys, p.at, p.stop, p.app = most, swallow, many, 0, dict(window_id=window_id), None, "pad"
        p.el = Fake(CurrentHasKeyboardFocus=True, CurrentIsPassword=row.get("is_password", False), GetCurrentPattern=lambda _: Fake(QueryInterface=lambda _: p)) if tells else None
        p.row = dict(dict(id=1, role="Edit", el=p.el), **row)
    DocumentRange = property(lambda p: Range(p, 0, len(p.text)))
    def GetSelection(p): return Fake(Length=1, GetElement=lambda _: Range(p, p.a, p.b))
    def quit(p): return False
    def aimed(p): pass
    def read(p): return p
    def cursor(p): return p.row
    def hears(p, again=False): return True
    def lines(p, box): return p.many
    def value_of(p, row): return p.text
    def mark(p, a, b): p.a, p.b = a, b
    def put(p, text):
        if p.swallow: text, p.swallow = text[p.swallow:], 0
        if p.most is not None: text = text[:max(0, p.most - len(p.text) + p.b - p.a)]
        p.text = p.text[:p.a] + text + p.text[p.b:]; p.a = p.b = p.a + len(text)
    def write(p, text, many, send=None, **kw):
        if "\n" in text and not many: raise AssertionError("a new line in a box of one line")
        if p.stop is not None: p.put(text[:p.stop]); p.stop = None; raise RuntimeError("he said stop in the middle of the text")
        if send: return send(text)
        p.put(text)
    def chars(p, text, direct, stay, between):
        for i, char in enumerate(text):
            (between if i else stay)()
            p.put(char)
    def chord(p, name, stay):
        assert name == "shift+enter"
        stay(); p.put("\n")
    def key(p, name, stay=None):
        if stay: stay()
        assert name == "backspace"; p.keys += 1
        size = p.b - p.a or joins.odd(p.text[:p.a]) if p.a else 0
        a = p.a if p.b > p.a else p.a - size
        p.text = p.text[:a] + p.text[p.b:]; p.a = p.b = a
    def shown(p): return p.text[:p.a] + "|" + p.text[p.b:]


def call(page, on=True, **settings):
    dictate.Box.latest = ()
    pushed, over = [], []
    s = Fake(desktop=Fake(current=lambda: page, front=None, known=lambda h: page), hands=None, terppilot=Fake(risk=lambda step, w: None), push=lambda **m: pushed.append(m), log=lambda *a, **k: pushed.append(dict(t="log", a=a, **k)), dictated=over.append, pushed=pushed, over=over)
    s.host = Fake(system=Fake(clip=Fake(text=lambda t: pushed.append(dict(t="clip", text=t)))))
    s.copied = lambda: [m["text"] for m in pushed if m["t"] == "clip"]; s.told = lambda: [m["text"] for m in pushed if m["t"] == "mode"]
    d = dictate.Dictation(s); finish = d.finish
    def finished():
        finish()
        if d.checked: d.checked.join(9); over.extend(m["text"] for m in pushed if m["t"] == "note")          # what is found out about the box afterwards
    d.finish = finished
    if on: d.start(settings=settings)
    return s, d


def say(box, *said, **how):
    p = Page(box, **how); s, d = call(p)
    for text in said: d.add(text)
    d.drop(); return p.shown()


def middle():
    for box, said, want in (
            # between two words: a space where one is needed, no capital, no full stop
            ("I think|we should go", "That.", "I think that |we should go"), ("I think |we should go", "That.", "I think that |we should go"), ("I think| we should go", "That.", "I think that| we should go"), ("I think | we should go", "That.", "I think that| we should go"),
            ("We meet |at noon.", "On Tuesday.", "We meet on Tuesday |at noon."), ("We meet on Tuesday|.", "At noon.", "We meet on Tuesday at noon|."), ("We meet|, as always.", "At noon.", "We meet at noon|, as always."), ("Bring milk|, eggs and tea", "And bread,", "Bring milk and bread|, eggs and tea"),
            ("It was |a good day.", "Really.", "It was really |a good day."), ("I met | yesterday.", "Anna.", "I met Anna| yesterday."), ("I met |Anna yesterday.", "Your friend.", "I met your friend |Anna yesterday."), ("The shop (near |) is open.", "The station.", "The shop (near the station|) is open."),
            ("We meet |5 minutes later.", "Again.", "We meet Again |5 minutes later."), ("Is he coming|?", "On Monday.", "Is he coming on Monday|?"), ("He is late|", "Again.", "He is late Again.|"),
            # before another sentence it is one of its own
            ("|The lamp is here.", "I bought it.", "I bought it. |The lamp is here."), ("Hello Sam. |The lamp is here.", "I bought it.", "Hello Sam. I bought it. |The lamp is here."), ("Hello Sam.| The lamp is here.", "I bought it.", "Hello Sam. I bought it.| The lamp is here."),
            ("I think |The lamp is here.", "We should wait.", "I think we should wait. |The lamp is here."), ("I like this\n|\nThe lamp is here.", "Me too.", "I like this\nMe too.|\nThe lamp is here."), ("Hello.|\nBest", "The lamp is here.", "Hello. The lamp is here.|\nBest"),
            ("It ends at 5 |p.m. today", "Or 6,", "It ends at 5 or 6, |p.m. today"), ("We buy pens |and paper", "Ink, etc.", "We buy pens Ink, etc. |and paper"), ("I was |so tired", "Really?", "I was really? |so tired"),
            ("Will it rain |tomorrow", "In the U.S.", "Will it rain in the U.S. |tomorrow"), ("They need |now", "IT.", "They need IT |now"), ("See |\u201cthe paper\u201d", "The end of.", "See the end of. |\u201cthe paper\u201d")):
        check(f"{box}  +  {said}", say(box, said), want)
    check("a marked word is said anew: it stands where the old one stood", say("We need [five] chairs.", "Six."), "We need six| chairs."); check("  a small word gets no capital", say("We need [five] chairs.", "The."), "We need the| chairs.")
    check("  and with the space marked as well, as a double click does it", say("We need [five ]chairs.", "The."), "We need the |chairs.")
    check("said in pieces: it still reads as one", say("I think |we should go.", "That on Monday", "or on Tuesday."), "I think that on Monday or on Tuesday |we should go.")
    p = Page("I think |we should go."); s, d = call(p); d.add("That on Monday."); d.add("No, make that Friday."); check("put right behind the space that was added", p.shown(), "I think that on Friday |we should go."); d.add("Scratch that."); check("  and taken back with it", p.shown(), "I think |we should go.")
    for t in ("That", "That on", "That on Monday"): d.show(t)
    check("while he speaks no space goes in and out behind it", p.shown(), "I think that on Monday|we should go."); d.drop()
    for p in (Page("|Write a message", hint="Write a message"), Page("|Message #general", label="Message #general")): s, d = call(p); d.add("Hello there."); check("words of the page in an empty box are not his: " + p.text, p.shown().startswith("Hello there.|"), True); d.drop()
    p = Page("I think |we should go"); p.el.GetCurrentPattern = lambda _: 1 / 0; s, d = call(p); d.add("That."); check("a box that breaks when asked: as it was before there was any of this", p.shown(), "I think That.|we should go"); d.drop()
    check("a box that tells nothing: the same", say("I think |we should go", "That.", tells=False), "I think That.|we should go")
    kept, dictate.Box.style = styles.kept.style, None; styles.kept.style = lambda *a: "code"
    try: check("a code editor gets no space behind it", say("call(|name)", "The."), "call(the|name)")
    finally: styles.kept.style = kept; del dictate.Box.style


def behind():
    for box, said, want in (
            ("Ask Mr.", "Will Smith.", "Ask Mr. Will Smith."), ("Bring tools, e.g.", "The hammer.", "Bring tools, e.g. the hammer."), ("The tea is here.", "The milk is not.", "The tea is here. The milk is not."), ("I was thinking...", "That we go.", "I was thinking... that we go."), ("I was thinking\u2026 ", "That we go.", "I was thinking\u2026 that we go."),
            ('He said "', "The lamp is here.", 'He said "The lamp is here.'), ('He said "hi"', "And left.", 'He said "hi" and left.'), ("He said \u201chi\u201d", "And left.", "He said \u201chi\u201d and left."), ('He said "Stop."', "The dog ran.", 'He said "Stop." The dog ran.'), ("The boys'", "The dog.", "The boys' the dog."), ("We go (", "The two of us.", "We go (the two of us."),
            ("See https://example.com/a", "The list is there.", "See https://example.com/a the list is there."), ("See https://example.com/", "The list is there.", "See https://example.com/ the list is there."), ("See https://example.com/", "docs", "See https://example.com/docs"), ("Hello @", "Sam", "Hello @Sam"), ("yes/", "No", "yes/no"),
            ("I want two things:", "The lamp and tea.", "I want two things: the lamp and tea."), ("Note:", "The lamp is broken.", "Note: The lamp is broken."), ("Dear Anna,\n", "The lamp is here.", "Dear Anna,\nThe lamp is here."), ("at 10:", "30", "at 10:30"),
            ("To do\n- Tea\n- ", "The milk.", "To do\n- Tea\n- The milk."), ("To do\n-", "The milk.", "To do\n- The milk."), ("To do\n3. ", "The milk.", "To do\n3. The milk."), ("To do\n3.", "The milk.", "To do\n3. The milk."), ("1) ", "The milk.", "1) The milk."), ("- [ ] ", "The milk.", "- [ ] The milk."), ("\u2022 ", "The milk.", "\u2022 The milk."),
            ("Tea\n\t", "The milk.", "Tea\n\tThe milk."), ("It costs $", "5 today.", "It costs $5 today."), ("a well-", "known fact", "a well-known fact"), ("It is late -", "The dog barks.", "It is late - the dog barks."), ("We were 30.", "The rest left.", "We were 30. The rest left."), ("We met in 2024.", "5 people came.", "We met in 2024. 5 people came."),
            ("We go", "IT is down.", "We go IT is down."), ("We go", "I think.", "We go I think."), ("Ready?", "The dog barks.", "Ready? The dog barks."), ("So 5", "% of it.", "So 5% of it."), ("", "The dog barks.", "The dog barks."), ("Hi \U0001f44d", "The dog barks.", "Hi \U0001f44d the dog barks."), ("one\xa0", "the dog", "one\xa0the dog")):
        check(f"{box}|  +  {said}", say(box + "|", said), want + "|")


def lost():
    # emoji and letters that are shown another way
    thumb, family, flag = "\U0001f44d\U0001f3fd", "\U0001f468\u200d\U0001f469\u200d\U0001f467", "\U0001f1e9\U0001f1ea"
    for mark in ("\U0001f600", thumb, family, flag, "\u2764\ufe0f", "1\ufe0f\u20e3", "e\u0301"):
        p = Page("Mine "); s, d = call(p); box = dictate.Box(s); box.show(box.fit(f"see you {mark}")); box.show(box.fit("see him")); check(f"{mark} is taken back, and no letter of his goes with it", p.shown(), "Mine see him|"); d.drop()
        p = Page("Mine "); s, d = call(p); box = dictate.Box(s); box.show(box.fit(f"so {mark} it is " + "fine " * 12)); box.show(box.fit("so")); check(f"{mark} in the middle of a long part", p.shown(), "Mine so|"); d.drop()
    p = Page("Mine "); s, d = call(p); box = dictate.Box(s); box.show(box.fit("ok " + thumb)); box.show(box.fit("ok \U0001f44d")); check("another colour of the same hand", p.shown(), "Mine ok \U0001f44d|"); d.drop()
    p = Page("Mine ")
    def single(k, stay=None):
        if stay: stay()
        if p.a == p.b: p.a = max(0, p.a - 1)
        p.put("")
    p.key = single; s, d = call(p); box = dictate.Box(s); box.show(box.fit("ok " + family)); box.show(box.fit("ok")); check("a program that takes such an emoji letter by letter", p.shown(), "Mine ok|"); d.drop()
    p = Page(""); s, d = call(p); d.add('He said "no" and I\'m fine.'); p.text = p.text.replace('"no"', "\u201cno\u201d").replace("'", "\u2019").replace(" and", "\xa0and"); d.add("Scratch that."); check("Word has turned the quotes round: still his own words", p.text, ""); d.drop()
    # These controls have a readable prefix but no selectable UIA range.
    read, was = dictate.Box.before, dictate.Box.untouched
    def prefix(text, **kw): return Page(text, tells=False, **kw)
    try:
        dictate.Box.before = lambda box, n: box.window.text[:box.window.a][-n:] if isinstance(box.window, Page) and not box.el else read(box, n)
        dictate.Box.untouched = lambda b: True
        p = prefix("", most=20); s, d = call(p); d.add("The lamp is here and the tea is cold."); d.add("Done."); check("a full box: he is told, and the rest is copied", (p.text, s.over, s.copied()), ("The lamp is here and", ["Done. 9 words typed", "The box took only part of it. The rest is copied"], ["and the tea is cold."]))
        p = prefix("My own words. ", most=30); s, d = call(p); d.add("The lamp is here."); d.add("It is quite big."); d.add("Done."); check("  also when it was not empty, over two sentences", (p.text, s.copied()), ("My own words. The lamp is here", ["here. It is quite big."]))
        p = prefix("", most=20); s, d = call(p); d.add("We meet on Tuesday at the coffee place."); d.add("No, make that Thursday."); d.add("Done."); check("  and a word far back is put right after that: nothing goes in twice, and nothing is lost", (p.text, s.copied()), ("We meet on Thursday ", ["at the coffee place."]))
        p = prefix("", swallow=1); s, d = call(p); d.add("The lamp is here."); d.add("Done."); check("a box that swallows the first letter: he is told, and all of it is copied", (p.text, s.over, s.copied()), ("he lamp is here.", ["Done. 4 words typed", "The box lost the first letters. It is copied"], ["The lamp is here."]))
        # Let the delayed check see both sides of the cursor. With just "The "
        # before it, a cursor move would be indistinguishable from a full box.
        p = Page(""); s, d = call(p); d.add("I like teh lamp."); p.text = "I like the lamp."; d.add("Done."); check("a word that the program put right is no fault", (s.over, s.copied()), (["Done. 4 words typed"], []))
        p = Page(""); s, d = call(p); d.add("The lamp is here."); p.mark(4, 4); d.add("Done."); check("nor is a cursor that he put into the middle", (s.over, s.copied()), (["Done. 4 words typed"], []))
        check("the cursor, selection and sentence stay as he left them", (p.a, p.b, p.text, p.keys), (4, 4, "The lamp is here.", 0))
        p = Page(""); s, d = call(p); d.add("The lamp is here."); p.text, p.a, p.b = "", 0, 0; d.add("Done."); check("nor a message that is sent", (s.over, s.copied()), (["Done. 4 words typed"], []))
        p = prefix(""); p.stop = 9; s, d = call(p); d.add("The lamp is here."); d.add("It is big."); check("broken off in the middle of typing: it goes on there, and nothing stands there twice", p.text, "The lamp is here. It is big."); d.drop()
        # he is told no, and his letters stay
        p = prefix("|", most=10); s, d = call(p); dictate.Box.untouched = lambda b: False; d.add("The lamp is here."); d.add("Done."); check("he has pressed keys himself since: no verdict on his box", s.copied(), [])
    finally:
        dictate.Box.before, dictate.Box.untouched = read, was
    # what is new, when the box was left
    for had, text, want in (("I think", "I think we go", "we go"), ("I think", "I thinking of", "thinking of"), ("Meet on Tuesday no", "Meet on Thursday at noon.", "Thursday at noon."), ("Hello Tom.", "Hello Jerry.", ""), ("a b c", "a X c d e", "d e"), ("one two", "one", ""), ("", "all of it", "all of it"), ("Dear Anna,", "Dear Anna,\nthe tea", "\nthe tea"), ("I think.", "I think, we go.", "we go.")):
        check(f"what is new in {text!r} behind {had!r}", joins.left(had, text), want)
    # stopped while a sentence was still being read
    import numpy as np
    p = Page(""); s, d = call(p, on=False); hear, going = dictate.hear, threading.Event()
    def slowly(model, x): going.set(); time.sleep(.3); return "Remove all of it."
    dictate.hear, d.on, d.model = slowly, True, object(); d.cur = [[0, np.zeros(512, np.float32)]]; t = threading.Thread(target=d.breath, args=(20,)); t.start(); going.wait(2); d.drop("Stopped"); t.join(); dictate.hear = hear; check("stopped while the sentence was still being read: it is not typed", p.text, "")
    # broken off
    p = Page(""); s, d = call(p); d.add("The lamp is here."); d.sofar = "And the tea is cold"; d.follow = lambda: 1 / 0; d.listen(); check("it breaks off in the middle of a sentence: that half is copied", (p.text, s.over, s.copied()), ("The lamp is here.", ["Dictation broke off. The rest is copied"], ["And the tea is cold"]))
    p = Page("", is_password=True); s, d = call(p, on=False); d.on = d.key = True; d.sofar = "my secret word"; d.follow = lambda: 1 / 0; lastsaid.said.clear(); d.listen(); check("  but not when it was for a password box", (s.over, s.copied(), lastsaid.last()), (["Dictation broke off"], [], None))
    # two behind each other, on a page that shows its text late
    p = Page("|"); s, d = call(p); d.add("The lamp is here."); d.finish(); real, box = p.text, dictate.Box.before
    seen = time.perf_counter() + .15; dictate.Box.before = lambda b, k: box(b, k) if time.perf_counter() > seen else "The la"[-k:]
    d = dictate.Dictation(s); d.start(); d.add("The tea is cold."); dictate.Box.before = box; check("the second one waits until the first one shows", p.text, real + " The tea is cold."); d.drop()
    # one line
    check("a new line in a box of one line is one space, and no key", say("", "Buy milk, new line, buy eggs. New paragraph. Tea and more.", many=False), "Buy milk buy eggs. Tea and more.|")
    w = dictate.Box.__new__(dictate.Box); w.sealed = True
    try: w.show("no"); got = ""
    except dictate.NoBox as e: got = str(e)
    check("a box that is only to be read stays as it is", got, "That box is only to be read")


def again():
    lastsaid.said.clear(); s, d = call(Page("")); d.add("Paste what I said."); check("nothing was said yet: these are words like any other", s.desktop.current().text, "Paste what I said."); d.drop("x"); time.sleep(.05); lastsaid.said.clear()
    p = Page(""); p.row = None; s, d = call(p); d.add("The lamp is here."); d.add("It is big."); d.add("Done."); one = lastsaid.last(); check("no box: kept", (one.text, one.lost), ("The lamp is here. It is big.", True))
    p.row = dict(id=1, role="Edit", el=p.el); d = dictate.Dictation(s); d.start(); d.add("Paste what I said."); check("\"paste what I said\" types it", p.text, "The lamp is here. It is big."); d.add("And it is red."); check("  and he goes on behind it", p.text, "The lamp is here. It is big. And it is red."); d.add("Done.")
    check("then it is not lost any more", (lastsaid.last().lost, len(lastsaid.said)), (False, 2)); s, d = call(p); p.text, p.a, p.b = "", 0, 0; d.add("Where did my text go?"); check("so this is a sentence for somebody", p.text, "Where did my text go?"); d.drop(); time.sleep(.05)
    lastsaid.said.clear(); lastsaid.keep("The tea is cold.", True); p = Page(""); s, d = call(p); d.add("Hello Sam."); d.add("Type that again."); check("in the middle of a text these are words", p.text, "Hello Sam. Type that again."); d.drop(); time.sleep(.05)
    lastsaid.said.clear(); lastsaid.keep("The tea is cold.", True); p = Page(""); s, d = call(p); d.add("Where did my text go?"); check("at the start of one, with a text missing, it comes", p.text, "The tea is cold."); d.drop()
    lastsaid.said.clear(); lastsaid.keep("The tea is cold.", True); p = Page(""); s, d = call(p, on=False); dictate.touched, hand = lambda s: None, dictate.touched; d.on = d.key = True; d.add("Paste what I said"); d.finish(); check("with the key held: when he lets go", p.text, "The tea is cold."); dictate.touched = hand
    # what counts, and what does not
    for t in ("paste what i said", "please paste what i just said", "type what i dictated again", "bring back my text", "bring my text back", "insert my last dictation here", "give me back what i said", "type that again", "where did my text go", "what happened to my text", "where is my dictation"): check("means it: " + t, bool(lastsaid.asked(t)))
    for t in ("paste what i said in the meeting", "type what i say", "write what i said to anna", "paste it", "paste that", "type that", "where did my money go", "where did my text message go", "can you type that again for me tomorrow", "bring back the books", "what i said", "my last dictation was long", "bring my textbook back", "put the text back", "where is the text about the lamp", "i know what happened to my text"): check("does not: " + t, bool(lastsaid.asked(t)), False)
    # never kept
    lastsaid.said.clear(); p = Page("", is_password=True); s, d = call(p); d.add("my secret word"); d.add("Done."); check("a password box: not kept and not copied", (lastsaid.last(), s.copied()), (None, []))
    s, d = call(p); d.key = True; d.text = "my secret word"; d.drop("Stopped"); time.sleep(.1); check("  nor when he stops before anything was typed there", lastsaid.last(), None)
    s, d = call(p); d.add("my secret word"); p.row["is_password"] = False; d.add("Go on."); d.add("Done."); check("  nor when he goes on in another box", lastsaid.last(), None)
    lastsaid.keep("my card is 4111 1111 1111 1111"); check("nor a card number", lastsaid.last(), None)
    p = Page(""); s, d = call(p); d.add("The lamp is here."); d.drop("Stopped"); time.sleep(.1); check("stopped: kept as well", lastsaid.last().text, "The lamp is here.")
    p = Page(""); s, d = call(p); d.add("The lamp is here."); p.row["is_password"] = True; d.box.here = lambda session: False; d.sofar = "my secret word"; d.drop("Stopped"); time.sleep(.1); check("said after he went on to a place that is not kept, and stopped there", "secret" in (lastsaid.last() or Fake(text="")).text, False)
    # gone
    for k in range(6): lastsaid.keep(f"text {k}")
    check("only the last few", [x.text for x in lastsaid.said], ["text 3", "text 4", "text 5"]); lastsaid.said[-1].at -= 700; check("too old: not given out", lastsaid.last().text, "text 4"); lastsaid.forget(); check("  and thrown away", len(lastsaid.said), 2)
    lastsaid.said[0].at -= 300; lastsaid.forget(time.time() - 60); check("forget the last minute", [x.text for x in lastsaid.said], ["text 3"]); dictate.Box.open_end = (1, "x"); d.text = "x"; lastsaid.forget(0, Fake(dictation=d)); check("forget everything", (lastsaid.said, dictate.Box.open_end, d.text, d.box), ([], (), "", None))
    # in a call
    import undo
    p = Page("Well. "); s, d = call(p, on=False); asked = []; past = undo.Past()
    host = Fake(said="Where did my text go?", order=None, hands=None, terppilot=Fake(risk=lambda *a: None, past=past), system=s.host.system, approve=lambda *a: asked.append(a) or False); kind = styles.Styles.__new__(styles.Styles); kind.host = host; one = styles.kept.look; styles.kept.look = lambda: styles.kept
    try:
        lastsaid.keep("The tea is cold."); check("forget what I dictated", (kind.quick("forget what i dictated"), kind.serve(dict(do="saved", act="forget"), None)[:4], lastsaid.said), (dict(do="saved", act="forget"), "Done", []))
        check("nothing there: not for here", kind.quick("where did my text go"), None); lastsaid.keep("The tea is cold.", True); step = kind.quick("where did my text go"); check("in a call", step, dict(do="saved", act="where")); kind.serve(step, p); check("  it is typed", p.text, "Well. The tea is cold.")
        check("  and can be taken back", len(past.done), 1); past.done[0].back(); check("  all of it", p.text, "Well. "); check("  asked again: it was typed, and is copied", (kind.serve(step, p), s.copied()), ("It was typed where your cursor was then. I copied it as well.", ["The tea is cold."]))
        past.add("text", "x"); check("something else was typed for him since: that is meant", kind.quick("type that again"), None); host.said = "What is on this page?"
        try: kind.serve(dict(do="saved", act="again"), p); got = "typed"
        except styles.Trouble: got = "no"
        check("a page that asks for it gets nothing without his yes", (got, len(asked), p.text), ("no", 1, "Well. ")); host.said = "Paste what I said"; p.row = None; check("no box: copied", (kind.serve(dict(do="saved", act="again"), p), s.copied()[-1]), ("Click into the box first. I still have it, and copied it.", "The tea is cold."))
        p.row = dict(id=1, role="Edit", el=p.el, is_password=True); had = len(s.copied())
        try: kind.serve(dict(do="saved", act="again"), p); got = ""
        except styles.Trouble as e: got = str(e)
        check("a password box: neither typed nor copied", (got, len(s.copied()), p.text), ("not into a password box", had, "Well. "))
    finally: styles.kept.look = one


if __name__ == "__main__":
    parts = [middle, behind, lost, again]
    for part in parts:
        if len(sys.argv) < 2 or part.__name__ in sys.argv: part()
    print(f"{n - len(bad)} of {n}" + "   FAILED" * bool(bad)); sys.stdout.flush(); sys.exit(bool(bad))
