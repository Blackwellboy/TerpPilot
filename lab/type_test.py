"""Everything without speaking and without a mouse: the bar in its real window, real key presses, the app's own rules behind it. The work is a stand-in, so no model, no microphone.
    TERPPILOT_LAB=type python lab/aside.py lab/type_test.py"""
from here import LAB, ROOT, SCRATCH
import ctypes, json, os, shutil, subprocess, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]
import app, bar_test, native, stage
from bar_test import ask, check, failed
from lab_chrome import port
OUT = Path(SCRATCH + "/type-test"); bar_test.OUT = OUT
LONG = "Four. " + "It has been four for as long as anybody can remember, and nobody expects that to change soon. " * 4 + "That was all."


def session(server, ran):
    """The real rules for typing, asking, stopping and one request after the other, around work that only pretends."""
    s = app.Session.__new__(app.Session); s.push, s.logs = server.push, server.logs
    roll = Fake(on=False); roll.stop = lambda: setattr(roll, "on", False)
    s.voice = Fake(say=lambda t: None, know=lambda t: None, kind="none", sure=True, hang_up=lambda: None, hush=lambda: False)
    s.terppilot = Fake(halted=False, sent=0, brain=Fake(long=10 ** 9, drop=lambda: False), clear=threading.Event(), roll=roll, window=None)
    s.host = Fake(stop=lambda: None, busy=lambda: False, heard=lambda t: None, noted=lambda g, r: None, shown=0, doing=lambda t: False, addons={}, failed={}, clicked=lambda d: None)
    s.jobs, s.pending, s.answered, s.active, s.state, s.epoch, s.hush, s.head = app.outside.Jobs(), None, 0.0, None, "idle", 1, False, None
    s.lane, s.asking, s.door, s.call, s.own = threading.RLock(), threading.Lock(), threading.Lock(), 0, set()
    s.ears, s.desktop, s.alone = Fake(talking=False), Fake(current=lambda: None, eager=False), True
    s.outcome, s.asked, s.quiet, s.moved, s.file, s.last, s.goals, s.pondering = None, (0.0, 0.0), None, 0, None, None, 0, False
    s.forget()

    def run(goal, window, turns, desktop, talk, early, **_):
        ran.append((goal, talk)); s.terppilot.halted = False; done = lambda status, say, steps=(): dict(status=status, say=say, steps=list(steps), calls=0)
        if goal.startswith("send"):
            yes = s.approve('Send "Running late" to Sam', ["Send"]); return done("done", "Done: Sent." if yes else "Done: Left it.")
        if goal.startswith("two"):
            return done("done", f"Done: {s.approve('Delete the first order', [])}, {s.approve('Delete the second order', [])}.")
        if goal.startswith("slow"):
            end = time.time() + 8
            while not s.terppilot.halted and time.time() < end: time.sleep(.01)
            return done("stopped" if s.terppilot.halted else "done", "Done: all of it.")
        return done("ask", "Which one, the lamp or the mat?") if goal.startswith("open the order") else done("answer", LONG)
    s.terppilot.run = run; threading.Thread(target=s.work, daemon=True).start(); return s


def keys_from_anywhere():
    """The key itself, without taking one from the PC: Windows is only pretended to, and its message comes from here."""
    u, k = ctypes.windll.user32, ctypes.windll.kernel32; real, writes, asked, came = u.RegisterHotKey, app.writes, [], []
    try:
        app.writes = lambda key: False           # neither letter writes a character on this pretend keyboard
        u.RegisterHotKey = lambda w, i, how, code: (asked.append((how, chr(code), k.GetCurrentThreadId())), chr(code) == "H")[1]
        name = app.hotkey(lambda: came.append(1), "K", "H"); end = time.time() + 3
        while not u.PostThreadMessageW(asked[0][2], 0x312, 1, 0) and time.time() < end: time.sleep(.02)
        time.sleep(.3)
        check("the first key that is free is taken, and it works", name == "Ctrl + Alt + H" and [a[1] for a in asked] == ["K", "H"] and {a[0] for a in asked} == {0x4003} and came == [1], (name, came))
        u.RegisterHotKey = lambda *a: 0; check("no free key: no name", app.hotkey(lambda: None, "K", "H") == "")
    finally: u.RegisterHotKey, app.writes = real, writes


def main():
    shutil.rmtree(OUT, ignore_errors=True); (OUT / "data/calls").mkdir(parents=True)
    row = lambda kind, **f: json.dumps(dict(at=time.time(), kind=kind, **f)) + "\n"
    (OUT / "data/calls/2026-01-01_typed.jsonl").write_text("".join(row("result", status="done", say="Done.", ms=300) + row("trace", goal=g, way="brain") for g in ("mute the video", "x" * 80, "open my calendar")), "utf-8")
    keys_from_anywhere()
    server, ran = app.Server(port=port(), logs=OUT / "data/calls"), []
    server.run(); p = stage.shell(server.port, server.key, OUT / "data/shell.json", "--show-in-captures=1", "--test")
    js = lambda code: ask(server, window="capsule", js=code)
    went = lambda **f: [m for _, m in list(server.seen.queue) if m.get("page") and all(m.get(k) == v for k, v in f.items())]
    press = lambda *what: (ask(server, window="capsule", keys=list(what)), time.sleep(.15))
    down, up = lambda key, *mod: dict(type="keyDown", keyCode=key, modifiers=list(mod)), lambda key, *mod: dict(type="keyUp", keyCode=key, modifiers=list(mod))
    tap = lambda key, *mod: press(down(key, *mod), up(key, *mod))
    write = lambda text: press(*[dict(type="char", keyCode=c) for c in text])
    enter = lambda: press(down("Return"), dict(type="char", keyCode="\r"), up("Return"))        # with the letter it makes, which is what presses a button
    def until(ok, seconds=4):
        end = time.time() + seconds
        while not ok() and time.time() < end: time.sleep(.03)
        return ok()
    def the_key(): server.push(t="write"); time.sleep(.35)
    shot = lambda name: (time.sleep(.35), ask(server, window="capsule", picture=str(OUT / f"{name}.png")))
    box, at = lambda: js("$('box').value"), lambda: js("document.hasFocus()?document.activeElement.id:''")
    line, told, sub = lambda: js("$('words').hidden?'':$('line').innerText"), lambda: js("$('told').hidden?'':$('told').innerText"), lambda: js("$('sub').textContent")
    mine = lambda: not ctypes.windll.user32.GetWindowLongW(native.w.HWND(server.windows["capsule"]), -20) & 0x08000000        # Windows gives no keyboard to a window with this mark, and a hidden desktop has no foreground to ask for
    try:
        check("the window opens", until(lambda: getattr(server, "windows", None) and server.socket, 15)); his = lambda: until(lambda: not mine(), 2)
        # before it is ready, nothing he typed gets lost
        server.push(t="key", name="Ctrl + Alt + L", write="Ctrl + Alt + K"); the_key(); write("hi"); tap("Return")
        check("too early: the words stay, and it says so", box() == "hi" and "Not ready yet" in told() and not went(t="type"), told())
        s = server.session = session(server, ran); server.push(t="ready", learned=3, voice="none"); time.sleep(.2); js("$('box').value='';$('box').oninput();1")
        # open, close
        check("the key put the cursor in the box", at() == "box" and mine(), (at(), mine())); tap("Escape")
        check("Escape puts it away and the keyboard goes back", js("$('type').hidden") and his(), mine()); the_key(); the_key()
        check("so does the same key", js("$('type').hidden") and his()); the_key(); tap("Up")
        check("arrow up: what he asked before today, and nothing that was cut off", box() == "open my calendar" and js("past.length") == 2, box()); tap("Down")
        # exact text, several rows, Enter
        check("arrow down: the empty box again", box() == ""); write("what is 2+2? "); write("C:" "\\Temp\\Foo_Bar"); js("$('box').setRangeText('\\nrow two',$('box').value.length,$('box').value.length,'end');$('box').oninput();1")
        check("a second row makes the box higher", js("$('box').clientHeight") == 56, js("$('box').clientHeight")); shot("two-rows"); tap("Return", "shift"); check("Shift + Enter does not send", not went(t="type"))
        n = len(ran); press(down("Return")); time.sleep(.15); check("Enter sends it, letter for letter", until(lambda: len(ran) == n + 1) and ran[-1][0] == "what is 2+2? C:" "\\Temp\\Foo_Bar\nrow two", ran[-1:]); held = mine()
        press(up("Return")); check("the keyboard goes back when Enter is up again, not while it is down", held and his(), held)
        check("all of the answer is there without a mouse", until(lambda: line() == LONG.strip()) and js("$('line').className") == "all more", line()[:60]); shot("answer")
        # the box with the last answer over it, and what he asked today
        the_key(); check("the key again: the last answer over the box", LONG in told() and "Foo_Bar" in told()); shot("again")
        js("$('told').scrollTop=0;1"); tap("PageDown"); check("Page Down reads on", js("$('told').scrollHeight<=$('told').clientHeight||$('told').scrollTop>0"))
        write("dra"); tap("Up"); a = box(); js("$('box').setSelectionRange(0,0);1"); tap("Up"); b = box(); tap("Down"); tap("Down"); check("arrow up and down, and what he had begun is kept", a.startswith("what is 2+2") and b == "open my calendar" and box() == "dra", (a, b, box()))
        js("$('box').value='';$('box').oninput();1"); write("open the order"); tap("Return"); check("a question back says which key answers it", until(lambda: "Which one" in line()) and sub() == "Ctrl + Alt + K to answer", sub())
        the_key(); write("the second one"); n = len(ran); tap("Return"); check("and the answer is understood as one", until(lambda: len(ran) > n) and "assistant: Which one, the lamp or the mat?" in ran[-1][1], ran[-1][1][-2:])
        # a stop does not wait in line
        the_key(); write("slow one"); tap("Return"); until(lambda: s.active); the_key(); check("while it works the box says at what", "slow one" in told(), told()); write("stop"); t = time.time(); tap("Return")
        check("a typed stop stops at once", until(lambda: not s.active, 2) and time.time() - t < 1.5 and ran[-1][0] == "slow one", round(time.time() - t, 2))
        the_key(); write("stop"); n = len(ran); tap("Return"); check("a stop with nothing to stop says so", until(lambda: "Nothing is running" in line()) and len(ran) == n, line())
        # a second request while the first one runs: each answer stands under its own question
        the_key(); write("slow two"); tap("Return"); until(lambda: s.active); the_key(); write("what now"); tap("Return"); until(lambda: not s.jobs.empty()); the_key(); write("stop"); tap("Return"); until(lambda: not s.active); time.sleep(.2)
        the_key(); check("what came of the first one is not shown under the second", told().startswith("slow two") and "Stopped" in told(), told()); tap("Escape")
        # a menu command hands the keyboard back to where it was, but not to a bar that is done with it
        front, bar, brought = native.u.GetForegroundWindow, server.windows["capsule"], []
        def menu():
            target = server.windows["overlays"][0]["hwnd"]
            seen = iter([bar]); native.u.GetForegroundWindow = lambda: next(seen, target); brought.clear()
            with native.keep_focus(target, lambda **at: brought.append(at["window_id"])): pass
            assert all(h == bar for h in brought)
            return bool(brought)
        try:
            his(); done = menu(); the_key(); check("a menu command gives the keyboard back to the bar only while he types there", not done and menu(), (done, brought))
        finally: native.u.GetForegroundWindow = front
        tap("Escape"); n = len(ran); s.terppilot.roll.on = True; the_key(); write("that's enough"); tap("Return"); check("so does one while a page scrolls", until(lambda: not s.terppilot.roll.on) and len(ran) == n)
        # a yes: only with its own key
        the_key(); write("send it"); tap("Return"); until(lambda: s.pending); time.sleep(.2); check("a yes: it says which keys, and leaves the keyboard where it is", sub() == "Ctrl + Alt + K, then Alt + Y or Alt + N" and his(), sub()); shot("asks")
        the_key(); check("the key goes to the question, to neither button", at() == "ask" and js("getComputedStyle(document.querySelector('#yes kbd')).display") != "none", at()); shot("asks-keys")
        enter(); press(down("Space"), dict(type="char", keyCode=" "), up("Space")); tap("Y")
        write("y"); tap("Y", "control", "alt"); tap("Y", "control"); check("Enter, Space, a Y, or a Y with other keys say nothing", s.pending is not None and not went(t="answer"), went(t="answer"))
        the_key(); check("the key again gives the keyboard back, and the question stays", his() and s.pending is not None and "Alt + Y" in sub()); the_key()
        tap("Y", "alt"); check("Alt + Y says yes", until(lambda: "Sent" in line()) and [m["yes"] for m in went(t="answer")] == [True], line()); check("and the keyboard goes back", his())
        for how, keys in (("Alt + N", [("N", "alt")]), ("Escape", [("Escape",)]), ("Tab, then Enter: the first button is No", [("Tab",), None])):
            the_key(); write("send it"); tap("Return"); until(lambda: s.pending); time.sleep(.6); the_key(); [tap(*k) if k else enter() for k in keys]; check(f"{how} says no", until(lambda: "Left it" in line()) and went(t="answer")[-1]["yes"] is False, line())
        # it comes up while he writes
        the_key(); write("send that"); tap("Return"); until(lambda: s.pending); s.answer(False, "test"); until(lambda: not s.active); time.sleep(.2); n = len(went(t="answer"))
        the_key(); write("half a wor"); threading.Thread(target=s.written, args=("send later",), daemon=True).start(); until(lambda: s.pending); time.sleep(.05)
        tap("Y", "alt"); tap("Return"); check("a question in the middle of a word: nothing counts in its first moment", s.pending is not None and len(went(t="answer")) == n)
        time.sleep(.5); tap("Return"); write("yes"); check("nor does what he was writing", s.pending is not None and len(went(t="answer")) == n); tap("N", "alt")
        check("then he is back in the box, with his words", until(lambda: at() == "box") and box() == "half a wor", (at(), box())); js("$('box').value='';$('box').oninput();1"); tap("Escape")
        the_key(); write("two of them"); tap("Return"); until(lambda: s.pending); time.sleep(.6); the_key(); first = s.pending; press(down("Y", "alt")); until(lambda: s.pending not in (None, first)); time.sleep(.6)
        press(dict(down("Y", "alt"), modifiers=["alt", "isautorepeat"])); check("a key that is still down from one yes says nothing to the next question", s.pending is not None and s.pending is not first)
        press(up("Y", "alt")); tap("N", "alt"); check("each question got its own answer", until(lambda: "True, False" in line()), line())
        # agents, by key
        server.push(t="agent", do="answer", app="Codex", id="x1", name="Fix flaky test", text="It passed."); time.sleep(.2); the_key(); js("document.querySelector('.chip').focus();1"); tap("Tab", "shift"); check("Tab shows the buttons, and goes round without losing the keyboard", js("!$('tools').hidden") and at() == "main" and mine(), (at(), mine())); shot("tab")
        js("document.querySelector('.chip').focus();1"); enter(); time.sleep(.3); check("Enter on an agent opens what it wrote", js("!$('card').hidden") and at() == "back", at())
        tap("Escape"); check("Escape: back in the box", at() == "box", at()); tap("Escape"); check("and the keyboard is his", his() and js("$('type').hidden"))
        # in a call the same words do the same as spoken
        s.state = "live"; s.voice.say = lambda t: None; s.written("be quiet"); check("typed in a call: be quiet", s.mode == "hush"); s.written("you can talk again"); check("and talk again", s.mode == ""); s.state = "idle"
        server.push(t="shell", do="open-panel", page="settings"); time.sleep(2); there = ask(server, window="panel", js="document.body.innerText")
        check("the settings name both keys, also when they are opened later", "Ctrl + Alt + L" in there and "Type instead of talking" in there and "Ctrl + Alt + K" in there); ask(server, window="panel", picture=str(OUT / "settings.png"))
        trouble = [m for _, m in list(server.seen.queue) if m.get("t") in ("shell trouble", "shell crash")]; check("no trouble in the window", not trouble, trouble[:2])
    finally:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
    print("FAILED: " + ", ".join(failed) if failed else "type: all good"); os._exit(bool(failed))


if __name__ == "__main__":
    main()
