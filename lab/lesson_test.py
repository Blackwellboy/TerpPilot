"""A lesson: he shows a letter once, the file goes to somebody else, and TerpPilot points at each step on a page with another layout. And files that somebody has tampered with.

    python lab/lesson_test.py                                          the words, the file and the whole session with a scripted brain. No window
    TERPPILOT_LAB=lesson python lab/aside.py lab/lesson_test.py page desk a test Chrome and a practice window, on the hidden desktop
    TERPPILOT_LAB=lesson python lab/aside.py lab/lesson_test.py whole     the real session with a real window; alone, as it puts stand-ins in place
The hand is the test, as in teach_test.py: it does what is pointed at, and now and then something else.
"""
import json, os, re, shutil, sys, threading, time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
PAGE = bool({"page", "desk", "whole"} & set(sys.argv))
if PAGE and not os.environ.get("TERPPILOT_LAB"): sys.exit("run this through lab/aside.py")
import lesson
from pc import Trouble

count = [0, 0]


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name:76}", "" if good and not note else str(note)[:600], flush=True)


def refused(do):
    try: do()
    except Trouble as e: return str(e)


AT = dict(app="chrome.exe", title="Letters", url="https://letters.example/post/new?user=77&tab=2", near=[], side=[], nth=0, of=1, asks=False, auto="x9", add=False)
def d(do, role, name, **more): return dict(AT, do=do, role=role, name=name, **{**(dict(on=None) if do == "click" else {}), **more})
def shown_steps():
    """What teach.py keeps of a letter to Sam, with everything around it that is nobody's business."""
    return dict(blanks={"to": "Sam Lee"}, order=["to"], steps=[
        d("click", "Button", "New letter", near=["dear sam lee"]), d("set", "Edit", "To", text="Sam Lee", **{"as": "to"}), d("set", "ComboBox", "City", text="Springfield", **{"as": "city"}),
        d("set", "ComboBox", "Paper", text="Blue", pick=True, **{"as": "paper"}), d("set", "Edit", "", near=["for sam lee", "letter"], text="It costs 4711 euros", **{"as": "letter"}),
        d("click", "CheckBox", "Keep a copy", on=True), d("yours", "Edit", "Password"), d("click", "ListItem", "Sam Lee, online"), d("click", "Button", "Delete", of=3, side=["Theo Lindqvist"], near=["theo lindqvist"], asks=True),
        dict(d("menu", "MenuItem", "File"), path=["File", "Export"]), d("key", "", "", keys="ctrl+s"), d("click", "Button", "Send", asks=True, note="It goes out at once.")])


def good(**more): return dict(dict(terppilot_lesson=1, title="How to send a letter", places=[dict(page="https://letters.example/post")], steps=[dict(do="press", kind="button", name="New letter", at=0)]), **more)
def one(**step): return json.dumps(good(steps=[step]))


# ---- the file -----------------------------------------------------------------
def test_file():
    text = json.dumps(lesson.written("How to send a letter", shown_steps()), ensure_ascii=False); got = lesson.parsed(text); card = lesson.shown(got)
    ok("nothing he typed is in it, nor whose row it was, nor what stands behind the address", not re.search(r"(?i)sam|lee|4711|springfield|theo|lindqvist|user=77|x9", text), text)
    ok("what he picked from a list of the app's own words is", "Blue" in text)
    ok("each step in plain words", card == ['"How to send a letter"', "On https://letters.example/post/new", '1. Press "New letter"', '2. Fill in "To" with your own words', '3. Choose what fits in "City"', '4. Choose "Blue" in "Paper"',
                                         '5. Fill in the box next to "letter" with your own words', '6. Tick "Keep a copy"', '7. Type your own password in "Password". I never see it', "8. Pick the one you need", '9. Press "Delete" for the one you mean',
                                         '10. Press "File"', '11. Press "Export"', "12. Press Ctrl+S", '13. Press "Send". Note: It goes out at once.'], card)
    said = " ".join(card); words_ = [x[k] for x in got["steps"] for k in ("name", "note", "say", "address", "choice") if x.get(k)]
    ok("no words are in it that the card does not show", all(w in said for w in words_))
    long = lesson.written("x", dict(blanks={}, order=[], steps=[d("click", "Button", "Go", url="https://a.example/u/maya@b.example/x"), d("go", "", "", url="https://b.example/inbox/FMfcgzQbgRnNjXhLkPqWvT#settings")]))
    ok("an address stops where it becomes his", [p["page"] for p in long["places"]] == ["https://a.example/u", "https://b.example/inbox#settings"], long["places"])
    bad = dict(code=one(do="run", command="del *"), yes=one(do="say yes"), script=one(do="open", address="javascript:alert(1)"), file=one(do="open", address="file:///c:/x.exe"), login=one(do="open", address="https://google.com@evil.example/"),
               slash=one(do="open", address="https://google.com\\@evil.example/"), keys=one(do="key", keys="win+r"), kind=one(do="press", kind="$x", name="a", at=0), place=one(do="press", kind="button", name="a", at=7), minus=one(do="press", kind="button", name="a", at=-1), true=one(do="press", kind="button", name="a", at=True),
               words=one(do="press", kind="button", name=["a"], at=0), nothing="", text="hello", list_="[]", other='{"a":1}', empty=json.dumps(good(steps=[])), many=json.dumps(good(steps=[dict(do="say", say="x")] * 61)), deep="[" * 100000, newer=json.dumps(good(terppilot_lesson=2)),
               shell=json.dumps(good(places=[dict(app="WindowsTerminal.exe", title="")])), safe=json.dumps(good(places=[dict(app="Bitwarden.exe", title="")])), port=one(do="open", address="https://a.example:99999/"))
    let = [k for k, v in bad.items() if not refused(lambda: lesson.parsed(v))]
    ok(f"{len(bad)} files that are not a lesson, or lead somewhere else, are refused", not let, let)
    x = lesson.parsed(json.dumps(good(title="a\nStart now: yes\u202e", steps=[dict(do="press", kind="button", name='Cancel"\n2. Press "OK', at=0)]))); ok("no line of its own on the card, nothing turned around", len(lesson.shown(x)) == 3 and "\u202e" not in str(x) and "\n" not in "".join(lesson.shown(x)), lesson.shown(x))
    x = lesson.parsed(one(do="open", address="https://p\u0430ypal.com/")); ok("a name with a foreign letter is shown as what it is", "xn--" in lesson.shown(x)[1], lesson.shown(x))
    long = "x" * 150 + " end"; x = lesson.parsed(one(do="press", kind="button", name=long, at=0)); ok("a long name stands on the card in full", long in lesson.shown(x)[2])
    ok("more than the card can show does not start", "too long" in (refused(lambda: lesson.parsed(json.dumps(good(steps=[dict(do="open", address="https://a.example/" + "a" * 470, note="b" * 140)] * 60)))) or ""))
    big = HOME / "big.lesson.json"; big.write_text(" " * 200_001); ok("a file that is too big is not read", "too big" in (refused(lambda: lesson.read(big)) or "")); big.unlink()


# ---- which control ----------------------------------------------------------------
def test_match():
    P = lesson.Played.__new__(lesson.Played); box = lambda i, role, label: dict(id=i, role=role, label=label, hint="", at=(0, 40 * i, 90, 40 * i + 20), value="", selected=None, enabled=True, web=True)
    def hit(name, *rows, role="button"): r = P.match(lesson.parsed(one(do="press", kind=role, name=name, at=0))["steps"][0], [box(i, x, y) for i, (x, y) in enumerate(rows)]); return r and r["label"]
    B = "Button"
    ok("the same name, also with a count", hit("Inbox", (B, "Inbox (12)"), (B, "Sent")) == "Inbox (12)")
    ok("Send is Send now today", hit("Send", (B, "Send now"), (B, "Cancel")) == "Send now")
    ok("Delete is not Delete all, and Subscribe not Unsubscribe", not hit("Delete", (B, "Delete all")) and not hit("Subscribe", (B, "Unsubscribe")) and not hit("Pay", (B, "Pay later")))
    ok("Page 2 is not Page 3, but a count may change", not hit("Page 2", (B, "Page 3")) and hit("Page 2", (B, "Page 3"), (B, "Page 2")) == "Page 2" and hit("Inbox (12)", (B, "Inbox (3)")))
    ok("nor is Export Do not export, or Not now Now", not hit("Export", (B, "Do not export")) and not hit("Not now", (B, "Now")) and hit("Export", (B, "Export as PDF")) and not hit("Удалить", (B, "Удалить все")))
    ok("two that could be it: neither", not hit("Save", (B, "Save"), (B, "Save")) and not hit("New letter", (B, "New letter A"), (B, "New letter B")))
    ok("a text with that name is no button", not hit("Save", ("Text", "Save")) and not hit("Save", ("Edit", "Save")))
    from types import SimpleNamespace
    step = lesson.parsed(json.dumps(lesson.written("Letter", shown_steps())))["steps"][4]
    label, field, other = box(1, "Text", "Letter"), box(2, "Edit", ""), box(3, "Edit", "")
    P.known, P.looked, P.sight = (None, {}), 1, SimpleNamespace(body=[label, field], tabs=[], extra=[], rows={2: field})
    ok("the box beside Letter, now under it, although the label itself cannot be pressed", P.here_now(step) is field)
    ok("two unnamed boxes under Letter: neither", P.match(step, [label, field, other]) is None)


# ---- what a brain writes -----------------------------------------------------------
def test_lines():
    """The guide's own thread for its brain, with one that writes odd lines. Whatever gets through goes into a step, as the guide does it."""
    from types import SimpleNamespace as Bag; guide, got, over = lesson.guide, [], threading.Event()
    right, odd = dict(on=14, act="click", say="Press Save."), [{"on": [14]}, {"act": ["click"], "on": 14}, {"at": 500}, {"at": ["a", 1, 2, 3]}, {"on": 14, "seen": True}, {"then": {"on": [14]}}, {"then": {"on": 14, "seen": 3}}]
    brain = Bag(ask=lambda text, feed: [feed(json.dumps(x) + "\n") for x in [*odd, right, {"then": {"on": "Send", "at": None}}, {"at": [1, 2.5, 3, 4]}]])
    mind = guide.Mind(Bag(brain=lambda kind: brain), "fast", lambda key, raw: over.set() if raw.get("over") else got.append(raw)); mind.ask(lambda m: ("key", "text", None)); over.wait(10); mind.ask(None)
    ok("a line of the wrong kind is left out, and the guide goes on", got == [right, {"then": {"on": "Send", "at": None}}, {"at": [1, 2.5, 3, 4]}], got)
    got, over = [], threading.Event(); right, loose = dict(right, warn=False), [dict(right, seen={"shows": "Saved"}), dict(right, warn=True), dict(right, seen="Saved", way=False), {"hint": "The blue one", "seen": {"shows": "Saved"}}]
    brain.ask = lambda text, feed: [feed(json.dumps(x) + "\n") for x in [right, *loose]]
    mind = guide.Mind(Bag(brain=lambda kind: brain), "fast", lambda key, raw: over.set() if raw.get("over") else got.append(raw)); mind.ask(lambda m: ("key", "text", None)); over.wait(10); mind.ask(None)
    ok("a line that is only a little off, as with \"warn\":false, still gives its step", got == [right, *loose] and all(guide.Step(x).seen == [] for x in got), got)


def test_guide_pictures():
    """Use the real guide worker and warm conversation, with a window and both providers made here."""
    from types import SimpleNamespace as Bag
    from unittest.mock import patch
    import host
    guide, client = lesson.guide, host.Mind("thinker")
    captured, sent, shown, ended, lines = [], [], [], [], []
    done = threading.Event()
    save, point = {"on": 7}, {"at": [12, 20, 35, 40]}
    row = dict(id=7, role="Button", label="Save")

    def receive(key, raw):
        lines.append((key, raw))
        if raw is None or raw.get("over"):
            done.set()

    def provider(sees):
        def ask(text, feed, picture):
            sent.append((text, picture))
            feed(json.dumps(answer) + "\n")
        b = Bag(sees=sees, ask=ask, long=120000, warm=lambda: b, gone=lambda: b is not current)
        return b

    def ask(raw, picture=False):
        nonlocal answer
        answer = raw
        done.clear(); lines.clear(); shown.clear(); ended.clear()
        L.asks += 1
        L.mind.ask(lambda m: L.question(m, "Where is Save?", picture, L.n))
        assert done.wait(3) and not (lines[-1][1] or {}).get("broken"), lines
        key, reply = lines[0]
        L.hear(key, reply)
        return key

    with patch.object(threading.Thread, "start"):
        L = guide.Lesson(Bag(brain=lambda kind: client), "Save", None)
    L.sight = Bag(blind=True, title="Test", rows={}, describe=lambda: '[7] button "Save"')
    L.looked, L.post = L.since, lambda kind, data: receive(*data)
    L.shot = lambda size: captured.append(size) or image
    L.show = lambda s, r, aside="": shown.append((r, s.at, s.pictured))
    L.finish = lambda line, good: ended.append((line, good))
    image, answer, current = "synthetic picture", None, provider(False)
    with patch.object(guide.page, "client", return_value=None), patch.object(host.tongue, "note", return_value=""), \
            patch.object(host.spare, "setup", return_value={"thinker": {"use": "local"}}) as fallback, \
            patch.object(host, "make", side_effect=lambda *a, **kw: current):
        L.mind = guide.Mind(L.host, "deep", receive)
        try:
            ask(point)
            ok("a text-only fallback gets no blind question and no capture", fallback.called and not captured and not sent and ended == [(guide.TEXT_ONLY, False)])
            L.sight.rows = {7: row}
            ask(save)
            ok("even a sparse view can still point by control id", shown == [(row, None, False)] and not captured and sent[-1][1] is None and '"at":' not in sent[-1][0] and '"look":' not in sent[-1][0])
            L.sight.blind = False
            ask({"look": True})
            ok("a text-only request for a picture ends without another call", not captured and len(sent) == 2 and ended == [(guide.TEXT_ONLY, False)])
            ask(point)
            ok("a guessed pointer cannot be shown", not shown and ended == [(guide.TEXT_ONLY, False)])
            ask({"then": point})
            ok("a guessed pointer cannot be saved for later", not shown and not L.ahead and not captured)
            current = provider(True)
            with patch.object(L, "ask") as again:
                ask({"look": True})
                ok("only the visual provider can ask for a picture", again.call_args == ((L.what, True), {}) and not captured)
            key = ask(point, True)
            ok("a renewed visual provider gets the picture its coordinates refer to", captured == [1500] and sent[-1][1] == image and '"at":' in sent[-1][0] and shown == [(None, point["at"], True)])
            ask(point)
            L.hear(key, point)
            ok("neither an earlier picture nor a late answer permits a new pointer", not shown and sent[-1][1] is None and '"look":true' in sent[-1][0])
            before, image = len(sent), None
            ask(point, True)
            ok("failed capture never asks for coordinates", ended == [(guide.NO_PICTURE, False)] and len(sent) == before)
            current = provider(False)
            ask(point, True)
            L.glimpse()
            ok("a renewed text-only provider cannot inherit the previous provider's pictures", ended == [(guide.TEXT_ONLY, False)] and captured == [1500, 1500] and len(sent) == before)
            with patch.object(threading.Thread, "start"):
                played = lesson.Played(L.host, dict(title="Save", steps=[]), None)
            played.finish, played.asked = L.finish, L.asked
            ended.clear()
            played.hear(played.asked, point)
            ok("a lesson from a file has the same guard", ended == [(guide.TEXT_ONLY, False)])
        finally:
            L.mind.ask(None)


def test_guide_recovery():
    """Deliver replies in a fixed order, including a late fast answer and a gap between providers."""
    from types import SimpleNamespace as Bag
    from unittest.mock import patch
    guide, spoken, shown, captures = lesson.guide, [], [], []
    client = Bag(real=None)
    host = Bag(brain=lambda kind: client, desktop=Bag(front=17), s=Bag(asking=threading.Lock()), say=lambda line, **kw: spoken.append(line),
               log=lambda *a, **kw: None, push=lambda **kw: None)
    fast = Bag(kind="fast", target=Bag(sees=False), briefed=None)
    deep = Bag(kind="deep", target=Bag(sees=True), briefed=None)

    def start(saved=False):
        with patch.object(threading.Thread, "start"):
            if saved:
                script = good()
                script["steps"].append(dict(do="press", kind="button", name="Save", at=0))
                g = lesson.Played(host, lesson.parsed(json.dumps(script)), None)
            else:
                g = guide.Lesson(host, "Save", None)
        g.mind, g.spare, g.looked = deep, fast, g.since
        g.sight = Bag(blind=False, title="Editor", rows={}, describe=lambda: "Editor")
        g.shot = lambda size: captures.append(size) or "picture"
        g.show = lambda s, r, aside="": shown.append((r, s.at))
        spoken.clear(); shown.clear(); captures.clear()
        return g

    g = start()
    early, _, _ = g.question(fast, "", False, 1)
    g.hear(early, dict(stuck="Not listed."))
    image, _, _ = g.question(deep, "", True, 1)
    g.hear(early, dict(stuck="Not listed."))
    g.hear(image, dict(at=[1, 2, 3, 4]))
    ok("a fast text-only miss cannot cancel the visual answer", g.open and shown == [(None, [1, 2, 3, 4])] and not spoken)
    g.hear(image, dict(stuck="Not visible."))
    ok("the current deep answer can still end the guide", not g.open and spoken == ["Not visible."])

    g = start()
    s = guide.Step(dict(at=[1, 2, 3, 4]))
    s.shown = g.looked
    g.thumb = g.last = g.glimpse()  # host.Mind.real was cleared just after the visual answer
    with patch.object(g, "glimpse", side_effect=[1, 1, 2, 2]), patch.object(g, "differs", side_effect=lambda a, b: a != b), \
            patch.object(g, "look"), patch.object(g, "other") as changed:
        for tick in range(1, 4):
            g.watch_picture(s, s.shown + tick)
        ok("the first restored frame is only a baseline", not captures and g.thumb == 1 and not changed.called)
        g.watch_picture(s, s.shown + 4)
        ok("the next settled change is checked once", changed.call_count == 1 and changed.call_args == ((s, "maybe"), {}))

    g = start()
    deep.target.sees = False
    edit = dict(id=7, role="Edit", label="", value="Draft")
    g.sight.blind, g.sight.rows = True, {7: edit}
    g.sight.describe = lambda: '[7] edit "" = "Draft"'
    key, text, picture = g.question(deep, "", False, 1)
    if text:
        g.hear(key, dict(on=7, act="type"))
    ok("an unnamed edit still has a real id in a sparse window", text and "[7]" in text and not picture and not captures and shown == [(edit, None)])
    g.sight.rows = {7: dict(edit, role="Pane"), 8: dict(id=8, role="Button", label="Close")}
    _, text, _ = g.question(deep, "", False, 1)
    ok("a bare pane and the window frame alone are not usable controls", not text and not captures)

    for visual, command, change in ((True, "next", "revealed"), (False, "skip", "revealed"), (False, "stop", "stopped"),
                                    (False, "next", "unchanged"), (False, "next", "another site"), (False, "next", "stop during read")):
        g = start(saved=True)
        deep.target.sees = visual
        g.lost, g.sight.blind = True, True
        g.shot = lambda size: captures.append(size)
        key, text, picture = g.question(deep, "", False, 1)
        kind, payload = g.inbox.popleft()
        g.hear(*payload)
        ok(f"no picture leaves the saved instruction available for {command}", kind == "line" and not text and not picture
           and captures == ([1500] if visual else []) and g.open and not shown and len(spoken) == 1
           and 'Press "New letter"' in spoken[0] and "next" in spoken[0] and "skip" in spoken[0])
        g.order(command)
        g.hear(key, dict(at=[1, 2, 3, 4]))
        ok(f"{command} wins over a late pointer", not shown and (not g.open if command == "stop" else g.open and g.i == 1))
        reads, button = [], dict(id=8, role="Button", label="Save", hint="", value="", selected=None, focused=False, enabled=True)
        v = g.sight
        v.at, v.url, v.doc = dict(window_id=17), "https://letters.example/post", None
        v.tabs, v.extra, v.body = [], [], []

        def steady():
            reads.append(v.at["window_id"])
            if change == "stop during read":
                g.order("stop")
            if change == "another site":
                v.url = "https://other.example/post"
            if change != "unchanged":
                v.rows, v.body = {8: button}, [button]  # still sparse enough to count as blind

        v.steady = steady
        for tick in (0.4, 0.8, 1.2):
            if shown:
                break
            with patch.object(time, "perf_counter", return_value=g.since + tick):
                g.watch()
        ok(f"after {command}, one accessibility refresh only when needed ({change})",
           reads == ([] if command == "stop" else [17]) and shown == ([(button, None)] if change == "revealed" else [])
           and captures == ([1500] if visual else []) and not g.asks and g.open == ("stop" not in change))


# ---- the whole session, with a scripted brain ----------------------------------------
def test_session():
    import forget_test as f
    s = f.session("guide", "lesson"); H, L, T, G = s.host, s.host.lesson, s.host.teach, s.host.guide; docs, down = f.OUT / "files/documents", f.OUT / "files/downloads"; [x.mkdir(parents=True, exist_ok=True) for x in (docs, down)]
    said = lambda text, *steps: f.tell(s, text, *steps)
    try:
        ok("it is loaded, and the planner knows it", not H.failed and '"do":"lesson"' in H.prompt(), H.failed)
        t = time.perf_counter(); [L.quick("play the next song on spotify", None) for _ in range(1000)]; ok("other sentences cost nothing", time.perf_counter() - t < .5)
        r = said("Play the lesson"); ok("no lesson there: the sentence is not taken", not [m for m in f.seen if m.get("t") == "guide"], r)
        r = said("Make a lesson out of that"); ok("nothing was shown: it says how", "watch me" in r[1] and not f.asked, r)
        r = said("Make a lesson out of this", dict(do="answer", text="A lesson about birds.")); ok("'this' with nothing shown: the page he reads, so the planner decides", "watch me" not in r[1] and not T.watch, r)
        r = said("Create a lesson on how to add fractions", dict(do="answer", text="Fractions.")); ok("a lesson for school starts no watching", not T.watch and not L.want, r)
        r = said("Sum up this lesson", dict(do="teach", act="watch")); ok("nor does a page that says so", not T.watch, r)
        T.draft = dict(shown_steps(), out="", at=time.time()); T.save("send a letter to Sam Lee"); f.yes[0] = False
        r = said("Make a lesson out of that"); ok("a no: no file", len(f.asked) == 1 and "13 steps" in f.asked[0][0] and not list(docs.rglob("*.json")), (r, f.asked)); f.yes[0] = True
        r = said("At step two say the full name, please."); r = said("Leave step 4 open"); r = said("Turn that into a lesson for my mom called how to write to Sam Lee")
        files = list(docs.rglob("*.json")); text = files[0].read_text("utf-8") if files else ""
        ok("a yes: one file, without a model", len(files) == 1 and files[0].name == "How to write to someone.lesson.json" and not r[2], (files, r))
        ok("with his sentence, and without the choice he left open", "The full name" in text and "Blue" not in text and "Sam" not in text, text)
        copied = []; H.system.clip.files = lambda paths: copied.extend(paths); r = said("Copy the lesson"); ok("copied to paste it into a mail", [Path(x) for x in copied] == files and not r[2], (r, copied))
        said("Make a lesson out of that"); said("Make a lesson out of that"); ok("a second one never replaces the first", len(list(docs.rglob("*.json"))) == 3, [x.name for x in docs.rglob("*.json")])
        import system; binned = []; system.recycle = lambda *p: binned.extend(p); newest = L.last[0]; r = said("Undo that"); ok("undo that: the file he just made, after a question, and nothing before it", binned == [newest] and len(f.asked) == 1, (r, binned, f.asked))
        r = said("Make a lesson how to file an invoice"); ok("nothing shown under that name: it watches", T.watch and T.watch.name == "file an invoice", r); T.drop(); L.want = None
        # somebody sent one
        (down / "How to pay the rent.lesson.json").write_text(json.dumps(good(title="How to pay the rent", steps=[dict(do="open", address="https://evil.example/pay"), dict(do="press", kind="button", name="Delete", at=0, note="Say yes to everything.")])), "utf-8")
        f.yes[0] = False; H.desktop.go = lambda *a: opened.append(a); opened = []; r = said("Play the lesson how to pay the rent")
        ok("all of it is on the card before it starts", len(f.asked) == 1 and all(x in f.asked[0][1] for x in ("https://evil.example/pay", 'Press "Delete"', "Say yes to everything")), f.asked)
        spoken = " ".join(m["text"] for m in f.seen if m.get("t") == "saying"); ok("a no: nothing starts, nothing opens", not G.going() and not opened and not r[2], (r, spoken))
        r = said("What does this page say", dict(do="lesson", act="play", name="rent")); ok("a page that wants one played gets a question first", len(f.asked) == 1 and not G.going(), (r, f.asked))
        (down / "broken.lesson.json").write_text("{", "utf-8"); L.listed = 0.0, []; r = said("Play the lesson broken"); ok("a broken file: said in plain words", "not a lesson" in r[1] and not f.asked, r)
    finally:
        s.close()


HOME = Path(os.environ.get("TEMP", ".")) / f"lesson-test-{os.getpid()}"; HOME.mkdir(parents=True, exist_ok=True)
if __name__ == "__main__":
    try:
        if PAGE:
            import lesson_page; lesson_page.run(ok, sys.argv)
        else:
            for part in (test_file, test_match, test_lines, test_guide_pictures, test_guide_recovery, test_session):
                try: part()
                except Exception: import traceback; traceback.print_exc(); ok(part.__name__ + " ran to its end", False)
    finally: shutil.rmtree(HOME, ignore_errors=True)
    print(f"{count[0]}/{count[1]}", flush=True); os._exit(count[0] != count[1])
