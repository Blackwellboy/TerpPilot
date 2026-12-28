"""One part of the program is broken, and everything else goes on. Each part is broken on purpose, one after the other, in every way there is. No model, no window, no sound.

    python lab/broken_test.py [every | NAME ... | WAY ... | safe | start | files | held_habits | held_settings | missing_plans | half_emoji | left_out | held_layouts | held_calendar | full_disk | doctor | speed]        without a word: every sixth part and the rest. every: all of them, a quarter of an hour
"""
import importlib.util, json, os, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parent)]
import soak_test as soak                        # the program Cua Driver has a stand-in there
import app, choices, door, host, pilot, parts, pc, privacy
check, until, seen, OUT = soak.check, soak.until, soak.seen, soak.OUT
WAYS = "raises stumbles hangs nonsense values dead slow empty odd".split()
door.WAIT, door.LOST, door.START, door.END, QUICK = .3, 1.6, .6, .5, 2.5          # the limits of the app are longer: here some of them are waited for four hundred times


class Planner:
    long, model, tick = 10**9, "stand-in", None; answers, asked = [], []
    def __init__(self, *a, **k): pass
    def warm(self, *a): return self
    def gone(self): return False
    def ask(self, text, on_text=None, *a, **k): self.asked.append(text); s = self.answers.pop(0) if self.answers else dict(do="answer", say="Fine."); on_text and on_text(json.dumps(s)); return dict(steps=[s], final=json.dumps(s), first_token=.01, wall=.01)
    def kill(self): pass
    close = drop = rest = kill
app.brains.make = host.make = lambda *a, **k: Planner()


class Practice:
    """A part that works."""
    DO, PROMPT = {"practice"}, "For practice."
    def __init__(self, h): self.host, self.stops, self.did = h, 0, []
    def quick(self, text, window): return dict(do="practice", act=text.split()[1]) if text.startswith("practice ") else None
    def serve(self, step, window):
        if step["act"] == "ask": self.did.append(self.host.approve("Delete the practice file", "")); return "Deleted." if self.did[-1] else "Left alone."
        n = self.stops
        while step["act"] == "long" and self.stops == n: time.sleep(.01)
        return "Practised."
    def busy(self): return False
    def around(self): return "The practice part is here."
    def told(self, step): return "Practised"
    def stop(self): self.stops += 1
    def close(self): pass


def broken(name, way):
    """A class with everything the real one of this name has, and none of it works."""
    real = getattr(importlib.import_module(name), REAL[name])
    def bad(self, *a, **k):
        if way == "raises": return {}["n"]
        if way == "stumbles": raise RuntimeError("somebody else's program is gone")
        if way == "nonsense": return 5
        while not over.is_set(): time.sleep(.02)
    def begin(self, h):
        self.host = h
        if way == "dead": raise KeyError("n")
        if way == "slow": bad(self)
    all_ = {k: 5 if way == "values" else bad for k in dir(real) if not k.startswith("_") and callable(getattr(real, k))}
    all_ |= {k: property(bad) for k in dir(real) if isinstance(getattr(real, k), property)}
    return type(REAL[name], (), {**all_, "DO": 5 if way == "odd" else {f"{name}_step"}, "PROMPT": 5 if way == "odd" else "For nothing.", "PAGE": 5 if way == "nonsense" else {name}, "WHOLE": True, "__init__": begin} if way != "empty" else {})
REAL, over = dict(host.ADDONS), threading.Event()


def session():
    seen.clear(); soak.how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["none"]
    s = app.Session(soak.push, set(), OUT / "data/calls"); s.desktop.current = lambda: None; s.desktop.windows = lambda: []; s.voice.say = s.voice.know = lambda *a, **k: None; return s


def within(seconds, f, *a):
    """What it gives, or "too late": nothing here may wait for ever."""
    got = []; t = threading.Thread(target=lambda: got.append(soak_said(f, *a)), daemon=True); t.start(); t.join(seconds * soak.SLOW); return got[0] if got else "too late"
def soak_said(f, *a):
    try: return f(*a)
    except Exception as e: return f"{type(e).__name__}: {e}"
def ask(s, text): r = s.errand(text, 20); return r.get("status"), r.get("say")


def case(s, name, way):
    """Everything he does in a day, with this part broken that way. Gives what went wrong."""
    seen.clear(); over.clear(); wrong, ok = [], lambda what, got, right: right or wrong.append((what, got)); good = "java" if name != "java" else "meter"; mod, was = importlib.import_module(name), importlib.import_module(good)
    keep = getattr(mod, REAL[name]), getattr(was, REAL[good]); setattr(mod, REAL[name], broken(name, way)); setattr(was, REAL[good], Practice); parts.NOW["addons"]["use"] = []
    parts.NOW["servers"] = dict(practice={}) if name == "servers" else {}          # without one that is connected this part is not started at all
    try:
        h = host.Host(s); t = time.time(); r = within(6, h.load, [name, good]); ok("the others are loaded", r, r is h and isinstance(h.addons.get(good), Practice)); s.host = s.terppilot.host = h; p = h.addons.get(good); s.epoch += 1
        if not p: return wrong
        r = within(9, ask, s, "hello"); ok("he gets an answer", r, r == ("answer", "Fine.")); ok("the planner hears of the other part", Planner.asked[-1][-300:], "The practice part is here." in Planner.asked[-1])
        r = within(6, h.prompt); ok("the rules can be put together", r, "For practice." in str(r))
        r = within(6, ask, s, "practice word"); ok("another part works", r, r == ("done", "Practised."))
        for yes, says in (False, "Left alone."), (True, "Deleted."):
            box = []; threading.Thread(target=lambda: box.append(within(12, ask, s, "practice ask")), daemon=True).start(); up = until(lambda: s.pending, 6); card = [m for m in seen if m["t"] == "hold"][-1:]; ok("the card asks", box, up and card and card[0]["what"] == "Delete the practice file")
            time.sleep(.05); early = bool(p.did[len(box) + yes:]) and not box; s.answer(yes, "click"); until(lambda: box, 12); ok("yes is yes and no is no", box, box and box[0][1] == says and not early and s.pending is None)
        n = p.stops; box = []; threading.Thread(target=lambda: box.append(within(12, ask, s, "practice long")), daemon=True).start(); until(lambda: s.terppilot.serving, 4); t = time.time(); r = within(6, s.stop); t = time.time() - t; until(lambda: box, 8); ok("stop stops", (r, round(t, 2), box), r is None and t < QUICK * soak.SLOW and p.stops > n and box and box[0][0] == "stopped")
        s.timers.add(1, "tea"); ok("a timer rings", seen[-3:], until(lambda: [m for m in seen if m["t"] == "ring"], 6)); within(4, s.quieted)
        s.state = "live"; s.opened = s.counted = time.monotonic(); s.moved = time.time()          # and in a call
        for what, f, *a in (("the voice's words", s.on_voice, "said", dict(text="It is done, all of it.", final=True)), ("he cuts in", s.cut_short, dict(heard="It is", rest=["done, all of it"])), ("speaking", s.speak, "Hello."), ("what a new call knows", s.before), ("the silence is watched", s.limits),
                              ("a double Escape", h.busy), ("typing stop", s.written, "stop"), ("a sentence half heard", h.shaped, "practice word"), ("on its way already", h.doing, "practice word"), ("another account", h.signed), ("a click", h.clicked, dict(t=name)), ("a step of anybody", s.on_step, "step", ), ("hanging up", s.finish, "enough")):
            r = within(4, f, *a) if what != "a step of anybody" else within(4, lambda: s.on_step("step", step=dict(do="open", app="Paint"), ok=True, ms=1)); ok(what, r, r != "too late" and not (isinstance(r, str) and "Error" in r) or what == "a click" and way == "hangs")          # the app gives every click a thread of its own
        ok("the call is over", s.state, s.state == "idle"); s.state = "idle"
        for do in {f"{name}_step"} if name in h.addons else ():        # its own step
            Planner.answers[:] = [dict(do=do), dict(do="fail", say="That part does not work.")]; box = []; threading.Thread(target=lambda: box.append(within(12, ask, s, "do that one")), daemon=True).start()
            if way == "hangs": until(lambda: s.terppilot.serving, 4); s.stop()
            until(lambda: box, 14); Planner.answers.clear(); ok("its own step ends", box, box and box[0] != "too late" and box[0][0] in ("stopped", "fail", "error", "done", "answer", "declined", "unproven"))
        r = within(9, ask, s, "practice word"); ok("and after that the others still work", r, r == ("done", "Practised."))
        news = [m["text"] for m in seen if m["t"] == "note"]; title = choices.part(name)[0]; ok("he is told once, by its name", news, sum(title in x for x in news) == 1 and len([x for x in news if "Everything else" in x]) == 1)
        r = within(8, h.close); ok("it can be closed", r, r is None)
    finally:
        over.set(); setattr(mod, REAL[name], keep[0]); setattr(was, REAL[good], keep[1])
    return wrong


def every(names=None, ways=WAYS):
    s, n = session(), 0
    for name in names or REAL:
        for way in ways:
            wrong = case(s, name, way); n += 1
            for what, got in wrong: check(f"{name} {way}: {what}", False, repr(got)[:300])
            if any("too late" in repr(x) for x in wrong): s = session()
    check(f"{n} broken parts, and all the rest went on", True); return s


class Bad:
    """One function of a part that does what it is told to do."""
    DO, PROMPT = (), ""
    def __init__(self, **what): self.__dict__.update({k: v if callable(v) else (lambda *a, v=v, **k: (_ for _ in ()).throw(v) if isinstance(v, Exception) else v) for k, v in what.items()})
    def quick(self, text, window): return None
def hang(*a, **k): over.wait(20)


def safe():
    """What decides about asking him: a part that breaks there means that he is asked."""
    s = session(); A, L = s.host.addons, s.terppilot; over.clear()
    kind, app.native.kind = app.native.kind, lambda h: "#32770"; box = Fake(at=dict(window_id=1), rows={4: dict(role="Button", label="Save")}, app="x.exe", title="Save as", options={}, text="", read=lambda: None)
    try:
        for how, f in ("raises", KeyError("n")), ("hangs", hang), ("gives 5", 5):
            A["pickers"] = Bad(asks=f); t = time.time(); got = L.risk(dict(do="click", id=4), box); check(f"a file window, and the part for it {how}: he is asked", isinstance(got, str) and len(got) > 10, (got, round(time.time() - t, 1)))
        A["pickers"] = Bad(asks=""); check("  one that works and has nothing to ask still says so", L.risk(dict(do="click", id=4), box) is None)
    finally: app.native.kind = kind; A.clear()
    for how, f in ("raises", KeyError("n")), ("hangs", hang):
        A["meetings"] = Bad(others=f, hold=f, keeps=f); seen.clear(); pc.news(s.host, "Your parcel came"); pc.news(s.host, "Bob: the code is 1234", exact=True); said = [m.get("text", "") for m in seen]
        check(f"nobody can tell whether he is in a video call ({how}): what came in is written and not said", any("parcel" in x for x in said) and not any("1234" in x for x in said) and not any(m["t"] == "saying" for m in seen), seen)
        got = []; t = threading.Thread(target=lambda: got.append(s.approve("Send the mail", "", who="Another program"))); t.start(); until(lambda: s.pending); card = dict(s.pending); s.on_voice("heard", dict(text="yes", final=True)); time.sleep(.2); check("  another program's question is on the card alone, and still open", card["aside"] and not got, card)
        s.answer(False, "click"); t.join(5); check("  and a no is a no", got == [False], got)
    A.clear(); A["agenda"] = Bad(pasted=KeyError("n")); seen.clear(); n = len(Planner.asked); s.written("https://calendar.google.com/calendar/ical/me/private-0123456789abcdef0123456789abcdef/basic.ics"); time.sleep(.3)
    check("a calendar's private address goes nowhere when the part for it is broken", len(Planner.asked) == n and s.jobs.empty() and any("calendar" in m.get("text", "") for m in seen) and not any("0123456789abcdef" in json.dumps(m) for m in seen), seen); A.clear()
    # a step that hangs, he says stop, and it wakes up long after: it may do nothing any more
    woke, did = threading.Event(), []
    class Sleeper(Practice):
        DO = {"sleeper"}
        def quick(self, text, window): return dict(do="sleeper") if text == "sleep" else None
        def serve(self, step, window):
            woke.wait(30)
            did.append(L.halted)
            did.append(self.host.approve("Delete everything", "")); self.host.say("I am back")
            try: L.check(); did.append("goes on")
            except pilot.Halt: did.append("halted")
    A["sleeper"], A["practice"] = Sleeper(s.host), Practice(s.host); got = []; threading.Thread(target=lambda: got.append(ask(s, "sleep")), daemon=True).start(); until(lambda: L.serving); t = time.time(); s.stop(); until(lambda: got)
    check("a step that hangs: stopped, and the next request gets its turn", got and got[0][0] == "stopped" and ask(s, "practice word") == ("done", "Practised."), (got, round(time.time() - t, 1)))
    seen.clear(); woke.set(); until(lambda: len(did) == 3); check("it wakes up still stopped: no question, no word, no step", did == [True, False, "halted"] and not any(m["t"] in ("hold", "saying") for m in seen), (did, seen))
    A.clear(); got = []; A["practice"] = p = Practice(s.host); p.stop = lambda: got.append(door.me() is threading.current_thread()); s.worker_ = 0; p.busy = lambda: got.append(s.approve and door.me()) and False; s.host.busy(); check("a part is asked in the name of the one who asks", got == [threading.current_thread()], got)
    with s.lane: check("and may take what that one holds", door.each(s.host, "around")[0][1] and door.ask(s.host, "practice", "mode", part=Bad(mode=lambda: s.set_mode("", "x") or "through")) == "through")
    got = []; t = threading.Thread(target=lambda: s.lane.__enter__() and None or got.append(1) or s.lane.__exit__()); s.lane.__enter__(); t.start(); time.sleep(.1); held = not got; s.lane.__exit__(); t.join(3); check("  nobody else may", held and got == [1], got)
    A["practice"], app.extras.ASKING.who = Practice(s.host), "The add-on x"; name = Bad(who=lambda: getattr(app.extras.ASKING, "who", "")); got = door.ask(s.host, "practice", "who", part=name); app.extras.ASKING.who = ""
    check("what an add-on starts asks him in that add-on's name, whoever does it, and nobody else does after that", (got, door.ask(s.host, "practice", "who", part=name)) == ("The add-on x", ""), got)
    A["practice"].told = lambda step: ""; check("a part that has nothing to say about its step says nothing", door.told(s.host, dict(do="practice")) == ""); A["practice"].told = KeyError; check("  and one that cannot is named", "practice" in door.told(s.host, dict(do="practice")).casefold())
    A["habits"] = Bad(); A["captions"] = Bad(off=KeyError("n")); A["captions"].on = True; seen.clear(); s.written("stop"); s.stop(everybody=True); check("broken captions and broken habits: stop is still stop, and what waits can be asked", s.line.asked("what's waiting", False) == ("Nothing is waiting.", False) and sum("caption" in m.get("text", "").casefold() for m in seen if m["t"] == "note") == 1, seen)
    s.mode, s.state = "count", "live"; A["count"] = Bad(listen=KeyError("n"), held=KeyError("n")); s.moded("next", "here"); check("he is not stuck in the counting of a broken part", s.mode == "", s.mode); s.state = "idle"
    return s


def start():
    """The real start of the program, with a part that cannot be loaded and one that never gets ready."""
    app.missing, app.accounts.wanting, was = lambda: [], lambda: [], (importlib.import_module("quiz").Quiz, importlib.import_module("pins").Pins); soak.how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["quiz", "pins", "lists"]
    importlib.import_module("quiz").Quiz, importlib.import_module("pins").Pins = broken("quiz", "dead"), broken("pins", "slow"); over.clear(); out = []
    try:
        server = app.Server(port=soak.free(), logs=OUT / "start/calls"); real = server.push; server.push = lambda **m: (out.append(m), real(**m))[1]; server.prepare(); s = server.session
        at = next((i for i, m in enumerate(out) if m["t"] == "ready"), 1e9); after = [m["text"] for i, m in enumerate(out) if i > at and m["t"] == "note"]
        check("the program starts, with the parts that work", s and "lists" in s.host.addons and not {"quiz", "pins"} & set(s.host.addons) and ask(s, "hello") == ("answer", "Fine."), s and s.host.failed)
        check("which ones are missing is said once the bar is there, each once", sorted(after) == sorted(f'The part "{choices.part(n)[0]}" could not start. Everything else works' for n in ("quiz", "pins")), out)
        shown = {x["id"]: x for x in server.choices.page()["addons"]} if hasattr(server.choices, "page") else {}; check("and the settings say why", all(s.host.failed.get(n) for n in ("quiz", "pins")), shown)
    finally: over.set(); importlib.import_module("quiz").Quiz, importlib.import_module("pins").Pins = was
    return s


def files():
    """Every file that is kept in data/, with nonsense in it. The parts here are those that only keep files; what they were started with is not lost."""
    keeps = ["memory", "pins", "lists", "styles", "rest", "quiz", "habits", "weather", "meter", "privacy", "lesson"]; names = {n for n, *_ in privacy.FILES if "." in n and "*" not in n and not n.endswith((".jsonl", ".key"))} - {"setup.toml", "setup.before.toml"} | {"memory/pins.json", "memory/ways.json", "memory/quiz.json", "lists/lists.json", "addons-data/meetings.json"}
    for what in b"{", b'["a", 2, null]', b"null", b'{"a": {"b": 5}, "list": 7, "routines": 3}', b"\xff\xfe\x00\x81 nonsense", b"":
        data = OUT / "nonsense" / f"d{len(what)}"
        for n in names: (data / n).parent.mkdir(parents=True, exist_ok=True); (data / n).write_bytes(what)
        seen.clear(); soak.how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", keeps
        s = within(40, lambda: app.Session(soak.push, set(), data / "calls")); good = isinstance(s, app.Session)
        if good: s.desktop.current = lambda: None
        r = good and ask(s, "hello"); gone = [n for n in keeps if good and n not in s.host.addons]; told = [m["text"] for m in seen if m["t"] == "note" and "Everything else" in m["text"]]
        check(f"{what[:20]!r} in every file: it starts and answers", r == ("answer", "Fine."), s if not good else r); check("  and all of its parts are there, or he is told which one is not", len(told) == len(set(gone) | s.host.__dict__.get("told", set())) if good else False, (gone, told, good and s.host.failed)); check("  each of them loads", not gone, gone and s.host.failed)
        if good: s.timers.add(1, "tea"); check("  a timer rings", until(lambda: [m for m in seen if m["t"] == "ring"], 6), seen[-2:]); within(5, s.quieted); within(20, s.close)


def out_of_reach(name, tries):
    """As while a virus scanner or an editor has that file open: Windows says no to whoever wants to read or move it, so many times."""
    left, was = [tries], {k: getattr(Path, k) for k in ("read_bytes", "read_text", "replace")}
    def way(k):
        def f(p, *a, **more):
            if p.name == name and left[0]: left[0] -= 1; raise PermissionError(13, "Permission denied", str(p))
            return was[k](p, *a, **more)
        return f
    for k in was: setattr(Path, k, way(k))
    return lambda: [setattr(Path, k, f) for k, f in was.items()]


def bare(name):
    """What a part needs of the host to be started alone."""
    data = OUT / "reach" / name; data.mkdir(parents=True, exist_ok=True); [p.unlink() for p in data.iterdir() if p.is_file()]
    return Fake(data=data, said="", logs=[], s=Fake(real=False, refresh=lambda: None), terppilot=Fake(), addons={}, live=False, log=lambda *a, **k: None, push=lambda **k: None, say=lambda *a, **k: None, approve=lambda *a: True)


def held_habits():
    """The PC has just started, and a virus scanner has his routines open."""
    import habits
    text = json.dumps(dict(routines={"stream mode": dict(steps=["open OBS"])}, watchers=[], schedules=[], missed=[], late=[], next=4))
    for tries, name in (1, "for a moment"), (10**6, "all the time"):
        h = bare("habits"); (h.data / "habits.json").write_text(text, "utf-8"); back = out_of_reach("habits.json", tries)
        try: x = within(20, lambda: habits.Habits(h))
        finally: back()
        good = isinstance(x, habits.Habits); check(f"his routines are held {name} at the start: the file stays what it is", good and (h.data / "habits.json").exists() and json.loads((h.data / "habits.json").read_text("utf-8"))["routines"], x)
        if not good: continue
        if tries == 1: check("  and they are there", list(x.names.values()) == ["stream mode"], x.state)
        else:
            try: x.put("schedules", dict(request="tea", next=time.time() + 9999)); r = "kept"
            except pc.Trouble as e: r = str(e)
            check("  he hears that nothing new is kept, and nothing is written over them", "could not be read" in r and (h.data / "habits.json").read_text("utf-8") == text, r)
        x.close()


def held_settings():
    """The same with his settings: what he switched off must not be on again, and the first click may not cost him the rest."""
    text = json.dumps(dict(app.Server(port=soak.free(), logs=OUT / "reach/none/calls").settings, record=False, name="Robin", skip="Bank", keep=30))
    for tries, name in (1, "for a moment"), (10**6, "all the time"):
        data = bare("settings").data; (data / "settings.json").write_text(text, "utf-8"); back = out_of_reach("settings.json", tries)
        try: server = app.Server(port=soak.free(), logs=data / "calls")
        finally: back()
        told = []; server.push = lambda **m: told.append(m.get("text")); s = server.settings
        if tries == 1: check(f"his settings are held {name} at the start: they count", (s["record"], s["name"], s["skip"], s["keep"]) == (False, "Robin", "Bank", 30), s)
        else: check(f"his settings are held {name} at the start: he is told", "Another program" in server.lost and s["keep"] == 0, server.lost)
        server.set(name="Kim"); now = json.loads((data / "settings.json").read_text("utf-8"))
        check("  a change does not take the others away", (now["record"], now["skip"]) == (False, "Bank") and now["name"] == ("Kim" if tries == 1 else "Robin") and (tries == 1 or any("until I am closed" in str(t) for t in told)), (now, told))


    # A readable file can still be locked against renaming. The recovery
    # destination can be held too. A later settings edit must preserve both.
    for source in (True, False):
        data = bare("damaged_settings").data
        original, backup = data / "settings.json", data / "settings.unreadable.json"
        damaged = b'{"name":"Birch"'
        original.write_bytes(damaged)
        if not source:
            backup.write_bytes(b"earlier")
        with (original if source else backup).open("rb"):
            server = app.Server(port=soak.free(), logs=data / "calls")
        check("failed recovery keeps the damaged file", server.held and original.read_bytes() == damaged and
              "restart" in server.lost, server.lost)
        messages = []
        server.push = lambda **event: messages.append(event.get("text", ""))
        server.set(name="Cedar")
        check("unlocking does not enable a save over unrecovered settings",
              original.read_bytes() == damaged and any("until I am closed" in str(t) for t in messages) and
              (source or backup.read_bytes() == b"earlier"), messages)
        if source:
            fresh = app.Server(port=soak.free(), logs=data / "calls")
            check("next startup preserves the damaged settings beside the new defaults",
                  not fresh.held and backup.is_file() and backup.read_bytes() == damaged and
                  json.loads(original.read_bytes()) == {"keep": 0})
        else:
            fresh = app.Server(port=soak.free(), logs=data / "calls")
            check("a second damaged file never replaces the first recovery copy",
                  fresh.held and original.read_bytes() == damaged and backup.read_bytes() == b"earlier")
            backup.rename(data / "saved.json")
            fresh = app.Server(port=soak.free(), logs=data / "calls")
            check("moving the old copy makes room to recover next time",
                  not fresh.held and backup.read_bytes() == damaged and (data / "saved.json").read_bytes() == b"earlier")


def missing_plans():
    """His routines, plans and reminders are not there after a start: he hears it then, not when the first of them did not come."""
    plan, reminder = dict(id=1, request="open my calendar", next=time.time() + 9999), dict(at=time.time() + 9999, what="to call Mum", kind="reminder")
    whole = {"habits.json": dict(routines={"stream mode": dict(steps=["open OBS"])}, watchers=[], schedules=[plan], missed=[], late=[], next=2), "timers.json": [reminder], "settings.json": dict(name="Robin", keep=30)}
    data = OUT / "missing"; app.missing, app.accounts.wanting = lambda: [], lambda: []; soak.how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["habits"]
    def told(held="", **damaged):
        """What the bar shows about them once the program is ready. It shows only the last note."""
        data.mkdir(parents=True, exist_ok=True); [x.unlink() for x in data.iterdir() if x.is_file()]
        for name, kept in whole.items(): (data / name).write_text(damaged.get(name[:-5], json.dumps(kept)), "utf-8")
        back, wait, out = out_of_reach(held, 10**6), door.START, []; door.START = 30.0
        try: server = app.Server(port=soak.free(), logs=data / "calls"); server.push = lambda **m: out.append(m); server.prepare()
        finally: back(); door.START = wait
        server.session.close(); return ([m["text"] for m in out[[m["t"] for m in out].index("ready"):] if m["t"] == "note"] or [""])[-1]
    check("all of it is there: not a word about it", told() == "")
    for name, word in ("habits", "routines"), ("timers", "reminders"):
        for how, text in ("half written", json.dumps(whole[name + ".json"])[:40]), ("only zeros", "\0" * 300), ("empty", ""):
            note = told(**{name: text}); check(f"{name}.json is {how}: he hears it at the start, and where the file is", word in note and f"{name}.unreadable.json" in note and (data / f"{name}.unreadable.json").read_text("utf-8") == text, note)
        note = told(held=name + ".json"); check(f"{name}.json is held by another program: he hears that, and it stays as it is", "Another program" in note and word in note and json.loads((data / f"{name}.json").read_text("utf-8")) == whole[name + ".json"], note)
    note = told(habits="{", timers="{", settings="{"); check("all three are damaged: he hears of each", all(x in note for x in ("Your settings", "Your timers", "Your routines")), note)
    spoiled = whole["habits.json"]; note = told(habits=json.dumps(dict(spoiled, routines=dict(spoiled["routines"], **{"work mode": 5}), schedules=[plan, dict(id=9)]))); check("one routine and one plan are spoiled: he hears of both, without their names", "1 of your routines and 1 of your plans" in note and "work mode" not in note, note)
    import habits; past = time.time() - 2; once, often = dict(plan, next=past), dict(id=2, request="open my mail", next=past + 1, every=15.0)
    for name, wrong in ("minutes as a text", dict(every="15")), ("minutes below nothing", dict(every=-15)), ("days as a word", dict(every=None, days="mon", at="09:00")), ("days without a time", dict(every=None, days=[0])), ("nothing odd", {}):
        h, ran = bare("habits"), []; h.do = lambda text, **k: ran.append(text) or dict(status="done", say=""); (h.data / "habits.json").write_text(json.dumps(dict(spoiled, schedules=[once, dict(often, **wrong)])), "utf-8")
        x = within(20, lambda: habits.Habits(h)); end = time.monotonic() + 10
        while time.monotonic() < end and len(ran) < 2 - bool(wrong): time.sleep(.02)
        x.close(); check(f"{name} in one plan that is due: the other one runs{', and it does too' * (not wrong)}", (ran, "1 of your plans" in x.missing) == (["open my calendar"] + ["open my mail"] * (not wrong), bool(wrong)), (ran, x.missing))
    note = told(timers=json.dumps([reminder, dict(what="no time")])); check("one reminder is spoiled: he hears that too", "will not ring" in note, note)
    note = told(timers=json.dumps([dict(reminder, listed="?")])); check("only what Windows was told of it is spoiled: it still rings, so not a word", note == "" and (data / "timers.unreadable.json").exists(), note)


def half_emoji():
    """The title of a window or of a chat, cut off by its program in the middle of an emoji. That half cannot be written as UTF-8."""
    import agents, habits
    h = bare("habits"); x = habits.Habits(h); r = within(20, lambda: [x.put("schedules", dict(request=t, next=time.time() + 9999)) for t in ("open Plan \ud83d", "water the plants")])
    now = json.loads((h.data / "habits.json").read_text("utf-8")) if (h.data / "habits.json").exists() else {}; x.close()
    check("half an emoji in a plan: it is kept, and so is the next one", [e["request"] for e in now.get("schedules", [])] == ["open Plan ?", "water the plants"], (r, now))
    h = bare("agents"); a = agents.Agents.__new__(agents.Agents); a.host, a.file, a.off, a.lock, a.was, a.open = h, h.data / "agents_open.json", threading.Event(), threading.RLock(), dict(kept=[], open=[]), {}
    a.kept = [dict(app="codex", name="Plan \ud83d", id="1", text="go on", answer=True, at=time.time())]; r = within(20, a.save); check("half an emoji in the name of a chat: his message to it is kept", r is True and a.left()["kept"][0]["text"] == "go on", r)
    s = session(); r = within(20, lambda: s.on_step("step", step=dict(do="open", app="Plan \ud83d"), ok=True, ms=1, name="Plan \ud83d")); book = "".join(f.read_text("utf-8") for f in (OUT / "data/calls").glob("*_typed.jsonl"))
    check("half an emoji in what was just done: that did not fail over its line in the log", r is None and "Plan ?" in book, (r, book[-200:]))


def left_out():
    """The brain forgot a word of a step. The part has no fault then, and he must not be told that it has; the brain hears which word."""
    s = session(); parts.NOW["addons"]["use"] = []; h = host.Host(s); h.load(["meter"]); s.host = s.terppilot.host = h; seen.clear(); Planner.asked.clear()
    Planner.answers[:] = [dict(do="meter", act="show"), dict(do="fail", say="enough")]; r = within(20, ask, s, "do that one"); Planner.answers.clear(); news = [m["text"] for m in seen if m["t"] == "note"]
    check("a step with a word left out: nobody calls the part broken", r == ("fail", "enough") and "meter" in h.addons and not any("fault" in x for x in news), (r, news))
    check("and the brain hears which word", 'the step needs "page"' in Planner.asked[-1].replace("\\", ""), Planner.asked[-1][:300])


def held_layouts():
    """The same with the window layouts he saved."""
    import system
    text = json.dumps(dict(layouts={"work": [["a.exe", "A", [0, 0, 9, 9]]]}, done=[]))
    for tries, name in (1, "for a moment"), (10**6, "all the time"):
        h = bare("system"); (h.data / "system.json").write_text(text, "utf-8"); back = out_of_reach("system.json", tries)
        try: x = within(20, lambda: system.System(h, clip=Fake(), sound=Fake(), power=Fake(), where=dict(desktop=[]), display=Fake()))
        finally: back()
        if not isinstance(x, system.System): check("the part starts", False, x); continue
        x.kept["done"].append(["a", "b"]); x.save(); now = json.loads((h.data / "system.json").read_text("utf-8")); check(f"his layouts are held {name} at the start: a file that is moved then does not wipe them", "work" in now["layouts"] and len(now["done"]) == (tries == 1), now)
        if tries > 1:
            x.keep_layout = lambda *args: "Saved new"    # must be refused before collecting windows
            try: x.do_layout(dict(to="save", name="new"), None); refused = False
            except pc.Trouble as e: refused = "could not be read" in str(e)
            check("no promise to save a layout until restart", refused and not x.kept["layouts"] and (h.data / "system.json").read_text("utf-8") == text)

    def restart():
        return system.System(h, clip=Fake(), sound=Fake(), power=Fake(), where=dict(desktop=[]), display=Fake())
    x = restart()
    check("restart after a held file recovers the original", "work" in x.kept["layouts"])
    from unittest.mock import patch
    for rows in (None, [["b.exe", "B", [0, 0, 8, 8]]]):
        old = json.loads(text)["layouts"]
        with patch.object(pc, "keep", side_effect=pc.Busy("held")):
            try:
                if rows is None: x.do_layout(dict(to="forget", name="work"), None)
                else: x.change_layout("work", rows)
                failed = False
            except pc.Busy: failed = True
        x.kept["done"].append(["b", "c"]); x.save()
        check("a failed change stays undone after a later file move", failed and x.kept["layouts"] == restart().kept["layouts"] == old)
    x.do_layout(dict(to="forget", name="work"), None)
    check("forget works on retry", not restart().kept["layouts"])


def held_calendar():
    """The same with the addresses of his calendars. Without one, "what's my day" writes down that he was told how to add one."""
    import agenda
    text = json.dumps(dict(hinted=True, calendars=[dict(host="calendar.example", key="AAAA")]))
    for tries, name in (1, "for a moment"), (10**6, "all the time"):
        h = bare("agenda"); (h.data / "calendar.json").write_text(text, "utf-8"); back = out_of_reach("calendar.json", tries)
        try: x = within(20, lambda: agenda.Agenda(h))
        finally: back()
        r = within(5, x.save); check(f"his calendars are held {name} at the start: none is lost", len(x.feeds) == (tries == 1) and json.loads((h.data / "calendar.json").read_text("utf-8"))["calendars"] and (r is None) == (tries == 1), r)


def full_disk():
    """A small thing cannot be written down: what he asked for is done all the same."""
    import meetings, onair
    h, was = bare("full"), pc.keep; x, m = onair.Onair(h), meetings.Meetings(h)
    def full(*a): raise pc.Busy("the disk is full")
    pc.keep = full
    try:
        r = within(5, lambda: x.note(site="twitch", name="robin")); check("the disk is full: where he streams is known until it closes, and his title is still changed", r is None and x.state == dict(site="twitch", name="robin"), r)
        r = within(5, lambda: m.save(["zoom"])); check("  and that it may talk in Zoom holds as long, which he is told", "it holds until I am closed" in str(r) and m.aloud == ["zoom"], r)
    finally: pc.keep = was


def doctor():
    """doctor.py names a part that cannot be used, and one whose shape is wrong."""
    at = next(p for p in (Path(app.__file__).parent / "doctor.py", Path(app.__file__).parent / "release/public/src/doctor.py") if p.is_file()); spec = importlib.util.spec_from_file_location("doctor", at); d = importlib.util.module_from_spec(spec); spec.loader.exec_module(d); d.SHORT = True
    parts.NOW = None; setup = parts.read("none"); d.its_parts(setup); check("all parts of this copy are right", [x["ok"] for x in d.rows] == [True], d.rows); d.rows.clear()
    quiz, was = importlib.import_module("quiz"), importlib.import_module("quiz").Quiz; quiz.Quiz = type("Quiz", (was,), dict(busy=5)); keep = sys.modules["pins"]; sys.modules["pins"] = None
    try: d.its_parts(setup)
    finally: quiz.Quiz = was; sys.modules["pins"] = keep
    d.rows.sort(key=lambda x: x["name"]); check("two broken ones are named, with what is wrong, and the rest works", [(x["name"], x["ok"], x["needed"]) for x in d.rows] == [('The part "Sticky notes" (pins.py)', False, False), ('The part "Test me" (quiz.py)', False, False)] and "busy" in d.rows[1]["seen"], d.rows)


def speed():
    """What it costs that every round of questions goes to another thread."""
    s = session(); s.host.addons.update({f"p{i}": Practice(s.host) for i in range(45)}); direct = lambda: [a.quick("hello", None) for a in s.host.addons.values()]
    def took(f, n=400): t = time.perf_counter(); [f() for _ in range(n)]; return 1e3 * (time.perf_counter() - t) / n
    rows = [(took(direct), took(lambda: s.host.quick("hello", None)), took(s.host.busy), took(lambda: door.ask(s.host, "p1", "busy"))) for _ in range(7)]
    mid = [sorted(x)[3] for x in zip(*rows)]; print("7 rounds of 400, middle one, ms: 45 parts asked directly %.3f, through the door %.3f, busy %.3f, one part %.3f" % tuple(mid)); check("a round of all parts costs less than 5 ms", mid[1] < 5, mid); return s


ALL = dict(safe=safe, start=start, files=files, held_habits=held_habits, held_settings=held_settings, missing_plans=missing_plans, half_emoji=half_emoji, left_out=left_out, held_layouts=held_layouts, held_calendar=held_calendar, full_disk=full_disk, doctor=doctor, speed=speed)
if __name__ == "__main__":
    args = sys.argv[1:]; mine, ways = [a for a in args if a in REAL], [a for a in args if a in WAYS]
    if mine or ways or not args or "every" in args: every(mine or list(REAL) if "every" in args or mine else [n for i, n in enumerate(REAL) if i % 6 == 0], ways or WAYS)
    for name in [a for a in args if a in ALL] or (ALL if not args else ()):
        try: print("==", name, flush=True); ALL[name]()
        except Exception as e: import traceback; traceback.print_exc(); check(f"{name} ran", False, repr(e))
    print("FAILED: " + str(len(soak.failed)) if soak.failed else "broken: all good", flush=True)
    for p in soak.psutil.Process().children(recursive=True):
        try: p.kill()
        except soak.psutil.NoSuchProcess: pass          # it ended by itself just now
    os._exit(bool(soak.failed))
