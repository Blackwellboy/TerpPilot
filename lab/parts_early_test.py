"""The first parts of a longer request begin while he is still saying it: which ones, when, and what becomes of them once he is done. Stand-ins only: no window, no sound, no model.

    python lab/parts_early_test.py

src/begun.py goes by the words, so most of this is sentences that grow the way the live voice writes them down: word by word, and with words that are only half there. Then the real session and
the real quick steps with a desktop that only counts what it was told to open, in the time that speech takes.
"""
import os, queue, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src")); sys.stdout.reconfigure(encoding="utf-8")
import app, begun, pilot, tongue, words

good = []
def ok(name, yes, seen=""):
    good.append(bool(yes))
    if not yes or "-v" in sys.argv: print("PASS" if yes else "FAIL", name, "" if yes else f"  {seen}", flush=True)


def grown(text, half=False):
    """The same words as they come in. half: each longer word is there in two pieces, as the voice service sends them."""
    out, at = [], 0
    for word in text.split(" "):
        if half and len(word) > 3: out.append(text[:at + (len(word) + 1) // 2])
        at += len(word); out.append(text[:at]); at += 1
    return out


def begins(row, after=None):
    """What begins, and how many words were there. after: takes the place of begins(), to see a part that is still being done."""
    b, out = begun.Begun(), []
    for text in row:
        if b.hears(text): out.append((b.next, len(text.split()))); b.begins().done = True; b.busy = False
    return out, b


# What he says, and what of it is there before he is done
EARLY = {"en": [
    ("open Notepad, open Spotify, and then write my shopping list", ["open Notepad", "open Spotify"]),
    ("open Notepad and open Spotify and then turn the volume down to ten", ["open Notepad", "open Spotify"]),
    ("Open Spotify, then play some jazz for me.", ["Open Spotify"]),
    ("go to YouTube and search for lofi beats", ["go to YouTube"]),
    ("Hey TerpPilot, can you open Discord and then write hi to Sam", ["open Discord"]),
    ("please open the calculator and then work out 12 times 9", ["open the calculator"]),
    ("switch to the Gmail tab and read me the newest mail", ["switch to the Gmail tab"]),
    ("scroll down, open the first result and tell me what it says", ["scroll down"]),
    ("open Notepad and close it again", ["open Notepad"]),
    ("launch Word, bring up Excel, and copy the table over there", ["launch Word", "bring up Excel"]),
    ("open Chrome and then go to Reddit and find a post about keyboards", ["open Chrome", "go to Reddit"]),
    ("open Steam, close Discord, and open Spotify", ["open Steam"]),
    ("open Notepad and type hello world, then open Spotify and play something", ["open Notepad"]),
    ("Take me to Twitch, and then look who is live", ["Take me to Twitch"]),
    ("scroll to the bottom and click on the last link", ["scroll to the bottom"]),
], "de": [
    ("Öffne Spotify und dann schreib eine Einkaufsliste mit Milch", ["Öffne Spotify"]),
    ("Öffne Notepad, öffne Spotify und such nach Jazz", ["Öffne Notepad", "öffne Spotify"]),
    ("Geh zu YouTube und such nach einem Rezept für Brot", ["Geh zu YouTube"]),
    ("Scroll nach unten und lies mir den letzten Absatz vor", ["Scroll nach unten"]),
], "es": [
    ("Abre Spotify y luego escribe una lista de la compra", ["Abre Spotify"]),
    ("Abre YouTube, busca una receta de pan y pon la primera", ["Abre YouTube"]),
    ("Ve a Reddit y busca algo sobre teclados", ["Ve a Reddit"]),
    ("Abre Notepad y abre Spotify y después escribe mi lista", ["Abre Notepad", "abre Spotify"]),
]}
# Nothing begins: it is one request, or what comes later can change what stands in front of it, or it is no kind of thing that may begin early
NOTHING = {"en": [
    "open Notepad", "open Notepad and Spotify", "open the second result and pay for the order", "open Black and White and then start a new game",
    "don't open Notepad, open Spotify and play something", "do not open Notepad and then write my list",
    "if it rains open Notepad and write that down", "when the download is done open Spotify and play jazz", "tomorrow open Notepad, open Spotify and write my list",
    "every morning open Gmail and read me the news", "in ten minutes open Spotify and play some jazz", "remind me to open Notepad and write my list",
    "tell Codex to open the project and run the tests", "ask Claude to open Notepad and then write a poem", "tell Anna to open the door and start the car",
    "how do I open Notepad and write something in it", "write: open Notepad, open Spotify, and then go home", "type open Notepad and then open Spotify", "say \"open Notepad and open Spotify\" in German",
    "what happens when I open Notepad and then close it", "search for how to open and close a tent", "I was going to open Notepad and then write my list",
    "close Discord, open Spotify, and then play some jazz", "delete the last line and open Notepad", "send it to Priya and open Spotify", "press Enter and then open Spotify",
    "turn the volume down and open Spotify", "pause the music and open Notepad", "play some jazz and open Notepad", "set a timer for ten minutes and open Notepad",
    "open the settings and turn off Bluetooth", "uninstall Spotify and open Notepad", "open the Spotify uninstaller and remove it all", "open my wallet and send ten dollars", "open the call with Sam and mute me",
    "sign out and open the login page", "buy the first one and open my orders", "Sam, can you open the door and then bring the box",
    "open that and then click on the first link", "open Notepad, accept the offer, open Spotify and then go home", "open the file I saved yesterday and then print it for me",
    "should I open Notepad and write that down?", "Did you open Notepad and then write my list?",
], "de": [
    "Öffne nicht Notepad, sondern öffne Spotify und spiel etwas", "Wenn der Download fertig ist, öffne Spotify und spiel Jazz", "Morgen öffne Notepad und schreib meine Liste",
    "Wie öffne ich Notepad und schreib dann etwas hinein", "Schließ Discord und öffne Spotify", "Erinnere mich daran, öffne Notepad und schreib die Liste", "Sag Codex, öffne das Projekt und starte die Tests",
], "es": [
    "No abras Notepad, abre Spotify y pon algo", "Si llueve abre Notepad y escribe algo", "Mañana abre Notepad y escribe mi lista", "Cierra Discord y abre Spotify", "Cómo abro Notepad y escribo algo",
    "Recuérdame abrir Notepad y escribir mi lista",
]}
# He takes something back in the middle. Only what had begun before the first sign of it counts, and nothing after it
CHANGES = {"en": [
    ("open Notepad, no wait, open Spotify, and then play some jazz", []), ("open Notepad, open Spotify, actually open Discord and then write hi", ["open Notepad"]),
    ("open Spotify, I mean open Discord and then write hi to Sam", []), ("open Notepad and open Spotify, not that, open Discord and then write hi", ["open Notepad"]),
    ("open Notepad, open Spotify, scratch that, open Discord and write hi", ["open Notepad"]), ("open Notepad, wait, open Spotify and then play some jazz", []),
    ("open Notepad and open Spotify when I am done with this", ["open Notepad"]), ("open Notepad, open Spotify if it is not running, and open Discord", ["open Notepad"]),
    ("open Notepad, stop, open Spotify and then play some jazz", []), ("open Notepad, open Spotify and open Discord tomorrow at nine", ["open Notepad", "open Spotify"]),
], "de": [
    ("Öffne Notepad, nein, öffne Spotify und dann spiel etwas", []), ("Öffne Notepad, ich meine, öffne Spotify und spiel Jazz", []), ("Öffne Notepad, warte, öffne Spotify und spiel Jazz", []),
    ("Öffne Notepad und öffne Spotify, doch nicht, öffne Discord und schreib hallo", ["Öffne Notepad"]),
], "es": [
    ("Abre Notepad, no, abre Spotify y luego pon algo", []), ("Abre Notepad, espera, abre Spotify y pon algo", []), ("Abre Notepad, quise decir, abre Spotify y pon jazz", []),
    ("Abre Notepad y abre Spotify, mejor no, abre Discord y escribe hola", ["Abre Notepad"]),
]}
# The voice service changes its mind about words that it has written already
ROWS = [
    ("open note becomes open Notion", ["open", "open note", "open Notion", "open Notion and", "open Notion and write", "open Notion and write my", "open Notion and write my list"], ["open Notion"]),
    ("the name changes while the next part begins", ["open Spot", "open Spot and play some", "open Spotify and play some jazz", "open Spotify and play some jazz music"], ["open Spotify"]),
    ("it never reads the same twice", ["open Spot and play some", "open Sport and play some", "open Sports and play some", "open Spotify and play some"], []),
    ("the same transcript twice proves nothing", ["open Spotify and play some", "open Spotify and play some", "open Spotify and play some"], []),
    ("what has begun reads differently now", ["open Notepad and open Spot", "open Notepad and open Spotify", "open Notebook and open Spotify and write my", "open Notebook and open Spotify and write my list"], ["open Notepad"]),
    ("a no in front of it, added later", ["open Notepad and write my", "don't open Notepad and write my", "don't open Notepad and write my list"], []),
    ("the word grows behind the joint", ["open Notepad and", "open Notepad and o", "open Notepad and open", "open Notepad and open S"], []),
    ("no is the beginning of Notion", ["open Spotify and open", "open Spotify and open No", "open Spotify and open Notion", "open Spotify and open Notion now"], ["open Spotify"]),
    ("everything at once, and then the end", ["open Notepad, open Spotify, and then write my shopping list"], []),
]


def sentences():
    n = {True: 0, False: 0}
    for code in ("en", "de", "es"):
        tongue.use(code)
        for text, want in [*EARLY[code], *((x, []) for x in NOTHING[code]), *CHANGES[code]]:
            for half in (False, True):
                got, _ = begins(grown(text, half))
                had = [x for x, _ in got]
                ok(f"{code}{' in halves' if half else ''}: {text}", had == want or (text, want) in CHANGES[code] and had == want[:len(had)], got)        # how far it came before he took it back depends on how the words come in
                ok(f"{code}: never before the next part has begun: {text}", all(at > len(" ".join(want[:i + 1]).split()) + 1 for i, (_, at) in enumerate(got)), got)
            n[bool(want)] += 1
    tongue.use("en")
    for name, row, want in ROWS: got, _ = begins(row); ok(name, [x for x, _ in got] == want, got); n[bool(want)] += 1
    for joint, first in ((" , ; . ", "open Notepad , ; "), (" , ; . then ", "open Notepad"), ("...", ""), (" ", "")):
        start = "open Notepad" + joint
        parts, at = begun.cut(start + "write more")
        want = ([(first, len(start))], len(start)) if first else ([], 0)
        ok(f"punctuation before a verb: {joint!r}", (parts, at) == want, (parts, at))
    print(f"{sum(n.values())} sentences, {n[False]} of them begin nothing early"); ok("at least 40 sentences, and half of them begin nothing", sum(n.values()) >= 40 and n[False] * 2 >= sum(n.values()), n)


# ---- the real session and the real quick steps ----------------------------------------------
LAG, PACE, EAR = 1.1, .3, .26           # as in pauses_test.py: how far the live voice's words are behind his, seconds for one word of his, and until this PC's ears have a phrase


class Page:
    """A page with nothing on it but its tabs. It can be scrolled."""
    app, tabs, body, snapshot, options, asks, canvas, blind, rows, text = "chrome.exe", [dict(id=20, role="TabItem", label="A song", selected=True, at=(1, 1))], [], "x", {}, "", False, False, {}, "A page."
    def __init__(p, call, name="Home", url="https://a.example/", window=1): p.call, p.title, p.url, p.at = call, name, url, dict(window_id=window)
    def tap(p): raise AssertionError("nothing is pressed in this test")
    def glance(p): return p
    def read(p): return p
    filled = recent = steady = lambda p, *a: p.body
    def scroll(p, way): p.call.does("scroll", way)
    def describe(p): return f"Window: {p.title}"
    def see(p): return None


class Desktop:
    """Knows some apps, and writes down what it was told to open. slow: seconds until a window is there."""
    seen, apps, slow = {}, ("notepad", "spotify", "discord", "calculator", "steam", "uninstall spotify"), .15
    def __init__(d, call): d.call, d.page = call, Page(call)
    def has(d, name): return name in d.apps
    def running(d, name): return None
    def elsewhere(d, pick, here=None): return None
    def current(d): return d.page
    def describe(d, w=None): return ""
    def comes(d, kind, name, url):
        d.call.does(kind, name); end = time.perf_counter() + d.slow
        while time.perf_counter() < end:
            time.sleep(.01); d.call.terppilot.check()
        d.page = Page(d.call, name, url, d.page.at["window_id"] + 1); return d.page
    def open(d, name, *a, **k): return d.comes("open", name.casefold(), "")
    def go(d, url, stay=True, current=None): return d.comes("go", url, url)


class Brain:
    long, name, slow = 10 ** 9, "b", False
    def __init__(b): b.asked, b.dropped = [], False
    def gone(b): return False
    def drop(b): b.dropped = True; return True
    def ask(b, prompt, feed, picture=None):
        b.asked.append(prompt); b.dropped, end = False, time.perf_counter() + .3
        while time.perf_counter() < end and not b.dropped: time.sleep(.01)
        if not b.dropped: feed('{"do":"answer","say":"ok"}\n')
        return dict(final="", text="")


class Call:
    def __init__(c, early=True, slow=.15, far=None, kind="chatgpt"):
        s = c.s = app.Session.__new__(app.Session); c.did, c.log, c.noted, c.shown, c.spoken, c.zero = [], [], [], [], [], time.perf_counter()
        t = c.terppilot = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), Brain(), lambda *a: False)
        c.desktop, t.pointed = Desktop(c), lambda g: ""; c.desktop.slow = slow
        s.push, s.log, s.terppilot, s.desktop = (lambda **m: c.shown.append(m)), (lambda k, **f: c.log.append((c.now(), k, f))), t, c.desktop
        s.voice = Fake(say=lambda x: None, know=lambda x: None, hush=lambda: False, kind=kind, sure=True); s.alone = kind == "local"
        s.speak = lambda text, *, retry=None: c.spoken.append(text)
        s.jobs, s.pending, s.answered, s.active, s.state, s.epoch, s.goals, s.thinker = queue.Queue(), None, 0.0, None, "live", 1, 0, None
        s.ears = Fake(talking=False, since=0.0, level=.08, peak=.08, model=True, far=far); s.lane, s.asking, s.outcome, s.asked = threading.RLock(), threading.Lock(), None, (0.0, 0.0)
        s.host = Fake(stop=lambda *a, **k: None, busy=lambda: False, heard=lambda x: None, noted=lambda g, r: c.noted.append((g, r)), shown=0, doing=lambda x: False, awaits=lambda x: False, addons={}, around=lambda: "", owner=lambda do: None, terppilot=t)
        s.quiet, s.moved, s.file, s.last, s.tell_front, s.head, s.mode, s.opened = None, 0, None, None, lambda: None, None, "", 0.0
        s.forget(); s.near = .08
        if not early: s.sooner = lambda *a: None           # as it was before
        for f in (s.work, s.watch_orders): threading.Thread(target=f, daemon=True).start()

    def now(c): return round(time.perf_counter() - c.zero, 2)
    def does(c, kind, what): c.terppilot.check(); c.did.append((c.now(), kind, what))

    def says(c, text, passed=None, ears=True, wait=1.6, during=()):
        """He says it in one breath, a word every PACE seconds from 0 on. passed: how the voice passes it on in the end, if not in these words. during: what else happens, and when. Gives when his last word was over."""
        s, said = c.s, text.split(); c.zero, end = time.perf_counter(), PACE * len(said); at = lambda x: c.zero + x
        ev = [(PACE * (n + 1) + LAG - .2, lambda n=n: s.on_voice("heard", dict(text=" ".join(said[:n + 1]), final=False))) for n in range(len(said))]
        ev += [(.05, lambda: (setattr(s.ears, "talking", True), setattr(s.ears, "since", time.perf_counter()), setattr(s, "ear", None))), (end + EAR, lambda: (setattr(s.ears, "talking", False), setattr(s, "ear", at(end + .3))))]
        if ears: ev += [(end + EAR + .01, lambda: s.here(text, at(0), at(end)))]
        ev += [(end + LAG, lambda: passed == "" or s.on_voice("handoff", dict(id="x", text=passed or text, talk=[], at=0))), (end + LAG + .1, lambda: s.on_voice("heard", dict(text=text, final=True))), *during]
        for t, f in sorted(ev, key=lambda x: x[0]): time.sleep(max(0, at(t) - time.perf_counter())); f()
        time.sleep(wait); return end

    def opened(c): return [w for _, _, w in c.did]
    def over(c): c.s.state = "over"; return c


LIST, BOTH = "open Notepad, open Spotify, and then write my shopping list", "open Notepad and open Spotify and then write my shopping list for the weekend please"


def goes_ahead():
    """The same sentence with and without it. Notepad has to be there while he is still talking, once, and the brain is told what is left."""
    a, b = Call(), Call(early=False); gone = {}
    crew = [threading.Thread(target=lambda x=x: gone.update({x: x.says(BOTH)})) for x in (a, b)]; [t.start() for t in crew]; [t.join() for t in crew]
    ok("each opened once, in order", a.opened() == b.opened() == ["notepad", "spotify"], (a.did, b.did, a.log))
    ok("the first one is there before he is done talking", a.did and a.did[0][0] < gone[a], (a.did, gone[a], a.log))
    if a.did and b.did:
        print(f"with stand-ins, {len(BOTH.split())} words in {gone[a]:.1f} s: Notepad at {a.did[0][0]:.2f} s instead of {b.did[0][0]:.2f} s, Spotify at {a.did[1][0]:.2f} s instead of {b.did[1][0]:.2f} s")
        ok("earlier than without it", all(x[0] < y[0] - .5 for x, y in zip(a.did, b.did)), (a.did, b.did))
    told = a.terppilot.brain.asked[-1] if a.terppilot.brain.asked else ""
    ok("the brain is told what is done", 'do only the rest: ["open Notepad", "open Spotify"]' in told and "did not ask" not in told and "While he was" not in told, told[-900:])
    ok("and it is one request in his history, with the steps of both", [(words.clean(g), [x["do"] for x in r["steps"]]) for g, r in a.noted] == [(words.clean(BOTH), ["open", "open"])] == [(words.clean(g), [x["do"] for x in r["steps"]]) for g, r in b.noted], (a.noted, b.noted))
    ok("one number for undo, as always", {d.job for d in a.terppilot.past.done} == {1} and a.terppilot.past.last == b.terppilot.past.last == 1 and len(a.terppilot.past.done) == len(b.terppilot.past.done), (a.terppilot.past.done, b.terppilot.past.done))
    ok("one result", len([m for m in a.shown if m["t"] == "result"]) == 1, a.shown); a.over(), b.over()
    c = Call(); end = c.says(LIST); print(f"with commas, {len(LIST.split())} words in {end:.1f} s: Notepad at {c.did[0][0]:.2f} s" if c.did else "with commas: nothing")
    ok("with commas, too", c.opened() == ["notepad", "spotify"] and c.did[0][0] < end, (c.did, c.log)); c.over()


def slowly():
    """The first app takes its time. The next part waits for it, and is not lost and not done twice."""
    c = Call(slow=1.4); end = c.says(BOTH, wait=3); ok("one after the other", c.opened() == ["notepad", "spotify"] and 1.3 < c.did[1][0] - c.did[0][0] < 2 and c.did[1][0] < end and {d.job for d in c.terppilot.past.done} == {1} and len(c.noted) == 1, (c.did, end, c.log)); c.over()


def without_a_brain():
    c = Call(); c.says("open Notepad, open Spotify and then scroll down a bit"); r = [m for m in c.shown if m["t"] == "result"]
    ok("nothing left for a brain", c.opened() == ["notepad", "spotify", "down"] and len(r) == 1 and r[0]["status"] == "done", (c.did, r, [x["t"] for x in c.shown], c.terppilot.brain.asked)); c.over()


def changed():
    """The last words are not the ones it began with."""
    c = Call(); c.says(LIST, passed="open Discord, open Spotify, and then write my shopping list", ears=False); told = "".join(c.terppilot.brain.asked[-1:])
    ok("the brain hears that he did not ask for it", "Notepad was already opened" in told and "He did not ask for it" in told and "close nothing" in told, told[-900:])
    ok("nothing is closed and nothing is done twice", sorted(c.opened()) == ["discord", "notepad", "spotify"] or c.opened() == ["notepad", "spotify"], c.did); c.over()


def shorter():
    """He begins with two and ends with one: the second one stays open, and he is told."""
    c = Call(); c.says(LIST, passed="open Notepad", ears=False); r = [m["text"] for m in c.shown if m["t"] == "result"]
    ok("what he did not ask for is said, and left as it is", c.opened() == ["notepad", "spotify"] and r == ["Done: Notepad. Spotify was already opened before you were done, and I left it as it is."], (c.did, r, c.log)); c.over()


def another():
    """Done for words that came to nothing: he asked for something else, or for nothing."""
    c = Call(); c.s.overdue = lambda: None; c.says("open Notepad, open Spotify and play some, no forget that", passed="", ears=False, wait=.3); ok("the first part had begun", c.opened() == ["notepad"], c.did)
    was, begun.WAITS, end = begun.WAITS, .5, time.perf_counter() + 8        # its words were read ahead, and that lapses first
    while not c.noted and time.perf_counter() < end: time.sleep(.05)
    begun.WAITS = was
    ok("then it is a request of its own in his history", [g for g, _ in c.noted] == ["open Notepad"] and [m["text"] for m in c.shown if m["t"] == "result"] == ["While you were talking, Notepad was already opened."], (c.noted, c.log)); c.over()


def stop():
    """Stop ends what has begun, also in the middle of it."""
    c = Call(slow=3); s = c.s; s.ear = None
    for text in grown("open Notepad, open Spotify, and"): s.on_voice("heard", dict(text=text, final=False)); time.sleep(.1)
    time.sleep(.2); ok("it is being done", s.part() == "open Notepad" and s.at_work() and s.running("stop") and not s.desktop.page.title == "notepad", (s.part(), c.did, c.log))
    s.stop(); time.sleep(.5); ok("and stop ends it", not s.part() and c.opened() == ["notepad"] and s.desktop.page.title == "Home" and any(x.startswith("Stopped") for x in c.spoken), (c.did, c.spoken, c.log))
    for text in ("open Notepad, open Spotify, and then", "open Notepad, open Spotify, and then write my", "open Notepad, open Spotify, and then write my list"): s.on_voice("heard", dict(text=text, final=False)); time.sleep(.1)
    ok("nothing more begins after it", c.opened() == ["notepad"], c.did); c.over()
    c = Call(slow=3); s = c.s
    for text in grown("open Notepad, open Spotify, and stop"): s.on_voice("heard", dict(text=text, final=False)); time.sleep(.1)
    time.sleep(.6); ok("stop in the same breath ends it too", not s.part() and s.desktop.page.title == "Home", (s.part(), c.log)); c.over()
    c = Call(slow=1); s = c.s
    for text in grown("open Notepad, open Spotify, and stop the music"): s.on_voice("heard", dict(text=text, final=False)); time.sleep(.1)
    time.sleep(1.2); ok("stop the music does not", "notepad" == c.opened()[0] and s.epoch == 1, (c.did, c.log)); c.over()


def holds():
    """When nothing may begin at all."""
    def none(name, c, before=lambda s: None):
        before(c.s)
        for text in grown(LIST): c.s.on_voice("heard", dict(text=text, final=False))
        time.sleep(.2); ok(name, c.opened() == [], c.did); c.over()
    none("a question is open", Call(), lambda s: setattr(s, "pending", dict(done=threading.Event(), question="?", what="", item="", lent=False, job="x", put=None, at=0, heard=0, asked=1, yes=None, own=(), card={})))
    none("something else runs", Call(), lambda s: setattr(s, "active", "write a poem")); none("the voice is talking", Call(), lambda s: setattr(s, "speaking", True))
    none("better ears are chosen", Call(far=Fake(failed=False))); none("no call", Call(), lambda s: setattr(s, "state", "idle"))
    none("he dictates", Call(), lambda s: setattr(s, "mode", "dictate")); none("he said something right before it", Call(), lambda s: (setattr(s, "since", ["if", "it", "rains"]), setattr(s, "closed", time.perf_counter())))
    none("a loudspeaker said it", Call(), lambda s: setattr(s, "played", lambda *a: True)); none("an add-on is in the middle of it", Call(), lambda s: setattr(s.host, "doing", lambda x: True))


def kinds():
    """The words are one thing, what they come to is another. Only what is in KINDS is done, whatever the words were."""
    ok("the list is closed", begun.KINDS == {"app", "go", "tab", "far tab", "scroll"}, begun.KINDS)
    done = set()
    for text in ("open Notepad", "open YouTube", "go to Reddit", "scroll down", "scroll to the top", "close Discord", "press Enter", "volume up", "mute", "pause", "play", "next song", "type hello", "send", "delete that", "undo", "undo that", "close this",
                 "set a timer for ten minutes", "turn the volume down", "full screen", "lock the pc", "minimize", "search for cats", "go to example.com slash pay slash 12", "go back", "refresh", "new tab", "close tab", "keep scrolling", "reopen the tab"):
        c = Call(early=False); c.s.state = "over"; t = c.terppilot; t.services = dict(pc=lambda *a: c.did.append(("", "pc", a[0])), timer=lambda *a: c.did.append(("", "timer", a[0])))
        r = t.run(text, c.desktop.page, 8, c.desktop, (), "part"); done |= {k for _, k, _ in c.did}
        ok(f"part {text!r}", bool(c.did) == bool(r and r["status"] == "done") == begun.fits(text) or not c.did and not begun.fits(text), (c.did, r))
    ok("only opened and scrolled", done == {"open", "go", "scroll"}, done)
    c = Call(early=False); c.s.state = "over"; c.desktop.page.url = "https://www.youtube.com/watch?v=abc"; r = c.terppilot.run("open YouTube", c.desktop.page, 8, c.desktop, (), "part"); ok("a video he watches is not taken away", not r and not c.did, c.did)


def quick():
    """It is asked at every word that comes in, on the thread that listens. The slowest look may not take long, whatever he says."""
    worst = 0, ""
    for code, text in (("en", "open Notepad and open Spotify and scroll down " * 9), ("en", "so I was thinking about " * 20), ("en", "open " * 80), ("en", ", ; . " * 70), ("en", "and then " * 45), ("de", "Öffne Notepad und öffne Spotify und dann " * 10), ("es", "abre Notepad y luego abre Spotify, " * 12)):
        tongue.use(code); b = begun.Begun(); b.hears("a")
        for x in grown(text.strip()):
            b.held = False; at = time.perf_counter(); b.hears(x); worst = max(worst, (time.perf_counter() - at, x[:40]))
    tongue.use("en"); ok("never long", worst[0] < .05, worst)
    if "-v" in sys.argv: print(f"slowest look: {1000 * worst[0]:.1f} ms")


def bounded():
    """The work at each word, including a revision while the first action is busy."""
    from unittest.mock import patch
    tongue.use("de")
    with patch.object(words, "is_stop", wraps=words.is_stop) as check:
        got = begun.stops("Stopp, öffne Mail, " * 10 + "Stopp!")
        ok("a repeated final Stop still counts", got == (True, True), got)
        ok("each distinct clause is checked only once per transcript", check.call_count == 2, check.call_count)
    ok("a repeated final command is not a Stop", begun.stops("öffne Mail, Stopp, öffne Mail") == (True, False))
    ok("no command and no Stop", begun.stops(" , ; . ") == (False, False))
    for code, stop in (("en", True), ("es", False), ("en", True)):
        tongue.use(code)
        ok(f"{code}: seis is six in Spanish and a Stop in Finnish", begun.stops("seis") == (stop, stop))

    with patch.object(words, "called_off", wraps=words.called_off) as cancel:
        b = begun.Begun()
        b.hears("and then " * 35)
        ok("connectors alone need no cancellation scan or early action", b.held and not b.next and not cancel.called, cancel.call_count)
        ok("a correction still gets checked", begun.doubt("drop that and open Spotify") and cancel.called)
    ok("an interruption still counts without a clause", begun.doubt("and then ..."))
    ok("a Stop after connectors still counts", begun.stops("and then Stop") == (True, True))

    b = begun.Begun()
    for text in grown("open Notepad and open Spotify and write my list"):
        if b.hears(text) and not b.busy:
            b.begins()
    ok("one action in progress and a second ready", b.busy and b.next == "open Spotify" and len(b.parts) == 1)
    long = b.text + " more" * begun.LONG + ", stop"
    with patch.object(begun, "cut", wraps=begun.cut) as cut:
        b.hears(long)
        ok("an overlong revision needs no split", not cut.called)
        ok("hold the next action and keep the current one stoppable", b.held and b.next is None and b.busy and b.text == long and begun.stops(b.text)[1])
        cut.reset_mock()
        tongue.use("de")
        exact = begun.Begun()
        exact.hears("a\u0308" * begun.LONG)
        ok("the limit is inclusive after normalization", cut.call_count == 1 and not exact.held)
    tongue.use("en")


def against():
    """His last words beside what has begun."""
    def b(text, *parts):
        x = begun.Begun(); x.text = text
        for p in parts: x.parts.append(q := begun.Part(x, p)); q.done = True; q.steps = q.ran = [dict(do="open", name=begun.thing(p))]
        return x
    for name, text, parts, goal, want in (
        ("the same", LIST, ["open Notepad", "open Spotify"], LIST, (2, "write my shopping list", 0, 0)), ("spelled another way", LIST, ["open Notepad"], "Open note pad, open Spotify", (1, "open Spotify", 0, 0)),
        ("other words for the same", LIST, ["open Notepad"], "bring up Notepad and then write my list", (1, "write my list", 0, 0)), ("passed on without the greeting", LIST, ["open Notepad"], "please open Notepad and write my list", (1, "write my list", 0, 0)),
        ("in one", LIST, ["open Notepad", "open Spotify"], "open Notepad and Spotify, then write my list", (1, "Spotify, then write my list", 1, 0)), ("only the end of it", LIST, ["open Notepad"], "write my shopping list", (0, "write my shopping list", 1, 0)),
        ("something else", LIST, ["open Notepad"], "open Notion, open Spotify, and then write my shopping list", (0, "open Notion, open Spotify, and then write my shopping list", 0, 1)),
        ("one of two", LIST, ["open Notepad", "open Spotify"], "open Notepad, open Discord", (1, "open Discord", 0, 1)), ("a longer name", LIST, ["open Notepad"], "open Notepad plus plus and write", (0, "open Notepad plus plus and write", 0, 1)),
        ("not that one after all", LIST, ["open Notepad"], "don't open Notepad, open Spotify", (0, "don't open Notepad, open Spotify", 0, 1)),
        ("nothing left", LIST, ["open Notepad"], "open Notepad", (1, "", 0, 0))):
        same, rest, near, odd = b(text, *parts).against(goal); ok(f"against: {name}", (len(same), rest, len(near), len(odd)) == want, (len(same), rest, len(near), len(odd)))
    c = Call(early=False); c.s.state = "over"; t = c.terppilot; x = b(LIST, "open Notepad"); t.run(LIST, c.desktop.page, 8, c.desktop, (), begun=x)
    ok("what is left of it", c.opened() == ["spotify"] and t.unmet(LIST) == ["write my shopping list"] and t.unmet("open Discord and close it") == ["close it"], (c.did, t.rest, t.sound, t.unmet(LIST)))
    tongue.use("de"); same, rest, near, odd = b("Öffne Notepad und dann schreib meine Liste", "Öffne Notepad").against("Öffne Notepad und dann schreib meine Liste"); ok("against: German", len(same) == 1 and rest == "schreib meine Liste" and not near and not odd, (same, rest)); tongue.use("en")


if __name__ == "__main__":
    # An exception in a speech fixture otherwise skips its remaining checks
    # while the main thread reports all the other checks as passing.
    def failed_thread(args):
        good.append(False)
        threading.__excepthook__(args)

    threading.excepthook = failed_thread
    sentences(); quick(); bounded(); against(); kinds(); holds()
    crew = [threading.Thread(target=f) for f in (goes_ahead, slowly, shorter, without_a_brain, changed, stop)]; [t.start() for t in crew]; [t.join() for t in crew]; another()
    print(f"{sum(good)} of {len(good)}", "early parts: all good" if all(good) else "good"); sys.stdout.flush(); os._exit(not all(good))
