"""Dictation into an editor that behaves like the real ones: slow, with lists and quotes of its own, full, of one line, or silent about what stands in it. Whole dictations, by chance but always the same ones.

    python lab/typing_sim_test.py                 the fixed cases, a few hundred dictations, and how many backspaces a dictated letter costs
    python lab/typing_sim_test.py 5000 7          so many of them, from this seed on, to look for more
"""
from here import LAB, ROOT
import random, re, sys
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import time
import dictate, joins, lastsaid, lazy, outline, signs, styles
bad, n, unmade = [], 0, len(lazy.todo)


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


class Clock:
    """Time that only passes when somebody waits, so that a slow page costs no time here."""
    now = 1000.0
    def sleep(c, s): c.now += s
    def perf_counter(c): c.now += 1e-5; return c.now
    monotonic = time = perf_counter


clock = dictate.time = dictate.undo.time = Clock()
dictate.Box.untouched = lambda b: True          # nobody else is typing
dictate.native.u.GetAsyncKeyState = lambda key: 0
dictate.privacy.names.shut = lambda *a: None
dictate.gaming.closed = lambda *a: None
lastsaid.threading = Fake(Timer=lambda *a: Fake(start=lambda: None))          # else each dictation leaves one that waits for ten minutes


class Range:
    """A piece of what the page shows, as Windows' accessibility hands it out."""
    def GetEnclosingElement(self): return type("El", (), dict(CurrentFrameworkId="Win32"))
    def __init__(r, box, a, b): r.box, r.a, r.b = box, a, b
    text = property(lambda r: r.box.text)
    def Clone(r): return Range(r.box, r.a, r.b)
    def Compare(r, other): return r.box is other.box and (r.a, r.b) == (other.a, other.b)
    def Select(r): r.box.a, r.box.b = r.a, r.b
    def GetText(r, most): t = r.text[r.a:r.b]; return t if most < 0 else t[:most]
    def set(r, end, at):
        at = max(0, min(len(r.text), at))
        if end: r.b, r.a = at, min(r.a, at)
        else: r.a, r.b = at, max(r.b, at)
    def MoveEndpointByUnit(r, end, unit, by):
        was = r.b if end else r.a
        r.set(end, was + by)
        return (r.b if end else r.a) - was
    def CompareEndpoints(r, mine, other, its): return (r.b if mine else r.a) - (other.b if its else other.a)
    def MoveEndpointByRange(r, mine, other, its): r.set(mine, other.b if its else other.a)


class Editor:
    """One box with a cursor ("|") or something marked ("[...]"). slow: seconds until the page has done a key. most: letters it takes. lists: "- " or "1. " at the start of a line becomes a list, and the
    mark is gone from the text. curly: it turns quotes round. fixes: it puts words right by itself, as Word does. tells: can anybody read it?"""
    tap = None
    def __init__(e, text="|", slow=0, most=None, many=True, tells=True, lists=False, curly=False, fixes=False, app="pad", label="", url="", title=""):
        e.b, e.a = (text.index("]") - 1, text.index("[")) if "[" in text and "|" not in text else [text.index("|")] * 2
        e.text = text.replace("|", "") if "|" in text else text.replace("[", "").replace("]", "")
        e.slow, e.most, e.many, e.lists, e.curly, e.fixes, e.app, e.url, e.title, e.at = slow, most, many, lists, curly, fixes, app, url, title, dict(window_id=1)
        e.first, e.marked = text, e.b > e.a
        e.todo, e.presses, e.made = [], 0, 0
        e.before, e.behind = e.text[:e.a], e.text[e.b:]
        e.el = Fake(CurrentHasKeyboardFocus=True, CurrentIsPassword=False, GetCurrentPattern=lambda _: Fake(QueryInterface=lambda _: e.words())) if tells else None
        e.row = dict(id=1, role="Edit", el=e.el, label=label)
    def words(e): return e
    def GetSelection(e):
        e.go()
        at = Range(e, e.a, e.b)
        return Fake(Length=1, GetElement=lambda _: at)
    @property
    def DocumentRange(e):
        e.go()
        return Range(e, 0, len(e.text))
    def quit(e): return False
    def aimed(e): pass
    def read(e): return e
    def cursor(e): return e.row
    def lines(e, box): return e.many
    def value_of(e, row): e.go(); return e.text
    def go(e, all=False):
        while e.todo and (all or e.todo[0][0] <= clock.now): e.do(e.todo.pop(0)[1])
    def later(e, key): e.todo.append((clock.now + e.slow, key)); e.go()
    def write(e, text, many, send=None):
        assert many or "\n" not in text, "a new line in a box of one line"
        if send: return send(text)
        for c in text: e.later(c)
    def chars(e, text, sure, stay, between):
        for i, c in enumerate(text):
            (between if i else stay)()
            e.later(c)
    def chord(e, name, stay):
        assert name == "shift+enter"
        stay(); e.later("\n")
    def key(e, name, stay=None):
        assert name == "backspace"
        if stay: stay()
        e.presses += 1; e.later(None)
    def do(e, c):
        if c is None:
            size = 0 if e.b > e.a or not e.a else joins.odd(e.text[:e.a])
            e.text, e.b = e.text[:e.a - size] + e.text[e.b:], e.a - size; e.a = e.b; return
        if e.curly and c in "\"'": c = ("\u201c\u201d" if c == '"' else "\u2018\u2019")[bool(e.text[:e.a].strip()) and not e.text[e.a - 1].isspace()]
        if e.most is not None and len(e.text) - e.b + e.a >= e.most: return
        e.text = e.text[:e.a] + c + e.text[e.b:]; e.a = e.b = e.a + 1
        if e.fixes and c == " ":
            for was, now in (("...", "\u2026"), ("teh", "the"), ("i", "I"), ("--", "\u2014"), ("dont", "don't"), ("(c)", "\u00a9")):
                if re.search(rf"(?<!\w){re.escape(was)} $", e.text[:e.a]): e.text = e.text[:e.a - len(was) - 1] + now + " " + e.text[e.a:]; e.a = e.b = e.a + len(now) - len(was)
        line = e.text[:e.a].rpartition("\n")[2]
        if e.lists and c == " " and re.fullmatch(r"(?:[-*+]|\d+[.)]|#{1,3}|\[\]) ", line): e.text, e.a, e.made = e.text[:e.a - len(line)] + e.text[e.a:], e.a - len(line), e.made + 1; e.b = e.a
    def shown(e): e.go(True); return e.text[:e.a] + "|" + e.text[e.b:]
    def mine(e): e.go(True); return e.text[len(e.before):len(e.text) - len(e.behind)]           # what the dictation has put there


class Talk:
    """A person who dictates into it. The words come in one by one, as the listener reads them again and again."""
    def __init__(t, e):
        dictate.Box.latest = dictate.Box.open_end = ()
        t.go_on(e)
    def go_on(t, e):
        t.e, t.pushed, t.over, t.twice = e, [], [], False
        s = Fake(desktop=Fake(current=lambda: e, front=None, known=lambda h: e), hands=None, terppilot=Fake(risk=lambda step, w: None), push=lambda **m: t.pushed.append(m), log=lambda *a, **k: t.pushed.append(dict(t="log", a=a, **k)), dictated=t.over.append)
        s.host = Fake(system=Fake(clip=Fake(text=lambda x: t.pushed.append(dict(t="clip", text=x)))))
        t.d = dictate.Dictation(s); t.d.on = True; t.last = ""
    def grow(t, text, by=1, r=None):
        """by: how many words come between two readings. The rest of it follows with the breath. r: the listener changes its mind about marks and capitals from one reading to the next."""
        d, all, last = t.d, text.split(" "), t.last
        before = d.raw
        for k in range(1, len(all), by):
            got = (before + " " if before else "") + " ".join(all[:k] if not r else [unsure(w, r) for w in all[:k]])
            sure, last = dictate.agreed(last, got), got
            d.sofar = got; new = d.all(sure)
            if len(new) > len(d.text): d.show(new)
            clock.now += .3
        d.raw = (before + " " if before else "") + text; d.text, d.sofar = d.all(d.raw), ""; d.show(d.text, True); t.last = d.raw; clock.now += .3
    def say(t, *said):
        for x in said: t.d.add(x); t.last = ""; clock.now += .5
        return t
    def done(t):
        t.d.finish()
        if t.d.checked: t.d.checked.join(9); t.over += [m["text"] for m in t.pushed if m["t"] == "note"]          # what a slow box, or a full one, is told afterwards
        return t.e
    def copied(t): return [m["text"] for m in t.pushed if m["t"] == "clip"]
    def logs(t): return [m for m in t.pushed if m["t"] == "log"]


def unsure(word, r):
    """A word as another reading may have it: with a comma or without, a full stop, another capital."""
    if r.random() > .06: return word
    bare = word.rstrip(".,!?"); return r.choice([bare, bare + ",", bare + ".", bare[:1].swapcase() + bare[1:]]) if bare.isalpha() else word


style = styles.kept.style
def kind(name): styles.kept.style = (lambda *a: name) if name else style


LINES = [x for x in Path(LAB, "plaintalk.txt").read_text(encoding="utf-8").splitlines() if x.strip()]
EXTRA = ["Numbered list. Buy milk. Next item, call the bank. Next item, water the plants. End list.", "We need three things. Bullet point milk. Bullet point eggs. Bullet point the big lamp.", "I want to buy, bullet list, milk, next bullet, eggs, next bullet, bread.", "Heading shopping. We go on Friday.", "To-do item call the bank. To-do item buy a lamp.",
         "He said quote we are late unquote and left.", "The first line is here. New line. The second one is there. New paragraph. And this is the third.", "That is great, smiley face emoji. See you there.", "See you \U0001f468\u200d\U0001f469\u200d\U0001f467 and \u2764\ufe0f on Monday.", "The meeting is on Tuesday. No, make that Thursday.", "It costs twenty five dollars and we need three of them.",
         "Well... teh lamp and i think we go... or not... but teh tea is on friday, sorry, on saturday.", "i dont know... it is ten, sorry, eleven dollars for teh tea.", "I met Anna. New line. Bullet point tea. Bullet point sub bullet green. Bullet point milk.", "We pay on Monday, comma, or never exclamation mark", "I want milk. Scratch that. I want tea."]
AROUND = ["|", "|", "I think |we should go.", "I think| we should go", "The lamp is here.|", "Hello Sam. |The tea is cold.", "Dear Anna,\n\n|\n\nBest", "To do\n\u2022 |", "To do\n1. Tea\n2. |", "- |", "See (|) there", "We need [five] chairs.", "[All of this]", "My own words |", "Tea \U0001f44d|", "x\n|"]


def bare(text): return re.findall(r"[^\W_]+|[\u2190-\U0001faff]", re.sub(r"['\u2019\u2018]", "", outline.plain(re.sub(r"(?<!\S)\d+[.)](?=\s)", "", signs.bare(text)))).casefold())


def one(seed, loud=False):
    """One dictation, by chance. Says what is wrong with it, or nothing."""
    r = random.Random(seed)
    how = dict(slow=r.choice([0, 0, .02, .1, .25]), many=r.random() < .8, tells=r.random() < .85, lists=r.random() < .3, curly=r.random() < .3, fixes=False)
    how["fixes"] = how["tells"] and r.random() < .15           # it puts words right, and nobody can see it: then nothing can be known
    full = r.random() < .1 and how["tells"] and not how["fixes"]           # full and silent: nobody can know
    around = r.choice([x for x in AROUND if how["many"] or "\n" not in x])
    if full: how["most"] = len(around) + r.randint(5, 60)
    if how["lists"]: how["app"] = "winword"
    way = r.choice([None, None, None, "casual", "chat", "mail", "search", "code", "cell"]) if not how["lists"] else None
    kind(way); e = Editor(around, **how); t = Talk(e); log = [around, how, way]
    try:
        for _ in range(r.randint(1, 4)):
            what = r.random()
            if what < .12 and t.d.text: log.append("Scratch that."); t.say("Scratch that."); t.last = ""
            elif what < .2 and t.d.text: log.append("settle"); t.d.settle()
            elif what < .28 and not how["fixes"]: log.append("AGAIN"); t.done(); clock.now += r.choice([0, 3]); wrong = look(t, full, way); t.go_on(e); t.twice = True
            else: x = r.choice(EXTRA if r.random() < .4 else LINES); log.append(x); t.grow(x, r.choice([1, 1, 2, 3]), r.choice([None, r]))
            if what < .28 and "wrong" in locals() and wrong: return wrong, log
        t.done()
        return look(t, full, way), log
    except Exception as x: return f"{type(x).__name__}: {x}", log
    finally: kind(None)


def look(t, full, way):
    e, d = t.e, t.d; e.go(True)
    if t.logs(): return f"broke: {t.logs()}"
    if not e.text.startswith(e.before) or not e.text.endswith(e.behind): return f"letters that were there: {e.shown()!r}"
    mine, last = e.mine(), d.box.typed if d.box else ""
    if e.made: return f"the program made a list of its own: {mine!r}"
    if full: gone = [w for w in bare(" ".join(d.earlier + [d.text]))[:-1] if w not in bare(mine + " " + " ".join(t.copied()))]; return f"lost in a full box: {gone} {mine!r} {t.copied()} {t.over}" if gone else None
    if e.fixes and (d.earlier or not joins.fold(mine).endswith(joins.fold(last))):
        said = bare(" ".join(d.earlier + [d.text])); got = bare(mine); shape = lambda w: {"teh": "the", "dont": "don't"}.get(w, w).replace("'", "")
        return None if dictate.STAYS in [m.get("text") for m in t.pushed] or [shape(w) for w in got] == [shape(w) for w in said] else f"put right by the program: {mine!r} for {d.earlier} {d.text!r}"
    if d.earlier: return f"it went on in a new place: {d.earlier} {mine!r}"
    seen = joins.fold(last if e.many else last.replace("\n", " "))
    if d.box and not joins.fold(mine).endswith(seen): return f"typed is not what stands there: {mine!r} {last!r}"
    if "  " in mine.replace("\n  ", "\n") or mine and re.search(r"\S  \S", e.text): return f"two spaces: {e.text!r}"
    if d.text:
        if bare(last) != bare(d.text): return f"the words: {last!r} for {d.text!r}"
        if not t.twice:
            p = Talk(Editor(e.before + "|" + e.behind if not e.marked else e.first, many=e.many, tells=bool(e.el), app=e.app)); dictate.Box.latest = (); p.d.old = p.d.text = d.text; p.d.show(d.text, True)
            if p.d.box.typed != last: return f"said in one go it is another text: {last!r} {p.d.box.typed!r}"
    if t.copied(): return f"copied for nothing: {t.copied()} {t.over}"


def fixed():
    """What went wrong in here once."""
    def into(box, *said, style=None, **how): kind(style); e = Editor(box, **how); t = Talk(e); t.say(*said); t.done(); kind(None); return e.shown(), t.over, t.copied()
    items = "Numbered list. Buy milk. Next item, call the bank."
    check("behind a number that stands there, the list goes on from it", into("1. Tea\n2. |", items)[0], "1. Tea\n2. Buy milk\n3. Call the bank|")
    check("  in its own way", into("1) Tea\n2) |", items)[0], "1) Tea\n2) Buy milk\n3) Call the bank|"); check("  behind a dash with dashes", into("- Tea\n- |", items)[0], "- Tea\n- Buy milk\n- Call the bank|"); check("  and behind a dot with dots", into("\u2022 |", items)[0], "\u2022 Buy milk\n\u2022 Call the bank|")
    check("  a new list after it counts for itself", into("4. |", items + " End list.", items)[0], "4. Buy milk\n5. Call the bank\n\n1. Buy milk\n2. Call the bank|"); check("  and in an empty box all is as it was", into("|", items)[0], "1. Buy milk\n2. Call the bank|")
    check("a list in the middle of a cell: no new line, which would go to the next cell", into("I think|", items, style="cell")[0], "I think 1) Buy milk, 2) Call the bank|")
    check("a full box: no false success, and all of it is copied", into("My own words.|", "The lamp is here.", most=13), ("My own words.|", ["The box took none of it. It is copied"], ["The lamp is here."]))
    check("a partial word is copied from its start, with no repeated keys", into("|", "The lamp is here.", most=7), ("The lam|", ["The box took only part of it. The rest is copied"], ["lamp is here."]))
    check("  a slow one is not full", into("My own words.|", "The lamp is here.", slow=.9)[1:], (["Done. 4 words typed"], []))
    check("Word makes one letter of three dots: what comes before them can still be put right", into("|", "We meet on Friday... or so.", "No, make that Monday.", "Scratch that.", fixes=True)[0], "|")
    e = Editor(); t = Talk(e); d = t.d; d.show("Well I think we should go home"); d.show("Well, I think we should go home now"); check("a comma far back waits for the rest", (e.shown(), e.presses), ("Well I think we should go home now|", 0))
    d.show("Well, I thought we should go home now"); check("  another word does not", e.shown(), "Well, I thought we should go home now|"); d.show("well I thought we should go home now", True); check("  and at the rest all of it is as it was read last", e.shown(), "well I thought we should go home now|")
    e = Editor("Mine. | End.", fixes=True); t = Talk(e)
    t.d.show("I dont"); t.d.show("I dont know teh time.", True)
    check("a correction across two readings", e.shown(), "Mine. I don't know the time.| End.")
    for changed in ("number", "focus", "password", "selection"):
        e = Editor(); t = Talk(e); send = e.later
        def interrupt(c):
            send(c)
            if e.text == "12 ":
                if changed == "number": e.text = "21 "
                if changed == "focus": e.el.CurrentHasKeyboardFocus = False
                if changed == "password": e.el.CurrentIsPassword = True
                if changed == "selection": e.a = 0
        e.later = interrupt
        t.d.show("12 "); t.d.show("12 apples", True)
        check("a change of " + changed + " is not a spelling fix", e.text, "21 " if changed == "number" else "12 ")
        if changed == "password": check("private words stay off the clipboard", (t.done().text, t.copied()), ("12 ", []))


def speed():
    """What he would feel. The waits are counted on the clock that only waiting moves, so a busy PC changes nothing; only the rules themselves are timed for real."""
    def good(name, ok, what): check(name, ok or what)
    def end(box="So. |", again=False, silent=False, **how):
        """From letting go to the text, and to "it is over", in ms; and how often the box was asked."""
        e = Editor(box, **how); t = Talk(e); d, at = t.d, {}
        if silent: e.words = lambda: Fake(GetSelection=lambda: Fake(Length=1, GetElement=lambda _: Range(e, 0, 0)), DocumentRange=Range(e, 0, 0))
        if again: t.say("The tea is cold."); t.done(); t.go_on(e); d = t.d
        send, words, asked = e.later, e.words, []; e.later = lambda c: (at.setdefault("text", clock.now), send(c)); e.words = lambda: (asked.append(1), words())[1]
        d.s.dictated = lambda *a: at.update(over=clock.now, asked=len(asked)); d.key, d.raw, begun = True, "I think we should meet on Friday.", clock.now; t.done()
        if silent:
            check("missing echo: only the first letter and a complete recovery copy", (e.text, t.copied()), ("TI" if again else "I", ["I think we should meet on Friday."]))
        else:
            check("nothing pending or copied when typing finishes", (e.todo, t.copied()), ([], []))
        return round(1000 * (at["text"] - begun)), round(1000 * (at["over"] - begun)), at["asked"]
    for name, how in dict({"an empty box": dict(box="|"), "behind other words": {}, "before a signature": dict(box="Hi Sam,\n\n|\n\nBest"), "one line": dict(many=False), "a box that tells nothing": dict(tells=False)}).items():
        text, over, asked = end(**how)
        guard = 25 if how.get("tells", True) else 0
        good(f"{name}: only the selection check before typing", guard <= text <= over < guard + 5 and asked <= 8, (text, over, asked))
    # A guarded page must echo the first letter before the next piece and
    # confirm the last one before success. No per-character wait for an append.
    for slow in (.05, .1, .3, .9):
        text, over, asked = end(slow=slow)
        good(f"the page is {1000 * slow:.0f} ms late: two readbacks", 25 <= text < 30 and 2000 * slow <= over - text < 2000 * slow + 5 and asked <= 8, (text, over, asked))
    text, over, _ = end(again=True); good("right behind the one before it", 25 <= text <= over < 30, (text, over))
    text, over, _ = end(again=True, slow=.6); good("  on a slow page: only the new text needs confirming", 25 <= text < 30 and 1200 <= over - text < 1205, (text, over))
    first, then = end("|", silent=True), end("|", again=True, silent=True)
    good("missing readback times out once, no blind retry", all(25 <= text < 30 and 1500 <= over - text < 1505 for text, over, _ in (first, then)), (first, then))
    good("most rules are only made when they are needed", unmade > 200, unmade); lazy.warm(); check("  and a dictation makes them all", lazy.todo, [])
    whole, took = " ".join(LINES), {}
    for size in (50, 200, 500):
        some = [whole[whole.find(" ", at) + 1:][:size] for at in range(0, len(whole) - 600, 3000)]; took[size] = 0
        for x in some: took[size] += min(cpu(dictate.written, x) for _ in range(3)) / len(some)
    print("      ms for one reading of so many letters:", {k: round(v, 1) for k, v in took.items()}); good("the rules are quick, also on an old PC", took[50] < 10 and took[200] < 30 and took[500] < 80, took)


def cpu(do, *a): t = time.perf_counter(); do(*a); return 1000 * (time.perf_counter() - t)


def chance(many, first):
    wrong = 0
    for seed in range(first, first + many):
        what, log = one(seed)
        if what: wrong += 1; print("FAIL  seed", seed, what[:400], "\n       ", log, flush=True)
    check(f"{many} dictations by chance", wrong, 0)


def cost(lines, r=None):
    """Backspaces for each letter that was dictated, word by word."""
    keys = letters = 0; worst = []
    for x in lines:
        t = Talk(e := Editor()); t.grow(x, 1, r); t.done(); keys += e.presses; letters += len(e.mine()); worst.append((e.presses, x))
    return keys / letters, sorted(worst, reverse=True)


if __name__ == "__main__":
    many, first = (int(x) for x in (sys.argv[1:] + ["400", "1"][len(sys.argv) - 1:])[:2])
    fixed(); speed(); chance(many, first)
    c, worst = cost(LINES[::5]); print(f"{c:.4f} backspaces for each letter; most: {worst[:3]}"); check("a listener that is sure of its words: hardly any", c < .01)
    c, worst = cost(LINES[::5], random.Random(5)); print(f"{c:.4f} when it changes its mind about marks and capitals; most: {worst[:3]}"); check("  one that is not: still few", c < .5)
    print(f"{n - len(bad)} of {n}   {'FAILED' if bad else 'all right'}"); sys.exit(bool(bad))
