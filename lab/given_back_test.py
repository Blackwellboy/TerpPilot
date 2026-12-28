"""What is over gives its memory back: a voice and a speech model that were swapped, old ways back, a thinker that came too late. No model, no window, no sound.

    python lab/given_back_test.py
"""
import gc, os, sys, tempfile, threading, time, types, weakref
from pathlib import Path
from types import SimpleNamespace as Fake
os.environ.setdefault("TERPPILOT_DATA", tempfile.mkdtemp(prefix="given-back-"))
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import app, likely, parts, speech, undo
bad = []


def check(name, ok, seen=""): print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True); ok or bad.append(name)
def until(ok, wait=20):
    end = time.time() + wait
    while time.time() < end and not ok(): time.sleep(.01)
    return bool(ok())


def voices():
    class Voice:
        least, title = 0, "stand-in"
        def wav(self, *_): return b""
        def speaks(self, *_): return True
    made = []; was, speech.choose = speech.choose, lambda *a: made.append(v := Voice()) or v
    try:
        kept = []; before = threading.active_count()
        def once():
            mouth = speech.LocalVoice(lambda *_: None, lambda **_: None); until(lambda: mouth.engine); kept.append(weakref.ref(mouth.engine)); mouth.close()
        for _ in range(3): once()
        made.clear(); check("a voice that was closed goes, and its thread as well", until(lambda: threading.active_count() <= before and not any(r() for r in kept)), (before, threading.active_count(), [r() for r in kept]))
    finally: speech.choose = was


def hearing():
    class Model:
        model, hf_tokenizer = Fake(device="cpu", is_multilingual=False), None
        def encode(self, sound): return "taken in", sound
    stand = types.ModuleType("faster_whisper.tokenizer"); stand.Tokenizer = lambda *a, **k: None
    had = {n: sys.modules.get(n) for n in ("faster_whisper", "faster_whisper.tokenizer")}; sys.modules.update({"faster_whisper": types.ModuleType("faster_whisper"), "faster_whisper.tokenizer": stand})
    gc.disable()
    try:
        m = Model(); j = likely.Judge(m); check("the judge still hears what the model takes in", m.encode("words") == ("taken in", "words") == j.last.sound)
        gone = weakref.ref(m); del m; check("a speech model goes at once when another one takes its place", gone() is None)
        m = Model(); usual, me = Model.encode, weakref.ref(m); m.encode = lambda sound: usual(me(), sound[:3]); j = likely.Judge(m)
        check("a model that was made to take in less still does with the judge", m.encode("words") == ("taken in", "wor") == j.last.sound, j.last.sound)
        gone = weakref.ref(m); del m; check("and it goes at once as well", gone() is None)
    finally:
        gc.enable(); [sys.modules.pop(n) if m is None else sys.modules.update({n: m}) for n, m in had.items()]


def ways_back():
    class Window: pass
    past, now = undo.Past(), [1e9]; was, undo.time = undo.time, Fake(time=lambda: now[0], sleep=time.sleep, perf_counter=time.perf_counter)
    try:
        w, f = Window(), Window(); held, file = weakref.ref(w), weakref.ref(f)
        past.begin(); past.add("text", "the text", lambda w=w: w, settle=lambda *_, w=w: w, waits=lambda w=w: w); past.add("files", "the file", lambda f=f: f); del w, f
        now[0] += undo.AGE - 1; past.begin(); past.add("click", "a click"); check("for ten minutes all of it can be put back", held() and len(past.jobs()) == 2, past.jobs())
        now[0] += 2; past.begin(); past.add("click", "a click"); gc.collect(); check("after that the windows it held are let go", held() is None)
        check("  files can still be put back all day", file() and [d.said for job in past.jobs("files") for d in job] == ["the file"]); check("  and what was done is still known", len(past.done) == 4 and len(past.jobs()) == 2, past.done)
        held = Window(); d = past.add("text", "late", lambda: held); now[0] += undo.AGE + 1; past.busy = True; past.add("files", "an agent's", job=99); check("nothing is let go while things are being put back", d.back is not None)
        past.busy = False; past.add("click", "a click"); check("  but after it", d.back is None)
        w = Window(); held = weakref.ref(w); past.add("text", "the last one", lambda w=w: w); del w; past.expire(); gc.collect(); early = held(); now[0] += undo.AGE + 1; del early; past.expire(); gc.collect()
        check("he does nothing more: it is let go all the same", held() is None)
    finally: undo.time = was


def thinkers():
    go, made = threading.Event(), []
    def new():
        go.wait(10); made.append(b := Fake(shut=[], gone=lambda: False)); b.close = lambda: b.shut.append(1); return b
    def fresh(): go.clear(); made.clear(); s = app.Session.__new__(app.Session); s.thinker, s.new_thinker, s.log, s.terppilot = None, new, lambda *a, **k: None, Fake(gone=lambda: False); s.warm_thinker(); return s
    s = fresh(); check("the start does not wait for the thinker", s.thinker is None); threading.Timer(.2, go.set).start(); got = s.mind_for("words")
    check("a hard question waits for the one on its way and makes no second one", got is s.thinker and made == [got] and not got.shut, made)
    s = fresh(); s.gone = True; go.set(); s.waking.join(10); check("one that comes after the end is closed", s.thinker is None and made[0].shut == [1], made)
    s = fresh(); s.thinker = other = Fake(gone=lambda: False); go.set(); s.waking.join(10); check("and one that comes after another was chosen", s.thinker is other and made[0].shut == [1], made)
    s = fresh(); was, parts.NOW = parts.NOW, {**parts.now(), "thinker": {**parts.now()["thinker"], "model": "another"}}; go.set(); s.waking.join(10); parts.NOW = was; check("and one for a setup that no longer holds", s.thinker is None and made[0].shut == [1], made)
    s = fresh(); was, parts.NOW = parts.NOW, {**parts.now(), "voice": {}}; go.set(); s.waking.join(10); parts.NOW = was; check("but not because of another voice", s.thinker is made[0] and not made[0].shut, made)
    s = fresh(); s.terppilot = Fake(gone=lambda: True); t = time.monotonic()
    try: s.mind_for("words"); said = "nothing"
    except app.Halt as e: said = str(e)
    check("stop ends the waiting at once", said == "stop" and time.monotonic() - t < 2, said); go.set()
    s = fresh(); s.new_thinker = lambda: (_ for _ in ()).throw(RuntimeError("no")); s.warm_thinker(); s.waking.join(10); check("without one the start goes on", s.thinker is None); go.set()


def searchers():
    """The one that looks things up on the web. He quits, or a question comes, while one is still starting."""
    def fresh(late=1):
        go, made, s = threading.Event(), [], app.Session.__new__(app.Session)
        def new(setup=None):
            made.append(b := Fake(shut=[], gone=lambda: bool(b.shut))); b.close = b.kill = lambda: b.shut.append(1)
            len(made) <= late and go.wait(10); return b
        nothing = Fake(close=lambda: None)
        s.searcher = s.thinker = s.limited = s.standin = None; s.search_brain, s.search_setup, s.log, s.end, s.terppilot = new, parts.now, lambda *a, **k: None, lambda *a, **k: None, Fake(brain=None)
        s.spare = s.host = s.wake = s.timers = s.voice = s.speakers = s.outside = s.hands = nothing; s.desktop = Fake()
        return s, go, made
    def asks(s, got):
        try: got.append(s.mind_for("web"))
        except app.Halt as e: got.append(str(e))
    def waiting(s, made):
        s.warm_search()
        check("the warm helper entered construction", until(lambda: made, 5))
        entered, join, got = threading.Event(), s.warming.join, []
        def joined(timeout=None):
            entered.set()
            return join(timeout)
        s.warming.join = joined
        t = threading.Thread(target=asks, args=(s, got))
        t.start()
        check("the question actually waited on warmup", entered.wait(3))
        return got, t
    player, app.pc.player = app.pc.player, Fake(close=lambda: None); saved, app.meter.book = app.meter.book, Fake(save=lambda *a, **k: None)
    try:
        s, go, made = fresh(); got, t = waiting(s, made); go.set(); t.join(10)
        check("a question for the web waits for the one on its way and makes no second one", got == made == [s.searcher] and not made[0].shut, made)
        s, go, made = fresh(); got, t = waiting(s, made); s.close(); go.set(); t.join(10); s.warming.join(10)
        check("he quits while a question waits for it: it is closed, and no other one is started", got == ["stop"] and len(made) == 1 and all(b.shut for b in made), (got, made))
        s, go, made = fresh(); s.warming = Fake(is_alive=lambda: False); got = []; t = threading.Thread(target=asks, args=(s, got)); t.start(); until(lambda: made); s.close(); go.set(); t.join(10)
        check("he quits while a question starts one of its own: that one is closed", got == ["stop"] and len(made) == 1 and made[0].shut, (got, made))
        s, go, made = fresh(); s.warm_search(); until(lambda: made); first, s.warming, got = s.warming, Fake(is_alive=lambda: False), []; asks(s, got); go.set(); first.join(10)
        check("one that comes after a question no longer waited for it is closed, and the other one stays", got == [s.searcher] == [made[1]] and made[0].shut and not made[1].shut, (got, made))
        s, go, made = fresh(0); s.warming, first, slow = Fake(is_alive=lambda: False), s.search_brain, threading.Event()
        def held(setup=None): b = first(); slow.set(); go.wait(10); return b
        s.search_brain = held; got = []; t = threading.Thread(target=asks, args=(s, got)); t.start()
        check("the direct request started first", slow.wait(5))
        s.search_brain = first; s.warm_search(); s.warming.join(10); go.set(); t.join(10); s.close()
        check("a new connection brings one while a question starts its own: one of them stays, and after the end none", got == [made[1]] and all(b.shut for b in made), (got, made))
    finally: app.pc.player, app.meter.book = player, saved


for part in (voices, hearing, ways_back, thinkers, searchers): part()
print(f"{len(bad)} failed" if bad else "All good."); sys.stdout.flush(); os._exit(bool(bad))
