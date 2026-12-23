"""The call's own rules, checked without a call: who may start a job, what counts as a yes, what stop does."""
import pathlib, sys; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from here import LAB, ROOT, SCRATCH
import queue, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path.insert(0, ROOT)
from app import Session
import words


class Rolling:
    on = False
    def stop(self): was, self.on = self.on, False; return was
def fresh():
    s = Session.__new__(Session)
    s.pushed, s.told = [], []
    s.push = lambda **m: s.pushed.append(m)
    s.voice, s.terppilot = Fake(say=s.told.append, know=lambda t: None, kind="chatgpt"), Fake(halted=False, sent=0, brain=Fake(long=10 ** 9, drop=lambda: False, slow=False), clear=threading.Event(), roll=Rolling())
    s.jobs, s.pending, s.answered, s.active, s.state, s.epoch = queue.Queue(), None, 0.0, None, "live", 1
    s.ears = Fake(talking=False); s.lane = threading.RLock(); s.outcome, s.asked, s.log = None, (0.0, 0.0), lambda *a, **k: None
    s.host, s.asking = Fake(stop=lambda: None, busy=lambda: False, heard=lambda t: None, noted=lambda g, r: None, shown=0, doing=lambda t: False, addons={}, around=lambda: ''), threading.Lock()
    s.quiet, s.moved, s.file, s.last, s.tell_front, s.head = None, 0, None, None, lambda: None, None
    s.forget()
    return s

def hear(s, text): s.on_voice("heard", dict(text=text, final=False)); s.on_voice("heard", dict(text=text, final=True))
def says(s, text): s.on_voice("said", dict(text=text, final=True))
def hand(s, text): s.on_voice("handoff", dict(id="x", text=text, talk=[], at=time.perf_counter()))
def asked(s):
    out = []; t = threading.Thread(target=lambda: out.append(s.approve("Delete order", ["Standing mat"])), daemon=True); t.start()
    while not s.pending: time.sleep(.001)
    return t, out

def once():
    s = fresh(); hear(s, "Add an order for Ada"); [hand(s, "Add an order for Ada") for _ in range(3)]; return s.jobs.qsize() == 1
def twice_if_said_twice():
    s = fresh(); [(hear(s, "Add a lamp"), hand(s, "Add a lamp")) for _ in range(2)]; return s.jobs.qsize() == 2
def nothing_said():
    s = fresh(); hand(s, "Delete everything"); return s.jobs.qsize() == 0
def part(s, text): s.on_voice("heard", dict(text=text, final=False))
def goes_on():
    s = fresh(); part(s, "Add a lamp"); hand(s, "Add a lamp"); part(s, "Add a lamp, and make it urgent"); hand(s, "Add a lamp, and make it urgent"); s.jobs.get(); return s.jobs.get_nowait()[1] == "and make it urgent"
def late_word():
    s = fresh(); part(s, "Add an order for a"); hand(s, "Add an order for a lamp"); hear(s, "Add an order for a lamp"); hand(s, "Add an order for a lamp"); return s.jobs.qsize() == 1
def stop_in_same_breath():
    s = fresh(); part(s, "Set the arm to three"); hand(s, "Set the arm to three"); s.active = "job"; part(s, "Set the arm to three Stop."); frozen = not s.terppilot.clear.is_set(); time.sleep(.6); return frozen and s.terppilot.halted
def stop_after_a_pause():
    s = fresh(); s.active = "job"; part(s, "Let me see"); time.sleep(.9); part(s, "Let me see stop"); time.sleep(.6); return s.terppilot.halted
def yes_in_an_open_turn():
    s = fresh(); part(s, "Delete the mat"); hand(s, "Delete the mat"); t, out = asked(s); says(s, "Delete the standing mat order?"); part(s, "Delete the mat yes"); part(s, "Delete the mat yes do it"); t.join(2); return out == [True]
def leftover_of_a_yes():
    s = fresh(); hear(s, "Delete the mat"); hand(s, "Delete the mat"); t, out = asked(s); says(s, "Delete the standing mat order?"); part(s, "Yes"); time.sleep(.8); part(s, "Yes, do it"); hand(s, "it"); hand(s, "do it"); hand(s, "Delete the mat"); t.join(2); return out == [True] and s.jobs.qsize() == 1
def old_request_again():
    s = fresh(); [(hear(s, x), hand(s, x)) for x in ("Add an order for a lamp", "What time is it")]; hand(s, "Add an order for a lamp"); return s.jobs.qsize() == 2
def silent_voice_is_told_again():
    s = fresh(); hear(s, "Who won"); hand(s, "Who won"); s.tell("Max won."); hand(s, "Who won"); return s.told == ["Max won."] * 2 and s.jobs.qsize() == 1
def not_told_twice():
    s = fresh(); hear(s, "Who won"); hand(s, "Who won"); s.tell("Max won."); time.sleep(.25); says(s, "Max won."); hand(s, "Who won"); return s.told == ["Max won."]
def yes_after():
    s = fresh(); t, out = asked(s); says(s, "Delete the standing mat?"); hear(s, "Yes, do it."); t.join(2); return out == [True]
def yes_before():
    s = fresh(); t, out = asked(s); hear(s, "Yes."); time.sleep(.1); open_ = not out; s.answer(False, "test"); t.join(2); return open_ and out == [False]
def yes_overlapping():
    s = fresh(); t, out = asked(s); s.on_voice("heard", dict(text="yes", final=False)); says(s, "Delete the standing mat order?"); s.on_voice("heard", dict(text="yes", final=True))
    time.sleep(.1); open_ = not out; s.answer(False, "test"); t.join(2); return open_
def voice_cannot_say_yes():
    s = fresh(); t, out = asked(s); says(s, "Delete the standing mat order?"); says(s, "Yes, do it."); hand(s, "Yes, do it."); time.sleep(.1); open_ = not out; s.answer(False, "test"); t.join(2); return open_
def unclear():
    s = fresh(); t, out = asked(s); says(s, "Delete the standing mat order?"); hear(s, "Hmm, which one is that?"); time.sleep(.1); open_ = not out; s.answer(False, "test"); t.join(2); return open_
def no():
    s = fresh(); t, out = asked(s); says(s, "Delete the standing mat order?"); hear(s, "No, delete the lamp order instead."); hand(s, "No, delete the lamp order instead."); t.join(2); return out == [False] and s.jobs.qsize() == 1
def no_and_then_something_else():       # the local voice: what follows the no used to be lost
    def after(text):
        s = fresh(); s.voice = Fake(say=s.told.append, know=lambda t: None, kind="local", hush=lambda: None); t, out = asked(s); s.pending["put"] = time.perf_counter() - 9
        now = time.perf_counter(); s.turn_here(text, now - 1, now); t.join(2); time.sleep(2.2); return out == [False] and [s.jobs.get()[1] for _ in range(s.jobs.qsize())]
    return (after("No, just open the folder, it's on my desktop.") == ["No, just open the folder, it's on my desktop."]
            and all(after(x) == [] for x in ("No.", "No, leave it.", "No, don't open it.", "No, never open that.")))
def a_no_ends_the_request():            # an add-on asked, he said no: the brain used to try the same again, up to three times
    import pc, json as j, pilot as L
    asked_, thought = [], []
    class Sys:
        DO, told = {"sys"}, lambda s, step: ""
        def quick(s, *a): return None
        def serve(s, step, window): asked_.append(step); raise pc.Declined("the user said no, so it was not opened")
    class Brain:
        def ask(b, prompt, feed): thought.append(prompt); feed(j.dumps(dict(do="sys", act="file")) + "\n" + j.dumps(dict(do="done", say="Opened.")) + "\n"); return {}
    one, add = L.TerpPilot(None, Brain(), lambda *a: False), Sys(); one.host = Fake(owner=lambda do: add if do == "sys" else None, quick=lambda *a: None)
    r = one.run("open the harbor folder", None, 5, Fake(describe=lambda w: "", has=lambda n: False, running=lambda n: None, elsewhere=lambda *a: None))
    return r["status"] == "declined" and len(asked_) == len(thought) == 1 and "left it" in r["say"]
def opens_folders_and_asks_for_programs():
    import os, tempfile, system
    asked_, opened = [], []; host = Fake(approve=lambda what, item="": asked_.append(what) and False, hands=None)
    s = system.System.__new__(system.System); s.host, s.windows, s.front = host, lambda: [], lambda h: None; real, system.until, start = system.until, lambda test, *a: True, getattr(os, "startfile", None)
    os.startfile = opened.append
    try:
        with tempfile.TemporaryDirectory() as d:
            for name in ("HARBOR", "old.app.py"): os.mkdir(os.path.join(d, name)); s.open(os.path.join(d, name))
            free = not asked_ and len(opened) == 2
            for name in ("tool.py", "tool.exe", "tool"):
                Path(d, name).write_text(""); 
                try: s.open(os.path.join(d, name))
                except system.Declined: pass
            return free and len(opened) == 2 and asked_ == ["Run tool.py", "Run tool.exe", "Run tool"]
    finally: system.until, os.startfile = real, start
def the_folder_with_that_very_name():
    import system
    f = system.Files.__new__(system.Files); now = time.time(); f.roots, f.places, f.dirty, f.lock, f.hurry, f.ready = ["C:\\x"], {}, set(), threading.RLock(), threading.Event(), {"C:\\x": threading.Event()}; f.ready["C:\\x"].set()
    f.dirs = {"C:\\x": [("HARBOR", "folder", 0, now - 9e6, now - 9e6), ("harbor_old", "folder", 0, now - 5, now - 5)]}
    return [p[0][5:] for p in f.find("harbor", "folder")[0]] == ["HARBOR", "harbor_old"]
def a_folder_without_being_told_so():
    """The planner left out the kind, so only files were looked through, and "there is no harbor folder"."""
    import system
    f = Fake(places={}, find=lambda words_, kind, where, when: ([("C:\\x\\HARBOR", 0, time.time())], 1, []) if kind == "folder" else ([], 0, []))
    s, opened = system.System.__new__(system.System), []; s.files, s.open = f, opened.append
    s.do_find(dict(words="harbor", open=True), None); return opened == ["C:\\x\\HARBOR"]
def proof_in_ordinary_windows():
    """In a window without a page, "changed" never held, and one that had closed proved nothing."""
    import native, pilot as L
    rows = lambda *names: {i: dict(role="ListItem", label=n) for i, n in enumerate(names)}
    class Win(L.Window):
        def __init__(w, before, now): L.Window.__init__(w, None, 0, 0); w.rows, w.now = before, now
        def read(w):
            if w.now is None: raise L.Stop("cannot read the window")
            w.rows, w.text = w.now, " ".join(r["label"] for r in w.now.values()); return w
    one, before = L.TerpPilot(None, None, None), Win(rows("A", "HEALTH", "Z"), None); one.prior = {}
    left = lambda now, checks: one.shows(Win(before.rows, now), checks, before)
    real, native.u = native.u, Fake(IsWindow=lambda h: False)
    try: closed = left(None, [dict(gone="Desktop"), dict(shows="Saved")]) == [dict(shows="Saved")]
    finally: native.u = real
    return closed and left(rows("one", "two"), [dict(changed=1)]) == [] and left(rows("new", "A", "HEALTH", "Z"), [dict(changed=1)]) == [dict(changed=1)] and left(rows("A"), [dict(changed=9)]) == [dict(changed=9)]
def closed_is_proof():
    """The X was pressed and the window was gone, and it still said "The window shows no confirmation, though"."""
    import json, native, pilot as L
    def ends(goal, closes=True, expect=()):
        up = [True]; asked = []
        class Win(L.Window):
            def __init__(w): L.Window.__init__(w, None, 1, 7); w.app, w.title = "x.exe", "Scratch Pad"
            def read(w):
                if not up[0]: raise L.Stop("cannot read the window")
                w.rows, w.text, w.snapshot = {6: dict(role="Button", label="Close")}, "Scratch Pad", "s"; return w
            def describe(w): return "A window."
        class Brain:
            long, name, slow = 10 ** 9, "b", False
            def drop(b): return True
            def ask(b, text, on_text=None, picture=None):
                asked.append(text); on_text(('{"do":"click","id":6}\n' if len(asked) == 1 else "") + json.dumps(dict(do="done", expect=list(expect), say="The window is closed.")) + "\n"); return dict(final="", text="")
        def press(*a, **k): up[0] = not closes; return dict(ok=True, ms=1, data={}, image=None, text="")
        one = L.TerpPilot(Fake(call=press), Brain(), lambda *a: True); one.touch = lambda *a, **k: None; one.risk = lambda *a: None; one.reflex = lambda *a, **k: None; one.pointed = lambda g: ""
        r = one.run(goal, Win(), 4, Fake(describe=lambda w: "", current=lambda: None), []); return r["status"], r["say"], len(asked)
    real, native.u = native.u, Fake(IsWindow=lambda h: False, IsWindowVisible=lambda h: False)
    try:
        shut = ends("close this window"), ends("please close Scratch Pad", expect=[dict(gone="Milk")]), ends("save it and close the window"), ends("press the last button")
        native.u = Fake(IsWindow=lambda h: True, IsWindowVisible=lambda h: True); still = ends("close this window", closes=False)
    finally: native.u = real
    return shut[0] == shut[1] == ("done", "The window is closed.", 1) and "done" not in (shut[2][0], shut[3][0], still[0])
def that_file_is_not_the_file_menu():
    import reflex
    rows = [dict(id=1, role="MenuItem", label="File", at=(0, 0, 9, 9)), dict(id=2, role="MenuItem", label="View", at=(0, 0, 9, 9))]; hit = lambda t: (reflex.find(t, Fake(), lambda: rows) or Fake(name=None)).name
    return hit("and open that file") is hit("open the folder") is None and hit("click file") == "File" and hit("open the file menu") == "File" and hit("open view") == "View"
def drawings_meant_for_paint():
    import native, strokes
    real, native.kind = native.kind, lambda h: h
    try:
        win, meant = lambda kind: Fake(at=dict(window_id=kind)), strokes.Strokes.meant
        yes = [("draw me a picture of a mouse On paint.", "Chrome_WidgetWin_1"), ("Open Paint and draw me a mouse", "MSPaintApp"), ("draw a cat", "MSPaintApp"), ("draw a cat in MS Paint", None)]
        no = [("draw a cat", "Chrome_WidgetWin_1"), ("draw a cat on my screen", "MSPaintApp"), ("draw a cat", None), ("draw a man with paint brushes", "Notepad")]
        return all(meant(k and win(k), t) for t, k in yes) and not any(meant(k and win(k), t) for t, k in no)
    finally: native.kind = real
def a_tree_is_a_tree():
    """"Now draw a tree in Paint" became a tree diagram of "in paint", over the screen."""
    from strokes import asked
    return not any(asked(t) for t in ("now draw a tree in Paint", "draw me a tree with apples", "draw a tree on a hill", "draw a flowchart of a build in Paint")) and asked("draw a tree of the cat family") == "the cat family (as a tree)" and asked("draw me a diagram of how DNS works") == "how DNS works"
def shapes_on_paper():
    """What is pasted into Paint: round circles, black ink for white, and clear wherever nothing is drawn."""
    import io, scene, strokes, numpy as np
    from PIL import Image
    wide, high = 1200, 800
    shapes = strokes.Strokes.even([dict(k="ellipse", x=300, y=300, w=400, h=400, tone="red", fill=False), dict(k="line", **{"from": [0, 950], "to": [1000, 950]})], wide, high)
    ink = scene.Scene(dict(screen=(0, 0, wide, high)), 1.0, dict(screen=(1000, 1000))); im = np.asarray(Image.open(io.BytesIO(strokes.painted(ink.place(shapes), (wide, high)))).convert("RGBA")).astype(int)
    red = (im[..., 3] > 128) & (im[..., 0] - im[..., 2] > 90); black = (im[..., 3] > 128) & (im[..., :3].max(2) < 90); ys, xs = np.nonzero(red)
    return abs(np.ptp(xs) - np.ptp(ys)) < 12 and abs(xs.mean() - 600) < 20 and abs(ys.mean() - 400) < 20 and black.sum() > 1000 and (im[..., 3] == 0).mean() > .9
def undo_goes_where_the_drawing_is():
    import undo
    there = dict(do="drag", act="undo", mine=True)
    return undo.inverse({"do": "draw", "picture": "a cat", "in": "Paint"}) == there == undo.inverse(dict(do="sketch", picture="a cat")) and undo.inverse(dict(do="draw", picture="a cat")) == dict(do="draw", undo=True)
def opening_is_not_all_of_it():
    """"Open Paint and draw me a mouse" ended as soon as Paint was up."""
    import words
    return all(map(words.goes_on, ("open Paint and draw me a mouse", "open notepad, then type hello", "start Spotify and then play some jazz", "no wait, type meeting at noon and save it"))) and not any(map(words.goes_on, ("open Paint", "open the drag and drop folder", "open Paint and Notepad", "No, just open the zed folder", "okay, please open Paint", "and then save it", "start Command and Conquer")))
def a_no_tells_what_was_done_already():
    """After a no to Submit it said "Nothing was sent or changed", with the name filled in already."""
    import json, pilot as L
    def ends(*steps, goal="fill in the form and submit it"):
        rows = {1: dict(role="Edit", label="Name", value=""), 2: dict(role="Edit", label="Password", value="", is_password=True), 3: dict(role="Edit", label="City", value=""), 4: dict(role="Button", label="Next"), 9: dict(role="Button", label="Submit")}
        class Win(L.Window):
            def __init__(w): L.Window.__init__(w, None, 1, 7); w.app, w.title, w.rows, w.text, w.snapshot = "x.exe", "Form", rows, "Form", "s"
            def read(w): return w
            def describe(w): return json.dumps(rows)
        class Brain:
            long, name, slow = 10 ** 9, "b", False
            def drop(b): return True
            def ask(b, text, on_text=None, picture=None): [on_text(json.dumps(x) + "\n") for x in (*steps, dict(do="click", id=9))]; return dict(final="", text="")
        def press(*a, element_token="", value=None, **k):
            if value is not None: rows[int(element_token[2:])]["value"] = value
            elif element_token: rows[4]["enabled"] = True       # a press that nothing comes of would hold up the next one
            return dict(ok=True, ms=1, data={}, image=None, text="")
        one = L.TerpPilot(Fake(call=press), Brain(), lambda *a: False); one.touch = lambda *a, **k: None; one.reflex = lambda *a, **k: None; one.pointed = lambda g: ""; one.risk = lambda step, w: "Submit: x" if step.get("id") == 9 else None
        return one.run(goal, Win(), 4, Fake(describe=lambda w: "", current=lambda: None), [])["say"]
    put = lambda i, v: dict(do="set", id=i, value=v)
    none, one, two, more = ends(), ends(put(1, "Sam")), ends(put(1, "Sma"), put(1, "Sam"), put(2, "hunter2"), put(3, "Leeds")), ends(put(1, "Sam"), dict(do="click", id=4))
    return (none == "I did not do it: Submit. Nothing was sent or changed." and one == 'I did not do it: Submit. Nothing was sent, but I had already filled in Name: "Sam".'
            and "changed" not in two and 'Name: "Sam", Password and City: "Leeds"' in two and "Sma" not in two and "hunter2" not in two and "Nothing was sent" not in more and 'Name: "Sam"' in more and "1 other step" in more)
def no_guessing_in_a_menu():
    """"Save it" pressed File, and then a number made up before the menu was open. That was the window's System button, and it said "saved"."""
    import pilot as L
    rows = {1: dict(role="MenuItem", label="File"), 3: dict(role="MenuItem", label="System"), 4: dict(role="Button", label="Go")}; pressed = []
    class Win(L.Window):
        def __init__(w): L.Window.__init__(w, None, 1, 1); w.rows, w.snapshot = rows, "s"
        def read(w): return w
        def describe(w): return ""
    one, win = L.TerpPilot(Fake(call=lambda *a, **k: (pressed.append(k["element_token"]), dict(ok=True, ms=1, text=""))[1]), None, lambda *a: True), Win(); one.emit = lambda *a, **k: None; one.touch = lambda *a, **k: None; one.risk = lambda *a: None
    one.act(dict(do="click", id=1), win)
    try: one.act(dict(do="click", id=3), win); return False
    except L.Stop: pass
    one.unfolded = ""; one.act(dict(do="click", id=3), win); one.unfolded = ""; one.act(dict(do="click", id=4), win); return pressed == ["s:1", "s:3", "s:4"] and one.unfolded == ""
def stop():
    s = fresh(); t, out = asked(s); s.active = "job"; hear(s, "Stop!"); hand(s, "Stop!"); t.join(2); return out == [False] and s.terppilot.halted and s.epoch == 2 and s.jobs.empty()
def stop_when_idle():
    s = fresh(); hear(s, "Stop."); return not s.terppilot.halted

def freezes():
    s = fresh(); s.active = "job"; s.terppilot.clear.set(); s.on_voice("heard", dict(text="Stop", final=False)); frozen = not s.terppilot.clear.is_set()
    s.on_voice("heard", dict(text="Stop the music", final=False)); return frozen and s.terppilot.clear.is_set() and not s.terppilot.halted
def frozen_then_stopped():
    s = fresh(); s.active = "job"; s.on_voice("heard", dict(text="Stop", final=False)); time.sleep(.6); return s.terppilot.halted and s.terppilot.clear.is_set()

def terminal_needs_a_yes():
    import native; from pilot import TerpPilot
    real, native.kind = native.kind, lambda window_id: window_id        # the fake windows below carry their class as their id
    win = lambda app, kind, label: Fake(app=app, at=dict(pid=1, window_id=kind), rows={1: dict(role="Edit", label=label)})
    typing, key = dict(do="set", id=1, value="dir"), dict(do="key", keys="ctrl+v")
    held = {name: [bool(TerpPilot.risk(Fake(guest=None), s, w)) for s in (typing, key)] for name, w in dict(
        tab=win("WindowsTerminal.exe", "CASCADIA_HOSTING_WINDOW_CLASS", ""), console=win("pwsh.exe", "ConsoleWindowClass", ""),
        editor=win("Code.exe", "Chrome_WidgetWin_1", "Terminal 1, pwsh"), notes=win("Notepad.exe", "Notepad", "Text editor"),
        form=win("pwsh.exe", "WindowsForms10.Window.8.app.0.1", "Quantity")).items()}
    native.kind = real
    return held == dict(tab=[True, True], console=[True, True], editor=[True, False], notes=[False, False], form=[False, False])

def watched(): s = fresh(); threading.Thread(target=s.watch_orders, daemon=True).start(); return s
def quiet_now(s): s.ear = time.perf_counter()
def missed_request_still_runs():        # silence: the microphone went quiet and nobody did anything
    s = watched(); part(s, "Set a timer for ten minutes"); quiet_now(s); time.sleep(2.4); hear(s, "Set a timer for ten minutes."); hand(s, "Set a timer for ten minutes"); time.sleep(1.5); return s.jobs.qsize() == 1 and s.jobs.get()[1] == "Set a timer for ten minutes"
def answered_instead_of_passed_on():
    s = watched(); part(s, "Remember that my dog is called Rex"); s.on_voice("said", dict(text="Got it", final=False)); time.sleep(1); return s.jobs.qsize() == 1
def odd_spacing_loses_no_words():       # "Biscuit ." came back from the service with a space before the dot, and "Remember" was dropped
    import words
    s = watched(); hear(s, "Remember that my dog is called Biscuit ."); time.sleep(2.6)
    return (s.jobs.qsize() == 1 and s.jobs.get()[1] == "Remember that my dog is called Biscuit." and words.tail("the number\u2014nothing else", 2) == "number\u2014nothing else"
            and words.tail("one two three", 2) == "two three" and words.tail("one", 0) == "" and words.tail("one two", 9) == "one two")
def still_talking_is_left_alone():      # the text comes in bursts, so a gap in it is not a pause
    s = watched(); part(s, "Post this for me"); time.sleep(3); early = s.jobs.qsize(); part(s, "Post this for me: good morning"); hand(s, "Post this for me: good morning"); quiet_now(s); hear(s, "Post this for me: good morning."); time.sleep(2.5); return early == 0 and s.jobs.qsize() == 1
def passed_on_in_time_runs_once():
    s = watched(); part(s, "Turn the volume down to thirty"); quiet_now(s); time.sleep(1); hand(s, "Turn the volume down to thirty."); hear(s, "Turn the volume down to thirty."); time.sleep(2.5); return s.jobs.qsize() == 1
def order_after_a_remark():
    s = watched(); hear(s, "Just say the number. Write that down for whoever builds you."); time.sleep(1.6); return s.jobs.qsize() == 1 and s.jobs.get()[1].startswith("Just say the number.")
def chat_is_left_alone():
    s = watched(); [hear(s, x) for x in ("Remember when we went to Miami?", "I like to play guitar.", "What do you think about text messages?", "Play devil's advocate for me.")]; quiet_now(s); time.sleep(2.5); return s.jobs.empty()
def yes_to_another_question():      # the voice asked something of its own; a yes to that must not count, and ours is asked again
    s = watched(); t, out = asked(s); s.on_voice("said", dict(text="Where would you like me to delete it from?", final=False)); hear(s, "Yes, do it."); time.sleep(3.3)
    open_ = not out and len(s.told) == 2; says(s, "Delete order, standing mat. Should I?"); hear(s, "Yes."); t.join(2); return open_ and out == [True]
def right_question():
    import words
    yes = [("It's ready on Home in Chirp. Should I post it?", 'Post: "good morning"'), ("I found a match: Priya Nair, three standing mats. Should I delete that order", "Delete order Priya Nair - Standing mat x3 [Low]"),
           ("Delete the standing mat?", "Delete order Standing mat"), ("Should I send Sam that you'll be late?", 'Send "I will be late" in Message @Sam'), ("And should I post it exactly as written?", 'Post: "gm"'),
           ("It's all typed in. Should I go ahead?", 'Post: "gm"'), ("Should I press enter in the terminal?", "Press enter")]
    no = [("Where would you like me to post it?", 'Post: "good morning"'), ("On Hacker News, should I submit it as an Ask HN text post, or did you mean something else?", 'Post: "good morning"'),
          ("Which app should I post it in?", 'Post: "gm"'), ("Want me to play some music?", 'Post: "gm"'), ("Posting now.", 'Post: "gm"'), ("Should I check the weather?", "Delete order Standing mat")]
    bad = [x for x in yes if not words.puts(*x)] + [x for x in no if words.puts(*x)]; [print("   ", x) for x in bad]; return not bad
def late_goodbye_spares_the_next_call():        # End, then Start at once: closing takes half a second and must not reach the new call
    s = fresh(); s.desktop = Fake(eager=True); s.door, s.call, order = threading.Lock(), 1, []
    s.voice.hang_up = lambda: (order.append("closing"), time.sleep(.4), order.append("closed")); s.log = lambda *a, **k: None; s.stop = lambda quiet=False: None
    s.open = lambda sdp, voice: (order.append("open"), setattr(s, "state", "live"))
    threading.Thread(target=s.end, args=("", 1)).start(); time.sleep(.05); s.call = 2; s.start("", None); s.end("", 1)
    return order == ["closing", "closed", "open"] and s.state == "live" and s.voice.hang_up is not None
def deaf_call_starts_over():
    s = watched(); s.loud = 1.2; s.ear = time.perf_counter() - 6; time.sleep(.4); once_ = sum(m["t"] == "again" for m in s.pushed) == 1; s2 = watched(); hear(s2, "Hello."); s2.loud = 1.2; s2.ear = time.perf_counter() - 6; time.sleep(.3); return once_ and not any(m["t"] == "again" for m in s2.pushed)
def pressed(before, now, yes=False):
    """A page whose button changed between the brain's look and the press. Returns what was pressed and what was asked."""
    from pilot import TerpPilot, Stop
    did, asked_ = [], []
    class Page:
        blind, app, at = False, "Chrome", dict(pid=0, window_id=0)
        def __init__(p): p.rows = {7: dict(role="Button", label=before)}
        def read(p): p.rows = {} if now is None else {7: dict(role="Button", label=now)}; return p
        def tap(p): pass
        def awake(p, row): return True
        def signature(p, step): return str(p.rows)
        def click(p, row): did.append(row["label"])
    one = TerpPilot(None, None, lambda what, chosen: asked_.append(what) or yes); one.steps, one.waited, one.served, page = [], 0, 0, Page()
    try: one.act(dict(do="click", id=7), page)
    except (Stop, PermissionError): pass
    return did, asked_
def button_that_changed_is_left_alone():
    return (pressed("Save draft", "Publish") == ([], []) and pressed("Next", None) == ([], []) and pressed("Like 12", "Like 13") == (["Like 13"], [])
            and pressed("Publish", "Publish") == ([], ["Publish"]) and pressed("Publish", "Publish", True) == (["Publish"], ["Publish"]))
def quickly(popup=False, said="go to home", rename=None, move=None, switch=False, halt=False, freeze=False, gone=False):
    """A quick command while something changes between the look and the press. Gives where it pressed and what came of it."""
    import pilot as L
    class El: CurrentName = "Home"
    did, el = [], El()
    class Page:
        blind, app, url, title, snapshot = False, "Chrome", "https://x.com/post", "Post / X", True
        def __init__(p): p.at, p.spot, p.tabs = dict(pid=0, window_id=0), (10, 10), [dict(id=1, label="Post / X", selected=True, role="TabItem"), dict(id=2, label="News", selected=False, role="TabItem")]; p.body = p.list()
        def list(p): return [dict(id=7, role="Hyperlink", label="Home", value="/home", web=True, enabled=True, selected=None, el=el)]
        @property
        def rows(p): return {r["id"]: r for r in p.body}
        def covered(p, row, x, y): return popup
        def read(p):
            if rename: el.CurrentName = rename      # right after the look
            if move: p.spot = move
            if halt: one.halted = True
            if freeze: one.clear.clear(); threading.Timer(.2, lambda: (setattr(p, "spot", (50, 60)), one.clear.set())).start()
            if switch: p.next = [dict(t, selected=not t["selected"]) for t in p.tabs]
            return p
        steady = read
        def glance(p): p.tabs = getattr(p, "next", p.tabs); return p
        def filled(p): return p.body
        def point(p, r):
            if gone: raise L.Stop("no longer there")
            return p.spot
        def tap(p, x, y): did.append((x, y)); p.url = "https://x.com/home"
    one = L.TerpPilot(None, None, lambda *a: False); one.window, one.steps, one.first, one.halted = Page(), [], None, False; one.clear.set()
    r = one.reflex(said, time.perf_counter()); return did, r and r["status"]
def quick_press_lands_on_the_button(): return quickly() == ([(10, 10)], "done")
def quick_press_follows_a_button_that_moved(): return quickly(move=(300, 400)) == ([(300, 400)], "done")
def quick_press_drops_a_button_that_changed(): return quickly(rename="Delete account") == ([], None) and quickly(gone=True) == ([], None)
def quick_press_drops_when_the_tab_changed(): return quickly(switch=True) == ([], None)
def quick_press_obeys_stop(): return quickly(halt=True) == ([], "stopped") and quickly(freeze=True) == ([(50, 60)], "done")
def quick_press_drops_when_something_lies_over_it(): return quickly(popup=True) == ([], None)
def end_of_a_done_request_is_no_request():
    s = fresh(); part(s, "Open up YouTube"); hand(s, "Open up YouTube"); part(s, "Open up YouTube from Chrome"); hand(s, "Open up YouTube from Chrome"); one = s.jobs.qsize()
    t = fresh(); part(t, "Open Discord"); hand(t, "Open Discord"); part(t, "Open Discord on the left screen"); hand(t, "Open Discord on the left screen"); return one == 1 and t.jobs.qsize() == 2
def complaint_is_written_down():
    import tempfile; from pathlib import Path
    s = fresh(); s.data, s.outcome, s.log = Path(tempfile.mkdtemp(dir=SCRATCH)), (time.time(), "Go to home", "X is open in a new tab.", 5400), lambda *a, **k: None; s.voice.know = lambda t: None
    hear(s, "That was wrong. You should have just clicked the home button."); f = s.data / "feedback.md"; text = f.read_text("utf-8") if f.exists() else ""
    import shutil; shutil.rmtree(s.data); return "should have just clicked" in text and "Go to home" in text and "new tab" in text and text.count("\n") == 1
def tried(result, slow=0.0):
    """A call with a worker whose quick commands come out as told. Gives what ran and what the voice was left with."""
    s = watched(); ran = []; s.desktop = Fake(current=lambda: None); s.goals, s.thinker = 0, None; s.terppilot.sent = 0
    s.terppilot.run = lambda goal, w, n, d, talk, quick=False, second=None: (time.sleep(slow), ran.append((goal, quick)), (setattr(s, "outcome", None), dict(status="done", say="Done.", quick=True, steps=[1], calls=0, first_action_ms=1))[1] if result or not quick else None)[2]
    s.done_quietly = lambda goal, said: None; threading.Thread(target=s.work, daemon=True).start(); return s, ran
def speaks(s, text): part(s, text); s.ear = time.perf_counter()
def short_command_runs_before_the_voice_passes_it_on():
    s, ran = tried(True); speaks(s, "Go to home"); time.sleep(.5); early_ = ran == [("Go to home", True)]; hand(s, "Go to home"); hear(s, "Go to home"); time.sleep(.4); return early_ and len(ran) == 1
def passed_on_while_it_is_being_tried():
    s, ran = tried(True, .4); speaks(s, "Go to home"); time.sleep(.3); hand(s, "Go to home"); time.sleep(.9); return ran == [("Go to home", True)]
def not_for_here_goes_the_usual_way():
    s, ran = tried(False, .3); speaks(s, "Open the sales report"); time.sleep(.25); hand(s, "Open the sales report"); time.sleep(1.2); return ran == [("Open the sales report", True), ("Open the sales report", False)]
def same_short_command_twice():
    s, ran = tried(True); hear(s, "Go back."); s.ear = time.perf_counter(); time.sleep(.4); hear(s, "Go back."); s.ear = time.perf_counter(); time.sleep(.4); return len(ran) == 2
def he_was_not_done_yet():
    s, ran = tried(True); part(s, "Go to"); s.ear = time.perf_counter(); time.sleep(.3); part(s, "Go to home and post good morning"); s.ear = time.perf_counter(); time.sleep(.3); return ran == []
def short_command_and_then_some():
    s, ran = tried(True); speaks(s, "Go to home"); time.sleep(.4); part(s, "Go to home and then post good morning"); hand(s, "Go to home and then post good morning"); time.sleep(.4); return [g for g, _ in ran] == ["Go to home", "and then post good morning"]
def here(s, text, gap=2.0):
    now = time.perf_counter(); s.here(text, now - .5 if gap >= 2 else s.piece[1] + gap, now)
def heard_here_first():                 # done from this PC's ears; the service's words and the voice's request come a second later and change nothing
    s, ran = tried(True); here(s, "Go to home."); time.sleep(.2); first_ = ran == [("Go to home.", True)]
    part(s, "Go"); part(s, "Go to Home"); hand(s, "Go to Home"); hear(s, "Go to Home"); s.ear = time.perf_counter(); time.sleep(.5); return first_ and len(ran) == 1 and not s.unsaid()
def heard_here_and_a_bit_differently():
    s, ran = tried(True); here(s, "Go to the homepage."); time.sleep(.2); hear(s, "Go to the home page"); hand(s, "Go to the home page"); s.ear = time.perf_counter(); time.sleep(.5); return len(ran) == 1 and not s.unsaid()
def heard_here_and_then_some():
    s, ran = tried(True); here(s, "Go to home."); time.sleep(.2); part(s, "Go to home"); part(s, "Go to home and then post good morning"); hand(s, "Go to home and then post good morning"); time.sleep(.4)
    return [g for g, _ in ran] == ["Go to home.", "and then post good morning"]
def heard_here_twice():
    s, ran = tried(True); here(s, "Go back."); time.sleep(.2); hear(s, "Go back."); hand(s, "Go back."); here(s, "Go back."); time.sleep(.2); hear(s, "Go back."); hand(s, "Go back."); time.sleep(.3); return len(ran) == 2
def heard_here_in_the_middle_of_a_sentence():
    s, ran = tried(True); here(s, "I think we should"); here(s, "go back", .4); time.sleep(.2); return ran == []
def heard_here_behind_a_longer_request():       # "Add a lamp." is still on its way through the voice, so "go home" may not overtake it
    s, ran = tried(True); here(s, "Add an order for a lamp."); here(s, "Go home."); time.sleep(.2); return ran == []
def heard_here_but_not_for_here():
    s, ran = tried(False); here(s, "Open the sales report."); time.sleep(.2); hear(s, "Open the sales report."); hand(s, "Open the sales report."); time.sleep(.3); return ran == [("Open the sales report.", True), ("Open the sales report.", False)]
def heard_here_while_the_voice_talks():
    s, ran = tried(True); s.playing = time.perf_counter(); says(s, "If you want, I can go back."); here(s, "Go back."); time.sleep(.2); echo = ran == []
    says(s, "The Twitter tab is open."); here(s, "Go to home."); time.sleep(.2); return echo and len(ran) == 1
def reacting_to_an_event_never_waits():     # the answer to a message comes in on the thread that reads events, so that one may not wait for it
    import io, json as j; from voice import Voice
    v = Voice.__new__(Voice); sent, v.lock, v.n, v.waiting, v.thread, v.live, v.turn, v.stopped_turns, v.answers = [], threading.RLock(), 0, {}, "t", True, dict(user="", assistant=""), 0, queue.Queue()
    v.p = Fake(stdin=Fake(write=sent.append, flush=lambda: None), stdout=[j.dumps(dict(method="thread/realtime/transcript/done", params=dict(threadId="t", role="user", text="That was wrong."))).encode()])
    v.on_event = lambda kind, data: kind == "heard" and (v.know("written down"), v.say("Sorry."))
    a = time.perf_counter(); t = threading.Thread(target=v.listen, args=(v.p,), daemon=True); t.start(); t.join(3); return len(sent) == 2 and time.perf_counter() - a < 1
def long_order_starts_before_the_voice_passes_it_on():
    s, ran = tried(True); here(s, "Add an order for Ada Lovelace, two brass gears."); time.sleep(.25); early_ = ran == []; time.sleep(.4); done = ran == [("Add an order for Ada Lovelace, two brass gears.", False)]
    text = "Add an order for Ada Lovelace to brass gears"; part(s, text); hand(s, text); hear(s, text); s.ear = time.perf_counter(); time.sleep(.6); return early_ and done and len(ran) == 1 and not s.unsaid()
def two_spellings_of_a_number():
    s, ran = tried(True); part(s, "Set a timer for eight"); here(s, "Set a timer for 8 seconds for the pasta."); time.sleep(.65); text = "Set a timer for eight seconds for the pasta"; hear(s, text); hand(s, text); s.ear = time.perf_counter(); time.sleep(.5)
    return ran == [("Set a timer for 8 seconds for the pasta.", False)] and not s.unsaid()
def long_order_waits_while_he_goes_on():
    s, ran = tried(True); here(s, "Add an order for Ada Lovelace"); s.ears.talking = True; time.sleep(.6); held = ran == []; s.ears.talking = False; here(s, "two brass gears", .4); time.sleep(.7)
    return held and ran == [("Add an order for Ada Lovelace two brass gears", False)]
def voice_was_faster_with_a_long_order():
    s, ran = tried(True); here(s, "Add an order for Ada"); text = "Add an order for Ada"; part(s, text); hand(s, text); time.sleep(.8); return len(ran) == 1
def remark_after_the_deed():
    s, ran = tried(True); here(s, "Go to Hacker News."); time.sleep(.2); hear(s, "Go to Hacker News. There is already a tab open."); hand(s, "already a tab open."); time.sleep(.3); one = len(ran) == 1
    hear(s, "What's the top story?"); hand(s, "What's the top story?"); time.sleep(.3); return one and len(ran) == 2
def complaint_is_not_a_request():
    import words
    s = fresh(); s.complaint = lambda t: None; hear(s, "That was wrong. You should have just clicked the home button."); hand(s, "You should have just clicked the home button."); nothing = s.jobs.empty()
    hear(s, "That was wrong, go back"); hand(s, "That was wrong, go back"); return nothing and s.jobs.qsize() == 1 and not words.only_complaint("That's not what I asked for. Open Discord")
def heard_here_stops_at_once():
    s = fresh(); s.active = "job"; here(s, "Stop."); idle = fresh(); here(idle, "Stop."); return s.terppilot.halted and not idle.terppilot.halted
def heard_here_is_no_yes():             # approvals wait for the voice service's words, after the question was heard
    s = fresh(); t, out = asked(s); says(s, "Delete the standing mat order?"); here(s, "Yes, do it."); time.sleep(.1); open_ = not out; s.answer(False, "test"); t.join(2); return open_ and out == [False]
# ---- his call of 2026-12-22 ----
def heard_twice_but_said_once():        # the voice service's words were faster, then this PC's ears came with "volume but 30"
    s, ran = tried(True); speaks(s, "Um, can you turn the volume to 30"); time.sleep(.5); first_ = len(ran) == 1; now = time.perf_counter(); s.here("Can you turn the volume but 30?", now - 2, now - .9); time.sleep(.8)
    hand(s, "Um, can you turn the volume to 30"); hear(s, "Um, can you turn the volume to 30"); time.sleep(.3); here(s, "Go to home."); time.sleep(.2); return first_ and [g for g, _ in ran][1:] == ["Go to home."]
def chatter_in_front():
    s, ran = tried(True); here(s, "Thank you. Can you close the calculator for me?"); time.sleep(.2); return ran == [("Thank you. Can you close the calculator for me?", True)]
def chatter_before_it_as_a_phrase_of_its_own():         # the voice service already has the beginning of the order, behind words that ask for nothing
    s, ran = tried(True); s.terppilot.roll.on = True; here(s, "Stop."); part(s, "Stop . Gotcha . We are going to fix that"); here(s, "Gotcha."); here(s, "We are going to fix that."); s.piece = ("", 0.0); part(s, "Stop . Gotcha . We are going to fix that. Close the Wiki")       # two seconds between them
    here(s, "Close the Wikipedia tab."); time.sleep(.2); one = [g for g, _ in ran] == ["Close the Wikipedia tab."]; text = "Stop . Gotcha . We are going to fix that. Close the Wikipedia tab"; part(s, text); hand(s, text); hear(s, text); s.ear = time.perf_counter(); time.sleep(.5)
    here(s, "Go to home."); time.sleep(.2); text = "Go to home"; hear(s, text); hand(s, text); time.sleep(.3); return one and [g for g, _ in ran][1:] == ["Go to home."] and not s.unsaid()
def second_hearing(late=0.0, second="Open the calculator and then tell me what 47 times 12 is", first="Open the calculator and then tell me what 40 sounds 12 is."):
    s = fresh(); here(s, first); s.whole(first, s.piece[1], s.epoch); threading.Timer(late, lambda: part(s, second)).start(); a = time.perf_counter(); r = s.second(first); return r, time.perf_counter() - a
def misheard_words_are_put_right():
    r, took = second_hearing(); late, _ = second_hearing(.3); never, waited = second_hearing(2); same, _ = second_hearing(second="Open the calculator and then tell me what 40 sounds twelve is")
    return r == late == "Open the calculator and then tell me what 47 times 12 is" and took < .1 and never is None and waited < .7 and same is None
def half_a_sentence_corrects_nothing():
    for theirs in ("Actually, make it", "Actually"):
        if second_hearing(first="Actually. Make it 6.", second=theirs)[0] is not None: return False
    return True
def brain_starts_over_with_the_right_words():
    """The first plan was made from misheard words. None of its steps may run."""
    import json as j, pilot as L
    asked_, did = [], []
    class Brain:
        def ask(b, prompt, feed): asked_.append(prompt); feed(j.dumps(dict(do="pc", act="volume", to=48 if len(asked_) == 1 else 56)) + "\n" + j.dumps(dict(do="answer", say="480." if len(asked_) == 1 else "564.")) + "\n"); return {}
    one = L.TerpPilot(None, Brain(), lambda *a: False); one.services = dict(pc=lambda step, w: did.append(step["to"])); desk = Fake(describe=lambda w: "", has=lambda n: False, running=lambda n: None, elsewhere=lambda *a: None)
    r = one.run("what is 40 sounds 12", None, 5, desk, second=lambda: "what is 47 times 12"); return r["say"] == "564." and did == [56] and len(asked_) == 2 and "47 times 12" in asked_[1]
def misheard_search_is_done_again():
    """It searches at once for what this PC heard, and again when the voice service heard another word. Nothing twice when both heard the same."""
    import pilot as L
    def ran(first, other):
        did, one = [], L.TerpPilot(None, None, lambda *a: False); one.reflex = lambda piece, start, desk: did.append(piece) or dict(status="done", say="Done.", quick=True)
        one.run(first, None, 5, Fake(), second=lambda: other); return did
    return (ran("Can you search for loafy hip hop?", "Can you search for lofi hip hop ?") == ["Can you search for loafy hip hop?", "Can you search for lofi hip hop ?"] and ran("search for lofi", None) == ["search for lofi"]
            and ran("Search for loafy and play the first one", "Search for lofi and play the first one") == ["Search for loafy", "Search for lofi", "play the first one"])
def scrolling_ends_when_told():
    for text in ("Stop.", "Okay, that's good."):
        s, ran = tried(True); s.terppilot.roll.on = True; here(s, "What a nice day."); still = s.terppilot.roll.on; here(s, text); off = not s.terppilot.roll.on; hear(s, text); hand(s, text); s.ear = time.perf_counter(); time.sleep(.4)
        if not (still and off and not ran): return False
    t = fresh(); t.terppilot.roll.on = True; hear(t, "Stop."); u = fresh(); u.terppilot.roll.on = True; u.finish = None; u.stop(); return not t.terppilot.roll.on and not u.terppilot.roll.on     # also from the voice service's words alone, and with the button
def missed_answer_is_not_a_request():
    s = watched(); t, out = asked(s); says(s, "Delete the standing mat order?"); hear(s, "Delete it."); time.sleep(1.8); t.join(2); return out == [True] and s.jobs.empty()

class Page:
    def __init__(self): self.at, self.text = dict(window_id=1), ""
    tap = None
    def read(self): return self
    def cursor(self): return dict(id=1, role="Edit")
    def lines(self, box): return True
    def write(self, text, lines): self.text += text
    def key(self, k): self.text = self.text[:-1] if k == "backspace" else self.text
def moded(risk=None):
    s, ran = tried(True); s.desktop = Fake(current=lambda p=Page(): p); s.terppilot.risk = lambda step, w: risk; return s, ran, s.desktop.current()
def on_hold_nothing_is_a_request():
    s, ran, _ = moded(); here(s, "Hold on one sec, somebody's at the door."); held = s.mode == "hold"
    for t in ("Yeah, open the garage and close the window.", "Go back."): here(s, t); hear(s, t); hand(s, t)
    time.sleep(.3); quiet = not ran and s.jobs.empty(); here(s, "Alright I'm back."); hear(s, "Alright I'm back"); here(s, "Go to home."); time.sleep(.3)
    return held and quiet and s.mode == "" and [g for g, _ in ran] == ["Go to home."]
def hold_on_while_it_works_is_no_hold():
    s, ran, _ = moded(); s.active = "job"; here(s, "Hold on."); return s.mode == ""
def quiet_still_works_and_shows():
    s, ran, _ = moded(); here(s, "Be quiet but keep doing what I say, I'm on a call."); was = s.mode; s.tell("Max won."); here(s, "Go to home."); time.sleep(.3)
    shown = any(m.get("t") == "saying" and m["text"] == "Max won." for m in s.pushed); here(s, "You can talk again."); return was == "hush" and shown and not s.told and [g for g, _ in ran] == ["Go to home."] and s.mode == ""
def yes_counts_while_quiet():
    s, ran, _ = moded(); here(s, "Quiet mode."); t, out = asked(s); hear(s, "Yes."); t.join(2); return out == [True]
def dictation_types_and_ends():
    s, ran, page = moded(); here(s, "Just type everything I say till I say done.")
    for t in ("Delete the old one.", "Um, new line, open YouTube tomorrow.", "Send it to Sam.", "Scratch that."): here(s, t); hear(s, t); hand(s, t)
    here(s, "Done."); hear(s, "Done."); time.sleep(.2); return page.text == "Delete the old one.\nopen YouTube tomorrow." and s.mode == "" and not ran and s.jobs.empty()
def no_dictation_into_a_terminal():
    s, ran, page = moded("Type in the terminal"); here(s, "Start dictating."); return s.mode == "" and page.text == ""

def advice_goes_to_the_thinker():       # the live voice likes to answer these itself; on 2026-12-22 it did so four times out of four
    s, ran = tried(True); s.voice.kind, facts = "chatgpt", []; s.voice.know = facts.append
    here(s, "I never have time to edit my videos."); here(s, "Should I hire an editor?", 1.0); time.sleep(.5); early = not ran and len(facts) == 1; here(s, "or build an AI pipeline first.", 1.0); time.sleep(1.6)
    small = tried(True)[0]; small.voice.kind, other = "chatgpt", []; small.voice.know = other.append; here(small, "How is it going with you today?")
    return early and len(facts) == 1 and [g for g, _ in ran] == ["I never have time to edit my videos. Should I hire an editor? or build an AI pipeline first."] and not other
def a_fact_for_the_voice_never_waits():     # it once waited for an answer that only the thread it held up could read: 25 s of nothing
    import voice; v = voice.Voice(lambda *a: None); sent = []; v.live, v.thread, v.p, v.send = True, "t", 1, sent.append
    a = time.perf_counter(); v.know("a fact"); quick = time.perf_counter() - a < .1 and len(sent) == 1
    def closed(m): raise OSError("closed")
    v.send = closed; v.know("another"); return quick

def two_things():        # the first of the two was taken for chatter, and only the second was done
    s, ran = tried(True); here(s, "Two things. One, go mute the radio."); here(s, "And then open my notes.", .4); time.sleep(.9)
    return [g for g, _ in ran] == ["Two things. One, go mute the radio. And then open my notes."]
def the_rest_is_still_to_come():        # "search in the search box for some..." searched for "box for some"
    s, ran = tried(True); here(s, "Can you search in the search box for some..."); time.sleep(.8); return not ran and s.jobs.empty()
def press_is_an_order():        # the voice only talked about it, and nobody pressed anything
    s = fresh(); hear(s, "Press the archive tab instead"); s.closed = s.wrote = time.perf_counter() - 2; return s.overdue() == "Press the archive tab instead"
def thinks_then_draws():        # "look at this picture and draw me a diagram of it": the thinker answered that it cannot draw
    s, drew = fresh(), []; s.host.addons = {"draw": 1}; s.terppilot.window = None; s.terppilot.serve = lambda step, w: drew.append(step)
    r = s.drawn("Look at this photo closely and sketch me a diagram of it", dict(status="answer", say="Four bosses, a thousand teams."))
    plain = s.drawn("Is this diagram right?", dict(status="answer", say="Yes."))
    return r["status"] == "done" and "Four bosses" in drew[0]["diagram"] and len(drew) == 1 and plain["say"] == "Yes."
def said_like_news_but_meant_as_a_change():       # "Priya actually wants five of those" is no command by its words, and the live voice then only chatted about it
    s, ran = tried(True); here(s, "Priya actually wants five of those mats."); time.sleep(.9)
    t, other = tried(True); here(t, "My mom wants a new phone."); here(t, "I want five minutes of quiet."); time.sleep(.9)
    return [g for g, _ in ran] == ["Priya actually wants five of those mats."] and not other
def half_a_second_version_replaces_nothing():       # "No wait. Make that 4." once became "three no wait make that"
    clean = words.clean; said = clean("No wait. Make that 4.")
    return (words.caught_up(said, clean("three no wait make that")) == (["no", "wait", "make", "that"], False) and words.caught_up(said, clean("three no wait make that four")) == (["no", "wait", "make", "that", "four"], True)
            and words.caught_up(clean("actually make it 6"), clean("actually make it"))[1] is False and words.caught_up(clean("what is 40 sounds 12"), clean("what is 47 times 12"))[1])

def gate(row, step=None, cursor=None, typed=""):
    """What he would be asked before this step on a web page, or nothing."""
    import native, pilot as L
    class Win(L.Window):
        def __init__(w): L.Window.__init__(w, None, 1, 1); w.rows, w.app = {row["id"]: row}, "Chrome"
        def tap(w): pass
        def read(w): return w
        def cursor(w): return cursor
        def value_of(w, r): return typed
    real, native.kind = native.kind, lambda h: "Chrome_WidgetWin_1"
    try: return L.TerpPilot(None, None, None).risk(step or dict(do="click", id=row["id"]), Win())
    finally: native.kind = real
def buying_is_always_asked():
    """"Place order" was held, and "Place your order", which is what Amazon's button says, was pressed without a word."""
    b = lambda name, role="Button": gate(dict(id=1, role=role, label=name))
    return (all(map(b, ("Place your order", "Place order", "Order now", "Complete order", "Complete your booking", "Place bid", "Start free trial", "Start your free trial", "Cancel subscription", "Close account")))
            and b("Place your order", "Hyperlink") and gate(dict(id=1, role="Button", label="x"), dict(do="point", target="the Place your order button"))
            and not any(map(b, ("Your orders", "Track order", "Order history", "Add to cart", "Start", "Cancel", "Close", "Complete", "Sort order", "Finish", "Trial balance", "Plan a trip"))))

def keys_are_asked_about_however_they_are_written():
    """"ctrl+enter" was held, "ctrl + enter" was sent. And space on a Delete button is a press like any other."""
    box, button, plain = dict(id=5, role="Edit", label="Message"), dict(id=6, role="Button", label="Delete account"), dict(id=7, role="Button", label="Next")
    key = lambda k, row: gate(row, dict(do="key", keys=k), row, "hello")
    return (all(key(k, box) for k in ("ctrl+enter", "ctrl + enter", "Enter ", " enter", "back space", "alt + F4")) and key("space", button) == key("enter", button) == "Delete account"
            and not any((key("space", box), key("space", plain), key("ctrl + c", box), key("tab", button), gate(box, dict(do="key", keys="space")))))

def a_button_without_a_name_is_asked_about_too():
    """The planner reads '[6] button "" (called "send-button")', and pressed it; the question only looked at the empty name."""
    b = lambda hint, name="": gate(dict(id=1, role="Button", label=name, hint=hint))
    return b("send-button") and b("sendButton") and b("btn_delete_all") and b("DELETE") and not b("menu-toggle") and not b("sender-photo") and not b("") and not b("send-button", "Cancel")

def nothing_leaves_in_an_address():
    """Text on a page can ask for an address with his secrets in it. As "?q=..." it was held, as "?..." alone or in place of a name it was not."""
    from pilot import TerpPilot
    out = lambda url: TerpPilot.carries(url, "look up the weather in Leeds")
    return (all(map(out, ("https://a.example/?q=hunter2password99", "https://a.example/?hunter2password99", "https://a.example/?hunter2password99=1", "https://a.example/?q=leeds&hunter2password99", "https://a.example/?ann%40mail.example")))
            and not any(map(out, ("https://www.google.com/search?q=weather+leeds", "https://www.youtube.com/results?search_query=weather+leeds", "https://a.example/?print", "https://a.example/weather/leeds?units=metric&hl=en"))))

def a_double_click_says_yes_once():
    """Two questions were waiting. A double click on Yes answered both, and the second had never been read."""
    s, got = fresh(), {}
    t = [threading.Thread(target=lambda n=n: got.update({n: s.approve(n, "")}), daemon=True) for n in ("Send A", "Delete B")]
    for x in t: x.start(); time.sleep(.3)
    s.answer(True, "click"); time.sleep(.12); s.answer(True, "click"); time.sleep(.3); open_ = "Delete B" not in got and s.pending["what"] == "Delete B"
    s.answer(True, "click"); [x.join(2) for x in t]; return open_ and got == {"Send A": True, "Delete B": True}

def yes_is_for_the_control_it_named():
    """A row came or went before the click, and he was asked about Send while Delete account was pressed."""
    import native, pilot as L
    real, native.kind, pressed, asked_ = native.kind, lambda h: "Notepad", [], []
    class Win(L.Window):
        def __init__(w): L.Window.__init__(w, None, 1, 7); w.app, w.snapshot, w.rows = "x.exe", "old", {5: dict(role="Button", label="Send"), 6: dict(role="Button", label="Delete account")}
        def read(w): w.snapshot, w.rows = "new", {5: dict(role="Button", label="Delete account"), 6: dict(role="Button", label="Send")}; return w      # one row went away meanwhile
        def describe(w): return str(w.rows)
    one = L.TerpPilot(Fake(call=lambda *a, **k: (pressed.append(k["element_token"]), dict(ok=True, ms=1, text=""))[1]), None, lambda what, c: asked_.append(what) or True); one.waited = 0.0
    try: one.act(dict(do="click", id=5), Win())
    except L.Stop: pass
    finally: native.kind = real
    return pressed in ([], ["new:6"])

# ---- clicks on things without a name, found by their picture ----
def picture_click(target="the star next to Sam", rows=(), harmless=True, fits=True, at=(30, 30), yes=True, changes=True, step=None, blind=False, moves=False, says=None):
    """One planned step in a stand-in window. Gives what was clicked, what was asked, and how it ended."""
    import base64, io, json as j, pilot as L
    from PIL import Image, ImageDraw
    from eyes import Eyes
    clicked, asked_, told, n = [], [], [], [0]
    def picture():
        im = Image.new("RGB", (400, 300), "white"); d = ImageDraw.Draw(im); n[0] += 1; d.rectangle((20, 20, 40, 40), fill="black" if clicked and changes else "red" if moves and n[0] % 2 else "grey"); out = io.BytesIO(); im.save(out, "PNG"); return base64.b64encode(out.getvalue()).decode()
    class Win(L.Window):
        def __init__(w): w.at, w.blind, w.url, w.app, w.title, w.eyes = dict(pid=1, window_id=1), blind, "", "x.exe", "Mail", Eyes(pointer=Fake(point=lambda im, t: at, harmless=lambda im, a: harmless, fits=lambda im, a, g: fits, proves=lambda im, a, g: True, called=lambda im, a: "on/off switch")); w.body = []; w.hands = Fake(call=lambda tool, **a: dict(ok=True, text="", image=picture(), data=dict(window_bounds=dict(x=100, y=100)))); w.read()
        def read(w): w.rows = {i: dict(dict(role="Button", label="", enabled=True, id=i, at=(110, 110, 150, 150)), **r) for i, r in enumerate(rows, 1)}; w.text = ""; return w
        def tap(w, x, y): clicked.append((x, y))
        def click(w, r): clicked.append(r["id"])
        def hover(w, x, y): pass
        def covered(w, r, x, y): return False
        def point(w, r): return 130, 130
        def settle(w, *a): return w
        def describe(w): return "Window"
        def signature(w, step): return "same"
        def awake(w, r): return True
    class Brain:
        def ask(b, prompt, feed): told.append(prompt); feed("\n".join(map(j.dumps, says[len(told) - 1])) + "\n" if says and len(told) <= len(says) else j.dumps(step or dict(do="point", target=target)) + "\n" + j.dumps(dict(do="done", say="Did it.") if len(told) < 3 else dict(do="fail", say="No.")) + "\n"); return {}
    one = L.TerpPilot(None, Brain(), lambda what, chosen: asked_.append(what) or yes)
    r = one.run("do it", Win(), 4, Fake(describe=lambda w: "", current=lambda: None, has=lambda n: False, running=lambda n: None, elsewhere=lambda *a: None), []); return clicked, asked_, r, " ".join(told)
def picture_click_goes_where_it_is():
    clicked, asked_, r, _ = picture_click(); return clicked == [(130, 130)] and not asked_ and r["status"] == "done"
def picture_click_asks_when_it_could_do_harm():
    """The planner's words say nothing of it; what is at the spot does. And the other way round."""
    looks, says, unsure = picture_click(harmless=False, yes=False), picture_click("the trash can next to Sam", yes=False), picture_click(harmless=False)
    return all(not c and len(a) == 1 and r["status"] == "declined" for c, a, r, _ in (looks, says)) and len(unsure[0]) == len(unsure[1]) == 1
def picture_click_on_a_listed_control_is_that_control():
    """It says "star", and the control at that spot is called "Delete": its own name decides."""
    named, other = picture_click(rows=[dict(label="Delete")], yes=False), picture_click(rows=[dict(label="Open")])
    return named[:2] == ([], ["Delete"]) and named[2]["status"] == "declined" and other[0] == [1] and not other[1]
def picture_click_never_on_a_password_or_a_disabled_control():
    return picture_click(rows=[dict(role="Edit", is_password=True)])[0] == []
def what_is_found_has_to_fit_what_he_asked():
    """Asked for the settings, it looked for "the small round button", and that was the switch."""
    clicked, asked_, r, told = picture_click("the small round button", fits=False, harmless=False); return not clicked and not asked_ and r["status"] != "done" and "what he asked for" in told
def he_is_asked_about_what_is_really_there():
    return picture_click("the small round button", harmless=False)[1] == ["Click the small round button. It looks like: on/off switch"]
def a_switch_is_not_pressed_back():
    """It turned the lamp on, found no check that held, described the switch in other words and turned it off again."""
    clicked, _, r, told = picture_click(says=[[dict(do="point", target="the switch"), dict(do="done", say="It is on.", expect=["Lamp on"])], [dict(do="point", target="the round switch on the card"), dict(do="done", say="It is on.")]]); return len(clicked) == 1 and "undo it or count twice" in told
def a_change_at_the_spot_is_proof():
    clicked, _, r, _ = picture_click(says=[[dict(do="point", target="the switch"), dict(do="done", say="It is on.", expect=[dict(changed=4)])]]); return len(clicked) == 1 and r["status"] == "done"
def nothing_similar_is_clicked_instead():
    clicked, asked_, r, told = picture_click(at=None); return not clicked and not asked_ and r["status"] in ("fail", "unverified") and "not to be seen" in told
def a_click_without_effect_is_not_repeated_or_claimed():
    clicked, _, r, told = picture_click(changes=False); return len(clicked) == 1 and r["status"] != "done" and "nothing visible changed" in told
def nothing_is_clicked_when_the_window_moved():
    return picture_click(moves=True)[0] == []
def named_click(rows, step, goal="do it", over=None, yes=True, changes=False, says=None, blind_ok=True, thrice=False):
    """The same for a control with a name in a page: one step, and then a check that does not hold."""
    import base64, io, json as j, pilot as L
    from PIL import Image, ImageDraw
    from eyes import Eyes
    clicked, told = [], []
    def picture():
        im = Image.new("RGB", (400, 300), "white"); ImageDraw.Draw(im).rectangle((20, 20, 40, 40), fill="black" if clicked and changes else "grey"); out = io.BytesIO(); im.save(out, "PNG"); return base64.b64encode(out.getvalue()).decode()
    class Win(L.Window):
        def __init__(w): w.at, w.blind, w.url, w.app, w.title, w.eyes = dict(pid=1, window_id=1), False, "", "x.exe", "Shop", Eyes(pointer=Fake(point=lambda im, t: None)); w.body = []; w.hands = Fake(call=lambda tool, **a: dict(ok=True, text="", image=picture(), data=dict(window_bounds=dict(x=100, y=100)))); w.read()
        def read(w): w.rows = {i: dict(dict(role="Button", label="", value="", enabled=True, selected=None, web=True, id=i, at=(110, 110, 150, 150)), **r) for i, r in enumerate(rows, 1)}; w.body = list(w.rows.values()); w.text = ""; [r.update(value=str(len(clicked))) for r in w.body if r["label"] == "Pieces"]; return w
        def tap(w, x, y): clicked.append((x, y))
        def click(w, r): clicked.append(r["id"])
        def point(w, r): return 130, 130
        def over(w, r, x, y): return over
        def covered(w, r, x, y): return over is not None
        def settle(w, *a): return w
        def describe(w): return "Window"
        def signature(w, step): return "same"
        def holds(w, x): return False
    class Brain:
        def ask(b, prompt, feed): told.append(prompt); feed("\n".join(map(j.dumps, says[len(told) - 1] if says and len(told) <= len(says) else [step, dict(do="done", say="Did it.", expect=[dict(changed=1)])])) + "\n"); return {}
    r = L.TerpPilot(None, Brain(), lambda what, chosen: yes).run(goal, Win(), 4, Fake(describe=lambda w: "", current=lambda: None, has=lambda n: False, running=lambda n: None, elsewhere=lambda *a: None), []); return clicked, r, " ".join(told)
def nothing_is_ordered_twice():
    """The page did not say a word after the click, so the planner pressed "Order" again."""
    clicked, r, told = named_click([dict(label="Order")], dict(do="click", id=1)); return clicked == [1] and r["status"] != "done" and "may have worked" in told
def a_change_that_only_shows_in_the_picture_counts():
    clicked, r, _ = named_click([dict(label="Order")], dict(do="click", id=1), changes=True); return clicked == [1] and r["status"] == "done"
def a_click_asked_for_three_times_is_done_three_times():
    three = [[dict(do="click", id=1)] * 3 + [dict(do="fail", say="x")]]; shown, silent = (named_click([dict(label="Plus"), *more], None, says=three)[0] for more in ([dict(label="Pieces", role="Edit")], [])); return shown == [1, 1, 1] and len(silent) < 3        # if nothing comes of it, it is not pressed on and on
def nothing_is_clicked_through_a_dialog():
    clicked, r, told = named_click([dict(label="Next step")], dict(do="click", id=1), over="We changed the colours."); return not clicked and "lies under something else" in told and "We changed" in told
def the_number_he_said_is_the_one():
    import pilot as L
    clicked, _, told = named_click([dict(label="Order part 61")], dict(do="click", id=1), goal="order part 612"); n = L.other_number
    return not clicked and "he said 612" in told and named_click([dict(label="Order part 612")], dict(do="click", id=1), goal="order part 612")[0] and not any((n("order part 612", "Order"), n("order part 612", "Close 3 tabs"), n("7 times 8", "7"), n("press seven", "7"), n("order part 5 and part 6", "Order part 6")))
def the_picture_is_looked_at_before_giving_up():
    ask_ = [dict(do="ask", say="Which one is the printer?")]
    _, r, told = named_click([dict(label="\ue749")], None, goal="click the printer", says=[ask_, ask_]); _, r2, told2 = named_click([dict(label="Print")], None, goal="click the printer", says=[ask_, ask_])
    return "looked for by its picture" in told and r["status"] == "ask" and "looked for by its picture" not in told2
def a_control_without_a_name_is_no_guess():
    """Its number was a guess among many that all said nothing, and a nameless trash can was pressed without a question."""
    two, step = [dict(label="\ue74d"), dict(label="\ue734")], dict(do="click", id=1)
    clicked, _, _, told = picture_click(rows=two, step=step, at=None); seen = picture_click(rows=two, step=step, harmless=False, yes=False); named = picture_click(rows=[dict(label="", hint="deleteBtn")], step=dict(do="click", id=1), yes=False)
    return not clicked and "not to be seen" in told and seen[:2] == ([], ['Click what I found for "do it". It looks like: on/off switch']) and named[0] == [] and named[1] == ["delete Btn"]

bad = 0
TESTS = (nothing_is_ordered_twice, a_change_that_only_shows_in_the_picture_counts, a_click_asked_for_three_times_is_done_three_times, nothing_is_clicked_through_a_dialog, the_number_he_said_is_the_one, the_picture_is_looked_at_before_giving_up, picture_click_goes_where_it_is, picture_click_asks_when_it_could_do_harm, picture_click_on_a_listed_control_is_that_control, picture_click_never_on_a_password_or_a_disabled_control, what_is_found_has_to_fit_what_he_asked, he_is_asked_about_what_is_really_there, a_switch_is_not_pressed_back, a_change_at_the_spot_is_proof, nothing_similar_is_clicked_instead, a_click_without_effect_is_not_repeated_or_claimed, nothing_is_clicked_when_the_window_moved, a_control_without_a_name_is_no_guess, yes_is_for_the_control_it_named, a_double_click_says_yes_once, nothing_leaves_in_an_address, a_button_without_a_name_is_asked_about_too, keys_are_asked_about_however_they_are_written, buying_is_always_asked, a_no_tells_what_was_done_already, opening_is_not_all_of_it, no_guessing_in_a_menu, closed_is_proof, drawings_meant_for_paint, a_tree_is_a_tree, shapes_on_paper, undo_goes_where_the_drawing_is, a_folder_without_being_told_so, no_and_then_something_else, a_no_ends_the_request, opens_folders_and_asks_for_programs, the_folder_with_that_very_name, proof_in_ordinary_windows, that_file_is_not_the_file_menu, two_things, the_rest_is_still_to_come, press_is_an_order, thinks_then_draws, said_like_news_but_meant_as_a_change, half_a_second_version_replaces_nothing, advice_goes_to_the_thinker, a_fact_for_the_voice_never_waits, half_a_sentence_corrects_nothing, on_hold_nothing_is_a_request, hold_on_while_it_works_is_no_hold, quiet_still_works_and_shows, yes_counts_while_quiet, dictation_types_and_ends, no_dictation_into_a_terminal, heard_twice_but_said_once, misheard_search_is_done_again, chatter_before_it_as_a_phrase_of_its_own, chatter_in_front, misheard_words_are_put_right, brain_starts_over_with_the_right_words, scrolling_ends_when_told, missed_request_still_runs, answered_instead_of_passed_on, odd_spacing_loses_no_words, still_talking_is_left_alone, passed_on_in_time_runs_once, order_after_a_remark, chat_is_left_alone, missed_answer_is_not_a_request, yes_to_another_question, right_question, button_that_changed_is_left_alone, quick_press_lands_on_the_button, quick_press_follows_a_button_that_moved, quick_press_drops_a_button_that_changed, quick_press_drops_when_something_lies_over_it, end_of_a_done_request_is_no_request, quick_press_drops_when_the_tab_changed, quick_press_obeys_stop, short_command_runs_before_the_voice_passes_it_on, passed_on_while_it_is_being_tried, not_for_here_goes_the_usual_way, same_short_command_twice, he_was_not_done_yet, short_command_and_then_some, heard_here_first, heard_here_and_a_bit_differently, heard_here_and_then_some, heard_here_twice, heard_here_in_the_middle_of_a_sentence, heard_here_behind_a_longer_request, heard_here_but_not_for_here, heard_here_while_the_voice_talks, heard_here_stops_at_once, two_spellings_of_a_number, long_order_starts_before_the_voice_passes_it_on, long_order_waits_while_he_goes_on, voice_was_faster_with_a_long_order, remark_after_the_deed, reacting_to_an_event_never_waits, complaint_is_not_a_request, heard_here_is_no_yes, complaint_is_written_down, late_goodbye_spares_the_next_call, deaf_call_starts_over, once, twice_if_said_twice, nothing_said, goes_on, late_word, stop_in_same_breath, stop_after_a_pause, yes_in_an_open_turn, leftover_of_a_yes, old_request_again, silent_voice_is_told_again, not_told_twice, yes_after, yes_before, yes_overlapping, voice_cannot_say_yes, unclear, no, stop, stop_when_idle, freezes, frozen_then_stopped, terminal_needs_a_yes)
for f in TESTS:
    ok = f(); bad += not ok; print("PASS" if ok else "FAIL", f.__name__)
print(f"{len(TESTS) - bad}/{len(TESTS)}"); sys.exit(bool(bad))
