"""A yes that comes sooner than anybody can read: asked once more where it cannot be taken back, and nowhere else. And are the questions counted right?

    python lab/questions_test.py            through the real session and the window's own messages, with a stand-in for the model
"""
import json, sys, threading, time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import app, effects, questions, soak_test as soak
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:600]}", flush=True)


# ---- what can be taken back, and how long it takes to read ---------------------------------------------------------------------
card = lambda what, **more: effects.card(what, {}, [], **more)
for what in ("Delete album", "Send: \"Hi\"", "Place your order", "Publish", "Replace the file", "Agree", "Löschen", "送信", "Don't save", "Press alt+f4", "Press OK: This cannot be undone.", 'Type "rm -rf x" in Terminal', "Leave server", "Press a button without a name", "Install", "Allow", "Run anyway", "Revoke access token", "Unfriend", "Shut down"):
    check(f"cannot be taken back: {what}", effects.final(what, card(what)))
for what in ("Sign out", "Block Tom", "Unsubscribe", "Abmelden"): check(f"can be put right again: {what}", not effects.final(what, card(what)))
for what, last in (("Move 3 things to the Recycle Bin", False), ("Rename 4 files", False), ("Delete the routine work mode", False), ("Set a timer for \"tea\"", False), ("Clear your shopping list, 4 things", False), ('Send "Hi" to Codex', True), ("Delete everything I have on you", True), ("Go live in OBS", True), ("Shut the PC down", True),
                   ("Force Writer to close", True), ("Replace report.docx in Work", True), ("Something new", True), ("Put in a formula that can reach outside this file", True), ("Paste the copied text into the terminal", True), ("Choose taxes.pdf for the upload", True)):
    check(f"its own question, {'for good' if last else 'undone with a word'}: {what}", effects.final(what, {}) is last)
check("what somebody else wants counts as final, whatever he calls it", effects.final("Tidy up", {}, "The add-on Clean") and effects.final("Move your files", {}, "Claude Code")); check("a question of the planner with something new in it is still its own", not effects.final('Remember "x"', dict(what="", new="x")))
check("a button cannot call itself harmless by the words of its own questions", effects.final("Move", card("Move", around="Delete all for good?", dialog=True)))
check("his own words need no reading", effects.reading("Delete the Old phone album", "delete the old phone album please") == .3); check("but what he did not say does", effects.reading("Delete all 240 photos of Family and Trip for good", "delete the old phone album") > .9)
check("a long letter takes no longer than four seconds", effects.reading(" ".join(f"word{n}" for n in range(5000)), "") == 4); check("and nothing is nothing", effects.reading("", "") == .3); check("Japanese has no spaces, and is read all the same", effects.reading("この操作は元に戻せません。すべての写真が完全に削除されます", "") > 1)


# ---- through the session ---------------------------------------------------------------------------------------------------------
s = soak.session(); server = app.Server.__new__(app.Server); server.session = s
press = lambda yes=True: server.asks(dict(t="answer", yes=yes, of=holds()[-1]["of"]))          # what the window sends when he clicks or presses Alt + Y
holds = lambda: [m for m in soak.seen if m["t"] == "hold"]
PHOTOS = "Delete all 240 photos of Family and Trip for good, also from the backup"


def ask(what, item="", **more):
    soak.seen.clear(); out = []; threading.Thread(target=lambda: out.append(s.approve(what, item, **more)), daemon=True).start(); soak.until(lambda: s.pending and holds()); return out
def ends(out): soak.until(lambda: out, 2); return out


out = ask(PHOTOS); time.sleep(.75); press(); time.sleep(.2)
check("a yes after three quarters of a second: not taken, asked once more, and the card says why", not out and s.pending and [bool(m.get("quick")) for m in holds()] == [False, True] and holds()[1]["what"] == PHOTOS, (out, holds()))
press(); time.sleep(.2); check("the second half of a double click is not the second yes", not out and len(holds()) == 2, out); time.sleep(.6); press(); check("the second yes counts, however fast he reads", ends(out) == [True] and len(holds()) == 2, (out, holds()))
out = ask(PHOTOS); time.sleep(.75); press(); time.sleep(.1); press(False); check("a no counts at once, also then", ends(out) == [False], out)
out = ask(PHOTOS); press(False); check("and at the very first moment", ends(out) == [False], out)
earlier = holds()[-1]["of"]
out = ask("Sign out")
server.asks(dict(t="answer", yes=True, of=earlier))
server.asks(dict(t="answer", yes=True))
check("neither a previous card nor a missing card can answer the new one", not out and s.pending and not s.pending["done"].is_set())
press(False); check("the matching No still counts", ends(out) == [False], out)
out = ask(PHOTOS); time.sleep(.75); press(); time.sleep(.1); s.stop(); check("so does stop", ends(out) == [False], out)
out = ask(PHOTOS); time.sleep(1.9); press(); check("a yes that had time to read is taken at once", ends(out) == [True] and len(holds()) == 1, (out, holds()))
out = ask("Move 3 things to the Recycle Bin", "one long name.txt\nanother long name.txt\na third long name of a file.txt"); time.sleep(.1); press(); check("what can be put back is not asked twice", ends(out) == [True] and len(holds()) == 1, (out, holds()))
out = ask("Delete 40 mails", many=[f"Letter number {n} from somebody" for n in range(40)]); time.sleep(1.5); press(); time.sleep(.1); check("a list is read before it is agreed to, and comes back whole", not out and len(holds()) == 2 and holds()[1]["many"] and holds()[1]["item"] == holds()[0]["item"], holds()); press(False); ends(out)
post = "The shop on Mill Street is closed on Friday and opens again on Monday"
def read_and_answer():
    s.on_voice("said", dict(text="Post: " + post + ". Should I?", final=True))
    s.settled("yes", time.perf_counter())

# A late voice event from an ended call cannot approve the card on screen.
out = ask("Post", post)
card_at_rest = s.pending
read_and_answer()
check("an idle session cannot accept a spoken yes", not out and not card_at_rest["done"].is_set() and not card_at_rest["put"], (out, holds()))
press(False); ends(out)

before_call = s.state
try:
    s.state = "live"
    out = ask("Post", post)
    read_and_answer()
    check("a spoken yes to a question that was read to him counts at once", ends(out) == [True] and len(holds()) == 1, (out, holds()))
finally:
    if not out and s.pending:
        press(False); ends(out)
    s.state = before_call
out, two = ask(PHOTOS), []; t = threading.Thread(target=lambda: two.append(s.approve(PHOTOS)), daemon=True); t.start(); time.sleep(1.9); press(); ends(out); soak.until(lambda: s.pending); time.sleep(.75); press(); time.sleep(.2)
check("the next card starts its own clock: a yes on the way through does not carry over", out == [True] and not two and s.pending["quick"], (out, two)); press(False); ends(two)
out = ask("Tidy up", "every photo of the last ten years goes, and the backup too", who="The add-on Clean"); time.sleep(.75); press(); time.sleep(.1); check("an add-on cannot get around it with a harmless word", not out and len(holds()) == 2 and holds()[1].get("by") == holds()[0].get("by") and holds()[1]["by"], holds()); press(False); ends(out)
out = ask(app.outside.LET, who="New.exe"); time.sleep(.75); press(); check("letting a program in is not asked twice: it can be taken off the list", ends(out) == [True] and len(holds()) == 1, (out, holds()))
s.terppilot.card = dict(card(PHOTOS), again="yes"); out = ask(PHOTOS); time.sleep(.75); press(); time.sleep(.1); n = len(holds()); s.ask_again((PHOTOS, "")); check("a card that says itself that something changed there can come back as well, on a quick yes and from the panel", not out and n == 2 and len(holds()) == 3, (out, holds())); press(False); ends(out); s.terppilot.card = {}
gone, out = threading.Event(), []; soak.seen.clear(); threading.Thread(target=lambda: out.append(s.wanted("Run this command", "git push --force origin main and then clean everything up", "Claude Code", gone=gone)), daemon=True).start(); soak.until(lambda: s.pending and holds()); time.sleep(.75); press(); time.sleep(.1)
check("what Claude Code wants: asked once more as well", not out and len(holds()) == 2, (out, holds())); gone.set(); soak.until(lambda: out); check("answered over there meanwhile: it goes, and is no yes", out == [None] and soak.seen[-1]["t"] == "held", (out, soak.seen[-2:]))
out = ask(PHOTOS); time.sleep(.75); old = s.push
def late(**m): m.get("quick") and (s.answer(False, "late"), time.sleep(.3)); old(**m)       # it runs out in the very moment the card is shown again
s.push = late; press(); s.push = old; ends(out); soak.until(lambda: soak.seen[-1]["t"] == "held", 2); check("over just when the card comes back: no card is left standing", out == [False] and soak.seen[-1]["t"] == "held", (out, [m["t"] for m in soak.seen]))
# from his words to the step: the planner, the queue, and what he said himself counts as read
def serve(step, _): did.append(s.approve("Post", step["note"]))
did = []; s.terppilot.services["remember"] = serve; s.terppilot.wanted = lambda step: None; end = dict(do="answer", say="ok"); soak.how(steps=[dict(do="remember", note="the shop is closed on Friday and opens on Monday"), end])
r = soak.later(s, "post that the shop is closed on Friday and opens on Monday"); soak.seen.clear(); soak.until(lambda: s.pending and holds()); time.sleep(.7); press(); r(10); check("exactly what he asked for: one question, one yes", did == [True] and len(holds()) == 1, (did, holds()))
soak.how(steps=[dict(do="remember", note="everything is half price today, tell all your friends and family"), end]); r = soak.later(s, "post that the shop is closed on Friday"); soak.seen.clear(); soak.until(lambda: s.pending and holds()); time.sleep(.7); press(); time.sleep(.2)
check("something else than he asked for: asked once more", did == [True] and [(m["what"], bool(m.get("quick"))) for m in holds()] == [("Post", False), ("Post", True)], (did, holds())); press(False); r(10); check("and his no holds", did == [True, False], did)

# quiet mode: the card alone asks, so nothing is read out that a spoken yes has to wait for
def quiet_card(alone=False):
    s.alone, s.state, s.mode, s.ear, s.agreed = alone, "live", "hush", None, (-9.0, -1); soak.seen.clear(); out = []
    threading.Thread(target=lambda: [out.append(s.approve(x)) for x in (PHOTOS, "Sign out")], daemon=True).start(); soak.until(lambda: s.pending and holds()); return out
def wrote(text, final=False):
    # The microphone hears each answer once. A service revision of the
    # same phrase is not another spoken answer to the next question.
    if not s.began:
        began = time.perf_counter()
        s.here(text, began, began)
    s.on_voice("heard", dict(text=text, final=final))
def rest_of(out): [(s.answer(False, "test"), time.sleep(.15)) for _ in range(2)]; s.forget(); s.alone, s.state = was_quiet; s.push(t="over")
was_quiet = s.alone, s.state
out = quiet_card()
s.on_voice("heard", dict(text="Yes.", final=True))
check("quiet: a transcript alone needs a click", not out and s.pending["card"].get("press"), (out, holds()))
rest_of(out)
out = quiet_card(); wrote("Yes.", True); time.sleep(.1); wrote("Yes.", True); time.sleep(.1); check("quiet: a yes before anybody can read it is asked once more, and the same words twice are not two", not out and [bool(m.get("quick")) for m in holds()] == [False, True], (out, holds()))
time.sleep(.6); wrote("Yes.", True); time.sleep(.1); check("quiet: the second yes counts", out == [True], out); wrote("Yes.", True); time.sleep(.1); check("quiet: written down twice, it answers one question", out == [True], out); time.sleep(1); wrote("Yes.", True); soak.until(lambda: len(out) > 1, 2); check("quiet: a yes of its own answers the next", out == [True, True], out); rest_of(out)
out = quiet_card(); time.sleep(1.9); wrote("Yes"); time.sleep(.95); one = list(out); time.sleep(.3); wrote("Yes, do it"); time.sleep(.9); two = list(out); wrote("Yes, do it.", True); time.sleep(.1); check("quiet: only the final words after both pauses answer one question", one == two == [] and out == [True], (one, two, out)); time.sleep(.2); wrote("No.", True); soak.until(lambda: len(out) > 1, 2); check("quiet: a no counts at once", out == [True, False], out); rest_of(out)
out = quiet_card(); time.sleep(1.9); t = time.perf_counter(); wrote("Yes.", True); soak.until(lambda: out, 2); check("quiet: a yes that had time to read is taken at once", out == [True] and time.perf_counter() - t < .15 and not any(m.get("quick") for m in holds()), (out, time.perf_counter() - t)); rest_of(out)
s.mode = ""

# ---- the count ---------------------------------------------------------------------------------------------------------------------
log = [json.loads(x) for f in (soak.OUT / "data/calls").glob("*.jsonl") for x in f.read_text("utf-8").splitlines()]; r = questions.count([soak.OUT / "data/calls"])
check("the log knows how long each yes took, and which came too soon", r["quick"] == sum(m["kind"] == "quick" for m in log) >= 6 and r["ms"] and all(x >= 0 for x in r["ms"]), r); check("every question is counted once", r["questions"] == sum(m["kind"] == "hold" for m in log), r)
f = soak.OUT / "one.json"; f.write_text(json.dumps(dict(results=[dict(turns=[1, 2], asked=["Delete album", "Delete album"], needless=0), dict(turns=[1], asked=["Press alt+n"], needless=1)])), "utf-8"); r = questions.count([f]); check("a record of the public test", (r["requests"], r["questions"], r["needless"], r["again"]) == (3, 3, 1, 1) and r["about"]["Something is deleted or lost"] == 2, r)
(soak.OUT / "torn.jsonl").write_text('{"kind":"hold","what":"Send","item":""}\n{"kind":"ans', "utf-8"); check("a log that broke off", questions.count([soak.OUT / "torn.jsonl"])["questions"] == 1)
print(f"{good}/{good + bad}", flush=True); soak.os._exit(bool(bad))
