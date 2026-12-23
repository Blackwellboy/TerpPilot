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
    s.ears = Fake(talking=False, since=0.0, level=.08); s.lane = threading.RLock(); s.outcome, s.asked, s.log = None, (0.0, 0.0), lambda *a, **k: None
    s.host, s.asking = Fake(stop=lambda: None, busy=lambda: False, heard=lambda t: None, noted=lambda g, r: None, shown=0, doing=lambda t: False, addons={}, around=lambda: ''), threading.Lock()
    s.quiet, s.moved, s.file, s.last, s.tell_front, s.head = None, 0, None, None, lambda: None, None; s.alone = False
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
def chat_is_left_alone():               # it may be read ahead, for the case that the voice takes a request for small talk. Nothing may come of it
    s = watched(); [hear(s, x) for x in ("Remember when we went to Miami?", "I like to play guitar.", "What do you think about text messages?", "Play devil's advocate for me.")]; quiet_now(s); time.sleep(2.9)
    left = [s.jobs.get() for _ in range(s.jobs.qsize())]; return not s.head and all(getattr(j[3], "text", "it runs") is None and not j[3].waits for j in left)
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
def long_message_is_asked_about_shortly():      # what one agent wrote goes to another: he sees all of it, and hears where it goes and how it starts
    import words
    s = fresh(); long = "The build fails. " * 60; what = f'Send "{long}" to Billing in Codex'; q = s.question(what, "Billing"); short = s.question('Send "hello there" to Billing in Codex', "Billing")
    return (len(q) < 330 and q.startswith("Should I send this to Billing in Codex?") and "on your screen" in q and "The build fails." in q and q.endswith("Should I send it?") and words.puts(q, what)
            and short == 'Should I send "hello there" to Billing in Codex?' and words.puts(short, 'Send "hello there" to Billing in Codex'))
def a_call_starts_with_what_came_in_before():
    s = fresh(); s.host.addons, s.host.agents = dict(agents=1), Fake(missed=lambda: "\nWhile no call was open: Billing in Codex answered: It passed."); return s.can().endswith("answered: It passed.")
def asked_to_hear_it_so_it_is_said():       # "give me the rest", "has Codex answered yet": no question mark, no "tell me", and it was only shown
    def ends(goal, step):
        s = fresh(); s.voice.sure = True; s.desktop, s.goals, s.thinker, quiet = Fake(current=lambda: None), 0, None, []
        s.terppilot.run = lambda *a, **k: dict(status="done", say="It did.", quick=False, steps=[step], calls=0, first_action_ms=1); s.done_quietly = lambda goal, said: quiet.append(said)
        threading.Thread(target=s.work, daemon=True).start(); s.jobs.put((1, goal, [], None)); time.sleep(.3); return s.told, quiet
    return ends("give me the rest", dict(do="agent", act="more", aloud=True)) == (["It did."], []) and ends("put the lamp on", dict(do="click")) == ([], ["It did."])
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
    import tempfile
    s = fresh(); s.data, s.outcome, s.log = Path(tempfile.mkdtemp(dir=SCRATCH)), (time.time(), "Go to home", "X is open in a new tab.", 5400), lambda *a, **k: None; s.voice.know = lambda t: None
    hear(s, "That was wrong. You should have just clicked the home button."); f = s.data / "feedback.md"; text = f.read_text("utf-8") if f.exists() else ""
    import shutil; shutil.rmtree(s.data); return "should have just clicked" in text and "Go to home" in text and "new tab" in text and text.count("\n") == 1
def tried(result, slow=0.0):
    """A call with a worker whose quick commands come out as told. Gives what ran and what the voice was left with."""
    s = watched(); ran = []; s.desktop = Fake(current=lambda: None); s.goals, s.thinker = 0, None; s.terppilot.sent = 0
    def run(goal, w, n, d, talk, quick=False, second=None, head=None, late=None):
        while head:                         # as in the real one: thought about already, but nothing is done until it is certain that this was all
            goal, sure = head(goal)
            if goal is None: return None
            if sure: break
        time.sleep(slow); ran.append((goal, quick)); s.outcome = None
        return dict(status="done", say="Done.", quick=True, steps=[1], calls=0, first_action_ms=1) if result or not quick else None
    s.terppilot.run = run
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
def half_a_word_is_waited_for():           # the letters of "YouTube" come in two pieces, and "you" is in the title of many a tab
    s, ran = tried(True); speaks(s, "Go to You"); time.sleep(.25); part(s, "Go to YouTube"); s.ear = time.perf_counter(); time.sleep(.6); return ran == [("Go to YouTube", True)]
def what_this_pc_has_not_heard_yet_is_waited_for():
    s, ran = tried(True); s.ears.model = "x"; speaks(s, "Go home"); time.sleep(.2); held = ran == []; time.sleep(.4); done = ran == [("Go home", True)]
    t, ran = tried(True); t.ears.model = "x"; speaks(t, "Go home"); time.sleep(.2); part(t, "Go home and post good morning"); t.ear = time.perf_counter(); time.sleep(.6); return held and done and ran == []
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
    import json as j; from voice import Voice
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

def soon(there, most=8.0):
    end = time.perf_counter() + most
    while not there() and time.perf_counter() < end: time.sleep(.02)
def advice_goes_to_the_thinker():       # the live voice likes to answer these itself; on 2026-12-22 it did so four times out of four
    s, ran = tried(True); s.voice.kind, facts = "chatgpt", []; s.voice.know = facts.append
    here(s, "I never have time to edit my videos."); here(s, "Should I hire an editor?", 1.0); soon(lambda: facts); early = not ran and len(facts) == 1; here(s, "or build an AI pipeline first.", 1.0); soon(lambda: ran); time.sleep(.3)        # not a fixed wait: on a busy PC that is too short for one and too long for the other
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

def taken_back_is_told_unless_something_new_began():     # the page showed it as done and took it back a moment later
    def run(**now):
        s = fresh(); s.voice.sure = True; s.terppilot.late = lambda free: "VIP went back to how it was, so it did not work." if free() else ""
        [setattr(s, k, v) for k, v in now.items()]; s.look_on(1); return s.told, [m for m in s.pushed if m.get("t") == "result"]
    told, shown = run()
    return told == ["VIP went back to how it was, so it did not work."] and shown[0]["status"] == "unproven" and run(active="job") == ([], []) and run(epoch=2) == ([], []) and run(ears=Fake(talking=True)) == ([], [])

# ---- one request after another, with the timing of a real call ----
def spoken(s, *phrases, ears=True, lag=.9, closes=True):
    """He says these, each some seconds after the one before was over: 0.2 s a word. This PC's ears have a phrase a quarter of a second after its end, the voice service writes each word down `lag`
    after it was said and passes the phrase on a little after that. closes: it ends its turn after each phrase, otherwise all of them are one turn. Gives when the last word was over."""
    events, at, written = [], 0.0, ""
    for gap, text in phrases:
        begin, parts_ = at + gap, text.split(); at = begin + .2 * len(parts_)
        def talks(on, s=s): s.ears.talking, s.ear = on, None if on else time.perf_counter()
        events += [(begin, lambda: talks(True)), (at, lambda: talks(False))]
        events += [(at + .25, lambda text=text, a=begin, b=at: s.here(text, t0 + a, t0 + b))] if ears else []
        for i in range(len(parts_)): events.append((begin + .2 * (i + 1) + lag, lambda t=(written + " " + " ".join(parts_[:i + 1])).strip(): part(s, t)))
        full = (written + " " + text).strip(); events.append((at + lag + .3, lambda text=text: hand(s, text)))
        if closes: events.append((at + lag + .5, lambda full=full: s.on_voice("heard", dict(text=full, final=True))))
        written = "" if closes else full
    t0 = time.perf_counter()
    for t, what in sorted(events, key=lambda x: x[0]): time.sleep(max(0, t0 + t - time.perf_counter())); what()
    return t0 + at
def working(long="form", takes=6.0, think=.3):
    """A call whose stand-in for the planner compares the words as the real one does, and is at the request with `long` in it until it is stopped. Gives what began and what was stopped, and when."""
    s = watched(); s.voice.sure, s.desktop, s.goals, s.thinker = True, Fake(current=lambda: None), 0, None; s.tell = s.speak = lambda t: None; s.done_quietly = lambda *a: None; did = []
    def run(goal, w, n, d, talk, quick=False, second=None, head=None, late=None):
        s.terppilot.halted = False
        while head:
            goal, sure = head(goal)
            if goal is None: return None
            if sure: break
        if quick and "sales" in goal: return None           # as in the real one: some short ones turn out to be nothing for here
        begun = time.perf_counter()
        if not quick: time.sleep(think); second = second or late; goal = second and second() or goal
        did.append((goal, begun)); end = time.perf_counter() + (takes if long in goal else 0)
        while time.perf_counter() < end and not s.terppilot.halted: time.sleep(.01)
        if s.terppilot.halted: did.append(("stopped", time.perf_counter()))
        return dict(status="stopped" if s.terppilot.halted else "done", say="Done.", quick=True, steps=[1], calls=0, first_action_ms=1)
    s.terppilot.run = run; threading.Thread(target=s.work, daemon=True).start(); return s, did
def together(cases, one):
    """All of these calls at the same time, because most of each is waiting."""
    out = {}; ts = [threading.Thread(target=lambda c=c: out.update({c: one(*c)}), daemon=True) for c in cases]; [t.start() for t in ts]; [t.join(40) for t in ts]
    bad_ = [(c, out.get(c)) for c in cases if out.get(c) is not True]; [print("   ", *x) for x in bad_]; return not bad_
PAIRS = (("Set the monitor arm to three.", "How much do the brass gears cost?"), ("Add an order for a lamp.", "Is Priya in that list?"), ("Open the sales report.", "What was the best month?"), ("Add an order for a lamp.", "Set the desk to five."),
         ("Put on some jazz.", "I think the second one is nicer."), ("Close the calculator.", "Which of these is the cheapest?"))
def question_after_an_order_is_what_runs():         # the order ran a second time and the question was lost: it was compared with the words of the order before it
    def one(first, then, gap):
        s, did = working("nothing"); spoken(s, (0, first), (gap, then)); time.sleep(1); ran = [words.clean(g) for g, _ in did]; return ran == [words.clean(first), words.clean(then)] or ran
    return together([(*p, 2.5) for p in PAIRS] + [(*PAIRS[1], 9.0)], one)
def words_after_a_pause_do_not_run_the_first_ones_again():
    s, did = working("nothing", think=.8); spoken(s, (0, "Put on Golden Hour."), (1.3, "by the brass band."), closes=False); time.sleep(1.5); return [g for g, _ in did].count("Put on Golden Hour.") == 1
def planned():
    """A call with the planner itself. The model is a stand-in that presses for what it is told the goal is, twenty times for the form. Gives what was pressed for and what was told."""
    import json as j, re, pilot as L
    s, _ = working(); pressed_, told = [], []
    class Brain:
        long, name, slow, dropped = 10 ** 9, "b", False, False
        def ask(b, text, feed, picture=None):
            goal = j.loads(re.findall(r'(?:Goal: |goal is really: )("(?:[^"\\]|\\.)*")', text)[0]); b.dropped = False
            for line in [dict(do="click", id=1, goal=goal)] * (20 if "form" in goal else words.has_order(goal)) + [dict(do="answer", say="It is " + goal)]:
                time.sleep(.3)
                if b.dropped: break
                feed(j.dumps(line) + "\n")
            return dict(final="", text="")
        def drop(b): b.dropped = True; return True
        def gone(b): return False
    w = Fake(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="", app="x.exe"); l = L.TerpPilot(None, Brain(), lambda *a: False)
    l.act, l.reflex, l.pointed, l.roll = lambda step, w, *_: (l.check(), pressed_.append((step["goal"], time.perf_counter()))), lambda *a, **k: None, lambda g: "", s.terppilot.roll
    s.terppilot, s.desktop, s.tell = l, Fake(describe=lambda w: "", current=lambda: w, has=lambda n: False), told.append; return s, pressed_, told
def order_is_pressed_once_with_the_real_planner():
    def one(first, then):
        s, pressed_, told = planned(); spoken(s, (0, first), (2.5, then)); time.sleep(1.2); return len(pressed_) == 1 and any(then.rstrip("?.") in t for t in told) or (pressed_, told)
    return together(PAIRS[:3], one)
FORM = "Fill in the whole form with the customer details."
def cancel_reaches_the_real_planner():
    s, pressed_, _ = planned(); end = spoken(s, (0, FORM), (1.5, "Cancel that and add an order for a lamp.")); time.sleep(1.2); old = [t - end for g, t in pressed_ if g == FORM]
    return len(old) > 3 and max(old) < .5 and [g for g, _ in pressed_[len(old):]] == ["add an order for a lamp."]
def new_order_ends_the_old_one():
    """"Cancel that and go home" while it works: the old request ends, the new one runs once, and nobody writes its words down in time to end that one as well."""
    def one(text, want, ears, lag):
        s, did = working(); s.speaking = False; end = spoken(s, (0, FORM), (1.5, text), ears=ears, lag=lag); time.sleep(1.6); ran = [words.clean(g) for g, _ in did]
        halt = next((t for g, t in did if g == "stopped"), 99e9) - end; begun = did[-1][1] - end
        return ran == [words.clean(FORM), ["stopped"], words.clean(want)] and halt < (.5 if ears else lag + .3) and begun < (1 if ears else lag + 1.5) or (ran, round(halt, 2), round(begun, 2))
    said = (("Cancel that and go to home.", "go to home"), ("Never mind, go back.", "go back"), ("Actually, open the calculator instead.", "open the calculator"), ("No, forget the form. Go to home.", "Go to home."), ("Scratch that, add an order for a lamp.", "add an order for a lamp"))
    return together([(*x, True, lag) for x in said for lag in (.4, .9, 1.4)] + [(*x, False, .5) for x in said], one)
def cancel_and_the_new_order_in_two_breaths():
    def one(gap, closes, new):
        s, did = working("i", takes=3.0); spoken(s, (0, FORM), (1.5, "Cancel that."), (gap, new), closes=closes); time.sleep(1.2); ran = [words.clean(g) for g, _ in did]; return ran == [words.clean(FORM), ["stopped"], words.clean(new)] or ran
    return together([(gap, closes, new) for gap in (.5, 1.2) for closes in (True, False) for new in ("Go to the first tab.", "Print the list.")], one)
def order_without_a_cancel_waits_its_turn():
    def one(text, ears=True):
        s, did = working(takes=4.0); spoken(s, (0, FORM), (1.0, text), ears=ears); early_ = [g for g, _ in did]; time.sleep(3.2); return early_ == [FORM] and [g for g, _ in did][:1] == [FORM] and "stopped" not in [g for g, _ in did] and len(did) == 2 or [g for g, _ in did]
    return together([(x,) for x in ("Go to home.", "Cancel the order for Priya.", "Cancel the order for Priya and go home.", "Stop the music and open my notes.", "Write never mind, go back to bed to Sam.", "Never mind the noise and add a lamp.", "Actually, make it six instead.",
                                    "Actually, tell Sam I come on Friday instead.", "No, delete the lamp order.", "Remind me to cancel that and call Ada.", "Never mind, keep going.")] + [("Never mind, keep going.", False), ("Never mind, don't stop.", False)], one)      # written down word by word, so "never mind, keep" comes first
def cancel_is_told_from_content():
    off, form = words.called_off, FORM
    return (all(off(t, form) is None for t in ("Type never mind.", "Search for never mind by Nirvana.", "Cancel that message to Sam.", "Never mind, keep going.", "Hold on, add the lamp too.", "Stop and think about it.", "Forget my dog's name and open the notes.", "Forget the customer name and add the phone.", "Cancel and delete the order for Priya.", "Stop . the music", "Cancel . My timer", ""))
            and off("Stop. That's the wrong one.", form) == "That's the wrong one." and off("Forget it. What's the weather?", form) == "What's the weather?" and off("Cancel that and", form) == off("Don't do that.", form) == ""
            and off("Cancel that and print the list.", form) == "print the list." and off("Cancel that and tell Sam I come on Friday instead.", form).endswith("Friday instead.") and off("Scratch that, go back.", form, True) is None and off("No, open the notes instead.", form, True) is None)
def stop_said_more_than_once():
    return (all(words.is_stop(t) and words.called_off(t) == "" for t in ("Stop stop stop!", "Cancel that and")) and words.called_off("Stop, stop, stop.") == "" and words.called_off("Cancel that. Stop. Go home.") == "Go home."
            and not words.is_stop("Cancel and") and not words.is_stop("Stop and"))
def cancel_in_a_message_with_the_local_voice():        # he only took a breath, and it is thinking already
    s, did = working(); s.alone, s.voice.hush, s.voice.go_on, s.ears.level, s.ears.peak = True, lambda: None, lambda: None, 1.0, 0.0; s.mode, s.speaking = "", False
    def say(text): now = time.perf_counter(); s.takes_turn(text, now - .3, now)
    say("Write to Sam that"); time.sleep(.5); say("never mind, he can come."); time.sleep(3.5); return [g for g, _ in did] == ["Write to Sam that never mind, he can come."] or print("   ", did)
def cancel_in_a_message_after_a_pause():         # passed on already, and still a message he goes on with
    def one(ears): s, did = working("Sam", takes=5.0); spoken(s, (0, "Write to Sam that"), (2.3, "never mind, he can come"), ears=ears); time.sleep(1.5); return len(did) == 1 or did
    return together([(True,), (False,)], one)
def cancel_in_other_languages():
    import tongue
    try:
        tongue.use("es"); es = [words.called_off(t) for t in ("Cancela todo y abre YouTube", "Olvídalo, abre YouTube.", "abre YouTube y baja")]; tongue.use("de"); return es == ["abre YouTube", "abre YouTube.", None] and words.called_off("Vergiss es und öffne YouTube") == "öffne YouTube"
    finally: tongue.use("en")
def cancel_at_a_question_is_a_no():         # and the new order is no yes to it
    s = fresh(); s.active = "Delete the mat"; t, out = asked(s); says(s, "Delete the standing mat order?"); threading.Timer(.1, lambda: setattr(s, "active", None)).start(); here(s, "Never mind, delete the lamp order."); t.join(2)
    u = fresh(); u.active = "Delete the mat"; t2, out2 = asked(u); part(u, "Cancel that and go"); part(u, "Cancel that and go to home"); t2.join(2); return out == [False] and out2 == [False] and u.terppilot.halted
def cancel_typed_in_the_bar():
    s, did = working(); threading.Thread(target=s.written, args=(FORM,), daemon=True).start(); time.sleep(.6); s.written("Never mind, print the list"); s.written("Never mind, print the page")
    return [g for g, _ in did] == [FORM, "stopped", "print the list", "Never mind, print the page"]       # nothing ran any more at the last one, so it is left as he wrote it
def every_stop_counts():        # also one right after another, and one that only the voice service heard, once the words of the first one are written down
    s, did = working("list", takes=9.0); go = lambda: (s.jobs.put((s.epoch, "Print the list", [], None)), time.sleep(.6)); stops = lambda: [g for g, _ in did].count("stopped")
    go(); here(s, "Stop."); time.sleep(.1); one = stops(); go(); here(s, "Stop."); time.sleep(.1); two = stops(); go(); hear(s, "Stop."); time.sleep(.6); late_ = stops(); hear(s, "Stop."); time.sleep(.1); return (one, two, late_, stops()) == (1, 2, 2, 3) or print("   ", one, two, late_, stops())
def stop_counts_while_the_window_is_found():      # the planner once forgot it as it began, did all of the request and then said "Stopped"
    s, pressed_, _ = planned(); w = s.desktop.current(); s.desktop.current = lambda: (time.sleep(.4), w)[1]; s.jobs.put((1, "Add a lamp", [], None)); time.sleep(.2); s.stop(); time.sleep(1); return pressed_ == [] and s.active is None
def cancel_with_the_local_voice():
    s, did = working(); s.alone, s.voice.hush, s.voice.go_on, s.ears.level, s.ears.peak = True, lambda: None, lambda: None, 1.0, 0.0; s.mode, s.speaking = "", False
    def say(text): now = time.perf_counter(); s.takes_turn(text, now - .5, now)
    say(FORM); time.sleep(1.6); say("Cancel that and print the list."); a = time.perf_counter(); time.sleep(1.4); return [words.clean(g) for g, _ in did] == [words.clean(FORM), ["stopped"], ["print", "the", "list"]] and did[1][1] - a < .5

def files_he_wants_left_alone_are_asked_about():
    import system
    asked, me = [], system.System.__new__(system.System)
    def must(said, how, to):
        asked.clear(); me.host = Fake(said=said, approve=lambda what, *a: asked.append(what) or True); me.found = []; me.allowed(how, "x", to); return bool(asked)
    return [must(*x) for x in (("do not move the report to documents", "move", "documents"), ("don\u2019t rename it to summary", "rename", "summary"), ("what is in documents", "move", "documents"),
                               ("move the report to documents", "move", "documents"), ("put it in documents", "move", "documents"), ("rename it to summary", "rename", "summary"))] == [True] * 3 + [False] * 3

bad = 0
came = {}
CALLS = (question_after_an_order_is_what_runs, words_after_a_pause_do_not_run_the_first_ones_again, order_is_pressed_once_with_the_real_planner, cancel_reaches_the_real_planner, new_order_ends_the_old_one, cancel_and_the_new_order_in_two_breaths, order_without_a_cancel_waits_its_turn)
side = [threading.Thread(target=lambda f=f: came.update({f: f()}), daemon=True) for f in CALLS]; [t.start() for t in side]; [t.join(90) for t in side]        # mostly waiting, so side by side
TESTS = (*CALLS, files_he_wants_left_alone_are_asked_about, half_a_word_is_waited_for, what_this_pc_has_not_heard_yet_is_waited_for, cancel_is_told_from_content, stop_said_more_than_once, cancel_in_a_message_with_the_local_voice, cancel_in_a_message_after_a_pause, cancel_in_other_languages, cancel_at_a_question_is_a_no, cancel_typed_in_the_bar, every_stop_counts, stop_counts_while_the_window_is_found, cancel_with_the_local_voice, taken_back_is_told_unless_something_new_began, two_things, the_rest_is_still_to_come, press_is_an_order, thinks_then_draws, said_like_news_but_meant_as_a_change, half_a_second_version_replaces_nothing, advice_goes_to_the_thinker, a_fact_for_the_voice_never_waits, half_a_sentence_corrects_nothing, on_hold_nothing_is_a_request, hold_on_while_it_works_is_no_hold, quiet_still_works_and_shows, yes_counts_while_quiet, dictation_types_and_ends, no_dictation_into_a_terminal, heard_twice_but_said_once, misheard_search_is_done_again, chatter_before_it_as_a_phrase_of_its_own, chatter_in_front, misheard_words_are_put_right, brain_starts_over_with_the_right_words, scrolling_ends_when_told, missed_request_still_runs, answered_instead_of_passed_on, odd_spacing_loses_no_words, still_talking_is_left_alone, passed_on_in_time_runs_once, order_after_a_remark, chat_is_left_alone, missed_answer_is_not_a_request, yes_to_another_question, right_question, button_that_changed_is_left_alone, quick_press_lands_on_the_button, quick_press_follows_a_button_that_moved, quick_press_drops_a_button_that_changed, quick_press_drops_when_something_lies_over_it, end_of_a_done_request_is_no_request, quick_press_drops_when_the_tab_changed, quick_press_obeys_stop, short_command_runs_before_the_voice_passes_it_on, passed_on_while_it_is_being_tried, not_for_here_goes_the_usual_way, same_short_command_twice, he_was_not_done_yet, short_command_and_then_some, heard_here_first, heard_here_and_a_bit_differently, heard_here_and_then_some, heard_here_twice, heard_here_in_the_middle_of_a_sentence, heard_here_behind_a_longer_request, heard_here_but_not_for_here, heard_here_while_the_voice_talks, heard_here_stops_at_once, two_spellings_of_a_number, long_order_starts_before_the_voice_passes_it_on, long_order_waits_while_he_goes_on, voice_was_faster_with_a_long_order, remark_after_the_deed, reacting_to_an_event_never_waits, complaint_is_not_a_request, heard_here_is_no_yes, complaint_is_written_down, late_goodbye_spares_the_next_call, deaf_call_starts_over, once, twice_if_said_twice, nothing_said, goes_on, late_word, stop_in_same_breath, stop_after_a_pause, yes_in_an_open_turn, leftover_of_a_yes, old_request_again, silent_voice_is_told_again, not_told_twice, yes_after, yes_before, yes_overlapping, voice_cannot_say_yes, unclear, no, stop, stop_when_idle, freezes, frozen_then_stopped, terminal_needs_a_yes, asked_to_hear_it_so_it_is_said, long_message_is_asked_about_shortly, a_call_starts_with_what_came_in_before)
for f in TESTS:
    ok = came.get(f) if f in CALLS else f(); bad += not ok; print("PASS" if ok else "FAIL", f.__name__)
print(f"{len(TESTS) - bad}/{len(TESTS)}"); sys.exit(bool(bad))
