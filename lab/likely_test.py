"""Names from the screen: which are taken, what may never be changed, and how long looking takes.

    python lab/likely_test.py                                   no model, no window
    TERPPILOT_LAB=likely python lab/aside.py lab/likely_test.py windows      real practice windows, and the whole way from sound to words
"""
from here import LAB, ROOT, SCRATCH
import os, sys, threading, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
from likely import Around, Likely, phrases, sound
bad = 0


def check(what, good, note=""):
    global bad; bad += not good; print("PASS" if good else "FAIL", what, note if not good else "")


class Willing:
    """Would put any name anywhere, and was sure of next to nothing: what is still left alone is safe from the matching itself."""
    slow = False
    def weigh(self, said): self.n = getattr(self, "n", 0) + 1; return 50.0 * self.n, [.99 if w.strip(",.") in ("Add", "this", "please", "lamp") else .1 for w in said]
    def rare(self, word): return 2
    def pieces(self, name): return 9


def plain():
    desk = ["Priya Nair - Standing mat x3 [Low]", "Brass gears", "Khruangbin", "Send", "Yes", "Delete order", "The team had practised the sequence with Ana Weiss for years and nobody slept much", "R0091", "12", "x3"]
    got = phrases(desk)
    check("names and labels are taken", {"Priya Nair", "Priya", "Nair", "brass gears", "Khruangbin", "Ana Weiss"} <= set(got), got)
    check("prose, numbers, a yes and a send are not", not {"sequence", "nobody", "12", "x3", "Yes", "Send", "Delete order", "R0091"} & set(got), got)
    see = Likely(["Priya Nair", "brass gears", "Khruangbin"])
    for heard, name in (("pre and air", "Priya Nair"), ("CrewinBin", "Khruangbin"), ("brass skiers", "brass gears")):
        text = see.mend(f"Add this for {heard}, please", Willing()); check(f"{heard} is {name}", text == f"Add this for {name}, please", text)
    trap = ["Yess", "Nope Sendy", "Nome", "Know", "Weight", "Stopp", "Doit", "Goa Head", "Cancelo", "Sent", "Yesenia", "Nova", "Wade", "Ate", "Tate", "Fore", "Leaf", "Dew",
            "Mina", "Ann", "Everett", "Strolling", "Kent", "Paws", "Enoch", "Goodby", "Bee", "Beck", "Dunn", "Theron", "Publish", "Uninstall"]
    for said in ("Yes.", "Yes, do it.", "No.", "No, leave it.", "Stop.", "Wait.", "Cancel.", "Go ahead.", "Send it.", "Don't send it.", "Never mind.", "Hold on.", "Stop everything.", "Stop scrolling.", "Pause.", "That's enough.", "Right there.",
                 "Goodbye.", "Be quiet.", "I'm back.", "Done.", "Can't do that.", "No\u2014leave it.", "Please polish this."):
        got = Likely(trap).mend(said, Willing()); check(f"untouched whatever is on the screen: {said}", got == said, got)
    check("a sentence the model was sure of is left alone", see.mend("for pre and air", Willing(), 0) == "for pre and air")
    check("an empty screen changes nothing", Likely([]).mend("Add Priya", Willing()) == "Add Priya"); check("nothing heard", Likely(desk).mend("", Willing()) == "")

    said_aloud()
    still_shown()

    shut = []; desk = Fake(front=7, names=lambda front: ["Priya Nair", "Khruangbin"]); a = Around(desk, lambda: ["Biscuit"], lambda: shut)
    a.look(); time.sleep(.1)
    check("his own words come first", a.likely.names[0] == "Biscuit"); b = Around(desk, lambda: [f"Note {chr(65 + n % 26)}{'aeiou'[n % 5]}l{chr(97 + n // 26)}n Berg" for n in range(400)]); b.look(); time.sleep(.2); check("many notes do not push the screen out", "Khruangbin" in b.likely.names)
    check("while a yes is waited for, nothing is changed", (shut.append(1), a.mend("for pre and air", Willing(), 1))[1] == "for pre and air"); shut.clear()
    desk.front = 8; check("another window is in front: its names are not known yet", a.mend("for pre and air", Willing(), 1) == "for pre and air"); desk.front = 7
    check("a name from the screen", a.mend("Add a lamp for pre and air", Willing(), 1) == "Add a lamp for Priya Nair")
    check("the voice service's words get the same name", a.agree("Add a lamp for Prya Nare.") == "Add a lamp for Priya Nair.", a.agree("Add a lamp for Prya Nare."))
    check("but nothing that was heard the same here", a.agree("Add a lamp for the lamb") == "Add a lamp for the lamb"); check("and no yes or no", a.agree("No.") == "No."); a.meant = [(time.monotonic(), "Ann")]; check("nor a stop", a.agree("Hold on.") == "Hold on.", a.agree("Hold on."))
    desk.names = lambda front: 1 / 0; a.when = 0; a.look(); time.sleep(.1); check("a window that cannot be read costs nothing", a.mend("for pre and air", Willing(), 1) == "for pre and air")

    # inside the call: the voice service heard the same sentence without knowing the screen, and may not put its words over the right ones
    sys.path.insert(0, LAB + "/voice"); from pathlib import Path; import app, tempfile
    s = app.Session.__new__(app.Session); s.log = lambda *a, **k: None; s.alone, s.pending, s.terppilot, s.head, s.lane = False, None, Fake(halted=False), None, threading.RLock()
    s.jobs, s.active, s.state, s.epoch, s.host = app.queue.Queue(), None, "live", 1, Fake(doing=lambda t: False); s.forget(); s.ears = Fake(talking=False)
    with tempfile.TemporaryDirectory(dir=SCRATCH) as d:
        s.data = Path(d); s.notes = app.pc.Notes(s.data / "memory.md"); check("no list of his own yet", s.own_words() == [])
        (s.data / "words.txt").write_text("# names\nZsofia\n\nRespan\n", "utf-8"); s.notes.add("My dog is called Biscuit"); check("his list, then what he asked to be remembered", s.own_words() == ["Zsofia", "Respan", "My dog is called Biscuit"], s.own_words())
    one_list_of_words(s)
    desk = Fake(front=7, names=lambda front: ["Priya Nair"]); s.names = Around(desk); s.names.look(); time.sleep(.1); text = s.names.mend("Add a lamp for pre and air", Willing(), 1)
    s.head = head = app.Head(text); s.better("Add a lamp for Prya Nare."); check("the voice service's spelling does not go over it", head.text == "Add a lamp for Priya Nair", head.text)
    s.better("Add a lamp for Priya Nair, and two chairs."); check("but what it has more than the ears does", "two chairs" in head.text, head.text)


def still_shown():
    import page, scribe
    labels, taught, own = ["Kubek"], ["Marlo"], list(scribe.OWN)
    desk = Fake(front=7, shy=lambda h: False, inside=lambda h: labels[:], names=lambda h: [])
    a = Around(desk, taught=lambda: taught); a.far = True; a.look()
    check("the window and his list", a.hints() == own + ["Marlo", "Kubek"])
    labels[:] = ["Another tab"]
    check("a new tab in the same window before ElevenLabs gets the names", a.hints() == own + ["Marlo"], a.hints())
    labels[:] = ["Kubek", "Three new mails"]
    check("something else on the page has changed, and the name still stands there", a.hints() == own + ["Marlo", "Kubek"], a.hints())
    labels[:] = [page.Typed("Kubek")]
    check("the same word now stands only in a box", a.hints() == own + ["Marlo"] and "Kubek" not in str(a.prompt()), (a.hints(), a.prompt()))
    labels[:] = ["Kubek"]; taught.clear()
    check("a word taken out of his list stays here", a.hints() == own + ["Kubek"], a.hints())
    taught.append("Marlo"); desk.shy = lambda h: True
    check("a private browser window shares neither labels nor taught words", a.hints() == own and not a.prompt())
    desk.shy = lambda h: False; a.sharing = lambda: False
    check("the call ended before the request", a.hints() == own and not a.prompt())
    a.sharing = lambda: True; desk.shy = lambda h: setattr(desk, "front", 8)
    check("another window came up during the check", a.hints() == own)


def one_list_of_words(s):
    """A name taught for dictation is known in a call, and the other way round. Neither file is touched."""
    import app, dictate, json, scribe, tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory(dir=SCRATCH) as d:
        s.data = Path(d); s.notes = app.pc.Notes(s.data / "memory.md"); files = {"settings.json": json.dumps(dict(words="Yavuz\ncloud code = Claude Code\nshivaun = Siobhan")), "words.txt": "\ufeff# names\nZsofia\nyavuz\nShivaun\n  # another remark\npre and air = Priya Nair\n"}
        for name, text in files.items(): (s.data / name).write_text(text, "utf-8")
        s.notes.add("My dog is called Biscuit"); got = s.own_words(); check("a call knows both lists, only as they are written right", got == ["Yavuz", "Claude Code", "Siobhan", "Zsofia", "Priya Nair", "My dog is called Biscuit"], got)
        a = Around(Fake(front=7, names=lambda front: []), s.own_words); a.look(); time.sleep(.1); text = a.mend("Add a lamp for Yavooz", Willing(), 1); check("a name from the settings is heard in a call", text == "Add a lamp for Yavuz", text)
        check("what is only heard wrong is no name to listen for", not {"cloud code", "shivaun", "pre and air"} & {n.casefold() for n in a.likely.names}, a.likely.names)
        hidden, shut, own = [], [], list(scribe.OWN); desk = Fake(front=7, names=lambda front: [], shy=lambda front: bool(hidden), inside=lambda front: ["Kubek"])
        def told(words=lambda: [right for _, right in s.taught_words()], far=True):
            a = Around(desk, s.own_words, lambda: shut, words); a.far = far; a.look(); time.sleep(.1); return a.hints()
        check("ElevenLabs is told the words from the settings and the window's names, no notes and nothing of words.txt", told() == own + ["Siobhan", "Claude Code", "Yavuz", "Kubek"], told())
        hidden.append(1); check("none of them while he is in a private app", told() == own); hidden.clear(); shut.append(1); check("nor while a yes is waited for", told() == own); shut.clear(); check("nor with ears on this PC", "Yavuz" not in told(far=False))
        many = [f"Berg{chr(97 + n // 26)}{chr(97 + n % 26)}{'olin' * (n % 4)}" for n in range(300)]; got = told(lambda: many); check("a long list leaves room for the window, and the newest go first", "Kubek" in got and got[2] == many[-1] and len(got) <= 60 and sum(map(len, got)) <= 600, got)
        check("a password in the list is not sent", told(lambda: ["sk-ant-api03-" + "a" * 40]) == own + ["Kubek"])
        check("both files are as they were", {n: (s.data / n).read_text("utf-8") for n in files} == files)
        for text in ("{", "[]", '{"words": 5}'):
            (s.data / "settings.json").write_text(text, "utf-8"); check(f"settings that cannot be read, {text}: the rest still counts", "Zsofia" in s.own_words())
        (s.data / "words.txt").write_bytes(b"Zo\xeb\n"); check("a file in another alphabet costs nothing", dictate.words_file(s.data / "words.txt") == [])


class Everyday(Willing):
    """Knows every word, finds every sentence as good as the next a shade better or worse, and was sure of none."""
    def __init__(self, slow=False): self.slow = slow
    def weigh(self, said): return -.1, [.5] * len(said)
    def rare(self, word): return 0


def said_aloud():
    """Names that are not said as they are written, and everyday words that only look like a label."""
    for label, heard in (("Siobhan", "shove on"), ("Niamh", "neve"), ("Oisin", "ocean"), ("Caoimhe", "key va"), ("Notion", "know shin"), ("Xiomara", "see a mara"), ("Assignments", "a sign mints"), ("Messages", "mess a jess"), ("Oisin", "oy sin")):
        text = Likely([label, "Inbox", "Billing", "Mike Johnson", "Overview"]).mend(f"Add a chair for {heard}, please", Willing()); check(f"{label} is heard in {heard}", text == f"Add a chair for {label}, please", text)
    for label, said in (("Files changed", "change the colour of the title"), ("Share folders", "I shared it"), ("Sign out", "he works at a bank")):
        text = Likely([label]).mend(said, Everyday()); check(f"{label} on the screen does not touch: {said}", text == said, text)
    for label, said in (("Isla", "I'll be there soon"), ("Will", "we'll go now"), ("Yves", "I've got it")):
        text = Likely([label]).mend(said, Everyday()); check(f"a contraction is no name, {label}: {said}", text == said, text)
    # many labels and a long request on a slow PC: the matching itself keeps to the time there is
    see = Likely([f"{a}{b} {c}ing{d}" for a in ("Mar", "Bel", "Tor", "Kin", "Sol") for b in ("ta", "vo", "nis", "dek") for c in ("Pan", "Rov", "Lod") for d in ("ton", "er", "ham", "sby", "low")])
    long = "um so could you maybe look through the letters from last week and tell me which of them still need an answer because I think we forgot a few of them " * 3
    see.mend(long, Everyday(True), .05); start = time.perf_counter(); see.rows = {}; see.mend(long, Everyday(True), .05); took = time.perf_counter() - start
    check(f"{len(see.names)} names and {len(long.split())} words: it stops when the time is over", took < .5, f"{took:.2f} s")
    one = Likely(["Priya Nair", "Siobhan"]); first = one.near(sound("pre and air")).copy(); one.near(sound("pre and")); check("asked twice, the same answer", (one.near(sound("pre and air")) == first).all() and len(first) == len(one.names))


def windows():
    import http.server
    import numpy as np, wave
    import desk, ears, lab_chrome, native
    from desktop import Desktop
    from hands import Hands
    from pathlib import Path
    many = "".join(f"<tr><td>Order {n}<td>{a} {b}<td><button>Open {a}</button></tr>" for n, (a, b) in enumerate((a, b) for a in "Anouk Tadeo Xiomara Dmitri Caoimhe Zsofia Imani Leif Joao Khruangbin".split() for b in "Devereux Rios Calloway Halvorsen Okonkwo Vasquez Lindqvist".split()))
    html = f"<!doctype html><meta charset=utf-8><title>Orders - Nimbus</title><h1>Orders</h1><input aria-label=Search value='Saoirse Byrne'><input type=password aria-label=Code value='hunterseven'><table>{many}</table>".encode()

    class Serve(http.server.BaseHTTPRequestHandler):
        def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(html)
        def log_message(self, *a): pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Serve); threading.Thread(target=server.serve_forever, daemon=True).start()
    hands, mine = Hands("terppilot-likely"), desk.Desk("likely")
    try:
        p, chrome = lab_chrome.start(hands, f"http://127.0.0.1:{server.server_port}/")
        d = Desktop(hands, only={mine.pid, p.pid}); d.watching = False; form = next(h for h, pid, _ in native.titles() if pid == mine.pid); time.sleep(1)
        for what, hwnd, want in (("a web page", chrome, ("Xiomara", "Saoirse Byrne")), ("a Windows form", form, ("Priya Nair", "standing mat"))):
            took = []
            for _ in range(8):
                t = time.perf_counter(); seen = d.names(hwnd); mid = time.perf_counter(); see = Likely(seen); took.append((1000 * (mid - t), 1000 * (time.perf_counter() - mid))); time.sleep(.05)
            check(f"{what}: its names are known", all(any(w.casefold() == n.casefold() for n in see.names) for w in want), see.names[:40])
            check(f"{what}: what is in the password box is not", not any("hunterseven" in x or "•" in x for x in seen))
            print(f"     {what}: first look {took[0][0]:.0f} ms, then {sorted(t[0] for t in took[1:])[3]:.0f} ms, sorting {len(see.names)} names {sorted(t[1] for t in took)[4]:.0f} ms")
        check("the other window's title is known too", any("Nimbus" in x for x in d.names(form)))
        # from sound to words, fed as a microphone would
        model = ears.load(); path = Path(SCRATCH + "/names/Zira"); lines = dict(x.split("\t") for x in (path / "lines.txt").read_text("utf-8").splitlines()) if path.exists() else {}
        clips = [n for n, text in lines.items() if text.startswith(("Add four walnut", "Priya actually", "Open the order for Theo", "Does Maya", "Set the monitor"))]
        d.front = form
        for way in ("without", "with"):
            got = []; e = ears.Ears(lambda text, began, ended: got.append((text, 1000 * (time.perf_counter() - ended))), model); e.up.wait(10); e.names = Around(d) if way == "with" else None
            for n in clips:
                with wave.open(str(path / f"{n}.wav")) as f: a = np.frombuffer(f.readframes(f.getnframes()), np.int16)
                loud = np.where(np.abs(a) > 330)[0]; a = np.concatenate((np.zeros(16000, np.int16), a[loud[0]:loud[-1]], np.zeros(9600, np.int16)))
                start = time.perf_counter()
                for i in range(0, len(a), 512):
                    e.feed(a[i:i + 512].tobytes()); time.sleep(max(0, start + (i + 512) / 16000 - time.perf_counter()))
                time.sleep(.3)
            print(f"     {way}: ", "; ".join(f"{t} ({ms:.0f} ms)" for t, ms in got)); heard = " ".join(t for t, _ in got)
        check("a sentence with names, from the sound to the words", not clips or "Priya Nair" in heard and "Maya Ortiz" in heard and "Theo Lindqvist" in heard, heard)
    finally:
        lab_chrome.stop(); mine.close(); server.shutdown()


(windows if "windows" in sys.argv else plain)()
print("good" if not bad else f"{bad} not good", flush=True); os._exit(bool(bad))
