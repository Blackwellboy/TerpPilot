"""\"Write Codex a proper prompt for ...": his few words become a whole message, he sees all of it, and it can be changed before it goes out. The model is made up here, and so are the apps. No window, nothing goes to the internet.
`prompt_test.py claude` or `... chatgpt` lets the real model write a few, to be read by a person."""
from here import LAB, ROOT
import json, os, subprocess, sys, threading, time
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path[:0] = [ROOT, LAB]
import agents, agents_test, privacy, t3_test as t3                              # noqa: E402
from t3_test import BAD, W, check, says                                         # noqa: E402

START, t3.HOME = time.time(), t3.HOME.with_name("t3prompt")       # of its own: other tests with a pretend T3 Code may run at the same time
agents.Agents.AGAIN = .05                                          # all of it is said at once here
until, SHOWN, OPEN = agents_test.until, privacy.names.hides, []
KEY = "ghp_" + "abcdefghij0123456789" * 2
GOOD = "Make the three calls at the same time.\nKeep the session as it is.\nDone when the form shows sooner.\nTell me the times before and after."
SECOND = "Make the three calls at the same time.\nDo not touch the tests.\nDone when the form shows sooner.\nTell me the times."
MADE_UP = "Fix it in src/other.js, please, and tell me."
FIX, CODEX = dict(act="ask", proper=True, to=["the login page thread"], text="fix it"), dict(act="send", proper=True, to=["Codex"], text="fix the test")
NEW, AGAIN = dict(act="new", proper=True, app="T3 Code", text="show the wind too"), dict(act="ask", proper=True)
ASK, ASK_CODEX, ASK_NEW = "write the login page thread a proper prompt to fix it", "write codex a proper prompt to fix the test", "start a new thread in the weather notes project with a proper prompt to show the wind too"


def command(line, input=b"", **_):
    """What the pretend command of T3 Code does, without a program of its own each time. That one is tested in t3_test.py."""
    got = W.command([x for x in line[1:] if x != "--json"], input.decode()); wrong = isinstance(got, str)
    return SimpleNamespace(returncode=int(wrong), stdout=b"" if wrong else json.dumps(got).encode(), stderr=got.encode() if wrong else b"")


class Mind:
    """Writes what the test wants, one after the other, and keeps what it was asked."""
    def __init__(self, *texts): self.texts, self.got, self.first, self.meanwhile = list(texts), [], None, None

    def ask(self, text, *_, before=None, **__):
        if self.first: self.first()
        if before: before()
        self.got.append(text)
        if self.meanwhile: self.meanwhile()
        x = self.texts.pop(0) if len(self.texts) > 1 else self.texts[0]
        if isinstance(x, Exception): raise x
        return dict(final=x)


def made(said, *texts, yes=True, at="a1", plain=False):
    """plain: without T3 Code, only the pretend apps of agents_test.py."""
    while OPEN: OPEN.pop().close()              # the one before: hundreds of them, each looking at its apps now and then, are too much for a small machine
    W.calls.clear(); W.threads[:] = [t for t in W.threads if t["id"] != "n1"]           # begun by the one before
    a, h, g, *_ = (*agents_test.made(said, yes)[:2], None) if plain else t3.made(said, yes, at)
    OPEN.append(a); h.cards, h.engaged, h.mind, h.owners, h.over = [], False, Mind(*texts or (GOOD,)), [], []; a.look()
    def brain(kind="fast", whose=None): h.owners.append(whose); return h.mind
    def approve(what, item="", many=(), **_): h.cards.append((what, list(many) or [item])); return h.yes() if callable(h.yes) else h.yes
    h.brain, h.forget, h.approve = brain, h.over.append, approve; return a, h, g


def quiet(a): return until(lambda: not a.wording)
def sent(): return [(c[0][2], c[1]) for c in W.calls if c[0][:2] in (["thread", "send"], ["thread", "start"])]
def places(): return [x[0] for x in sent()]
def hide(*names): privacy.names.hides = lambda app, title="": next((n for n in names if n in f"{title} {app}"), "")
def shown(): privacy.names.hides = SHOWN; W.threads[0]["title"] = "Login page"
def then(a, h, g, yes=True, **more): h.yes = yes; got = says(lambda: a.serve(dict(AGAIN, **more), g)); quiet(a); return got
def left(a): return "is not sent" in a.around()


def words():
    """What a model made up is found, and what it only wrote differently is not."""
    extra = "redesign the ticket counter"
    for intro in ("While you're at it", "As a bonus", "While you are at it"):
        line = f"Improve the labels. {intro}, {extra}."
        check("flag extra work " + intro, agents.odd(line, "improve the labels") == [extra])
        check("keep requested work " + intro, not agents.odd(line, "improve the labels and " + extra))
    check("ordinary also leaves no new assignment", not agents.odd("Also keep the labels.", "preserve the labels"))
    check("an example in quotes is not an extra task", not agents.odd('Use this text: "As a bonus, look at the stars."', "use this text"))
    given = "Look at src\\login.js and the `loadSettings()` in it. It takes forty seconds, 1,200 rows. The branch is fix-menu. See https://example.com/a?b=1 and version 0.4.2"
    for text in ("Look at src/login.js.", "login.js calls loadSettings three times.", "It takes 40 seconds.", "There are 1200 rows, 1,200 of them.", "Work on fix-menu.", "Read https://example.com/a?b=1.", "It is 0.4.2.",
                 "Check the front-end and/or the back-end.", "Read/write both, e.g. the first 3.", "`loadSettings()` waits.", "Nothing exact is here."):
        check(f"{text!r} is all known", agents.odd(text, given) == [], agents.odd(text, given))
    for text, what in (("Change src/session.js first.", "src/session.js"), ("Run `npm test`.", "npm test"), ("It should take 250 ms.", "250"), ("Call saveSettings after that.", "saveSettings"),
                       ("See https://example.com/other.", "https://example.com/other"), ("Use the user_id.", "user_id"), ("Look in lib/a/b.", "lib/a/b")):
        check(f"{text!r}: {what} is made up", agents.odd(text, given) == [what], agents.odd(text, given))
    for text, want in (("```\nFix it now, please.\n```", "Fix it now, please."), ("Here is the message:\n\nFix **all** of it.", "Fix all of it."), ('"Fix the menu."', "Fix the menu."), ("Use 2 ** 3 there.", "Use 2 ** 3 there."), (None, "")):
        check(f"only the message is left of {str(text)[:30]!r}", agents.Agents.tidy(text) == want, agents.Agents.tidy(text))
    check("and no key", KEY not in agents.Agents.tidy(f"Take {KEY} for it."))


def goes():
    """From his words to the chat."""
    W.talk["a1"] = [("user_message", "The login page takes four seconds."), ("assistant_message", "loadSettings() in src/login.js calls the server three times.")]
    a, h, g = made("write the login page thread a proper prompt to make those calls at the same time"); reads = []; ad = a.hub["t3"]; read = ad.read; ad.read = lambda *z, **y: (reads.append(z), read(*z, **y))[1]
    t = time.time(); got = a.serve(dict(FIX, text="make those calls at the same time"), g); check("he hears at once that it is being written", "You see it before it goes out" in got and time.time() - t < 2, got); quiet(a)
    check("he sees all of it, line by line, and which chat it is for", h.cards == [("Send this to Login page in T3 Code", GOOD.split("\n"))], h.cards)
    check("and that is what arrives, to the letter", places() == ["a1"] and GOOD in sent()[0][1], sent())
    asked = h.mind.got[0]; check("the model got his words, and whether the chat is there already: nothing else", len(h.mind.got) == 1 and asked == agents.PROPER + "=== The order ===\nmake those calls at the same time\n\n=== Where it goes ===\nIt goes to a chat that is there already.", asked[-400:])
    check("no chat was read for it", not reads and not any(x in asked for x in ("login.js", "Login page", "lamp-shop", "four seconds")), (reads, asked[-300:]))
    check("it wrote in a conversation of its own, which is over", len(h.owners) == 1 and h.owners[0] is not None and h.over == h.owners, (h.owners, h.over))
    check("then he hears that it is there, and nothing is left to change", "has it" in h.spoken[-1] and not left(a) and "no message here" in then(a, h, g, change="shorter"), h.spoken)
    a, h, g = made("tell the login page thread to make those calls at the same time"); says(lambda: a.serve(dict(act="ask", to=["the login page thread"], text="Make those calls at the same time."), g))
    check("without the word it goes out as he said it, as ever", not h.mind.got and not h.cards and "Make those calls at the same time." in sent()[0][1], (h.cards, sent()))
    a, h, g = made("write the banana thread a proper prompt to fix it"); check("a chat that is not there: he hears it now, and nothing is written", "banana" in says(lambda: a.serve(dict(FIX, to=["the banana thread in T3 Code"]), g)) and not h.mind.got and not a.wording)
    a, h, g = made("write a proper prompt"); check("for whom", "which agent" in says(lambda: a.serve(dict(AGAIN, text="fix it"), g))); check("and what", "what should the agent do" in says(lambda: a.serve(dict(AGAIN, to=["Codex"]), g)))
    a, h, g = made("write the login page and the firefox thread a proper prompt to fix it"); a.serve(dict(FIX, act="send", to=["the login page thread", "the firefox menu thread"]), g); quiet(a)
    check("two of them: one message, shown for each", sorted(places()) == ["a1", "b2"] and len(h.cards) == 2 and len(h.mind.got) == 1, (sent(), h.cards))
    a, h, g = made(ASK); up = threading.Event(); h.mind.first = lambda: up.wait(9); a.serve(FIX, g); got = a.serve(FIX, g); up.set(); quiet(a); check("said twice: one message and one question", "at that message already" in got and len(sent()) == len(h.cards) == 1, (got, h.cards))
    a, h, g = made(ASK, "Fix the form.\n\n  Keep   these\u202e words.\nTell me.\nAnd then stop."); a.serve(FIX, g); quiet(a); check("what goes out is what the card shows, space by space", h.cards[0][1] == ["Fix the form.", "Keep these words.", "Tell me.", "And then stop."] and "\n".join(h.cards[0][1]) in sent()[0][1], (h.cards, sent()))
    a, h, g = made(ASK); a.serve(dict(FIX, text=f"fix it with {KEY}"), g); quiet(a); check("a key in his words goes to nobody", KEY not in f"{h.mind.got} {h.cards} {sent()} {a.draft}")
    for n in (2, 3):
        lines = GOOD.split("\n")[:n]; a, h, g = made(ASK_CODEX, "\n".join(lines), plain=True); a.serve(CODEX); quiet(a); check(f"{n} lines are {n} lines on the card as well", h.cards == [("Send this to " + h.cards[0][0].split(" to ", 1)[1], lines)] and a.hub["codex"].sent[0][1] == "\n".join(lines), (h.cards, a.hub["codex"].sent))
        h.cards.clear(); a.approve("\n".join(lines), "Tidy", "hermes", thread=dict(place="lamp-shop")); a.approve("\n".join(lines), "a new Hermes chat", "hermes", workspace="C:/x"); a.approve("\n".join(lines), "Tidy", "t3", workspace="C:/x"); check("  and for Hermes", len(h.cards) == 3 and all(c[1][-n:] == lines for c in h.cards), h.cards)
    a, h, g = made(ASK_CODEX, plain=True); a.hub["codex"].down = agents.NotOpen("codex: Codex is not open"); a.look(); a.serve(CODEX); quiet(a)
    check("its app is closed: it is written, shown and kept until that is open", len(h.cards) == 1 and [k["text"] for k in a.kept] == [GOOD] and "not open" in h.spoken[-1], (h.cards, a.kept, h.spoken)); check("and his next word does not send it again", not left(a))
    a, h, g = made("write the codex one in tern a proper prompt to fix it"); check("in Tern only his own words count: he hears that", "only pass on your own words" in says(lambda: a.serve(dict(FIX, to=["Codex in Tern"]), g)) and not h.mind.got)


def changes():
    """No, and then?"""
    a, h, g = made(ASK, GOOD, SECOND, yes=False); a.serve(FIX, g); quiet(a); around = a.around()
    check("he says no: nothing goes out, and he can say what is wrong", not sent() and "Say what should be different" in h.spoken[-1], (sent(), h.spoken)); check("the brain knows how to change it, and not what is in it or whom it is for", '"change":' in around and "Keep the session" not in around, around[-700:])
    g.at, g.url = "b2", ""; got = then(a, h, g, change="leave out the session and say that it must not touch the tests"); asked = h.mind.got[-1]
    check("changed: the model gets the message so far and what is wrong with it", "changing" in got and all(x in asked for x in ("=== The message so far ===\n" + GOOD, "must not touch the tests", "=== The order ===\nfix it\n")), asked[-700:])
    check("he sees the new one, and it goes to the same chat", h.cards[-1] == ("Send this to Login page in T3 Code", SECOND.split("\n")) and places() == ["a1"] and SECOND in sent()[0][1], (h.cards, sent()))
    for to in ([], ["the login page thread"]):
        a, h, g = made(ASK, yes=False); a.serve(FIX, g); quiet(a); then(a, h, g, to=to); check(f'"send it after all"{" to that one" * bool(to)}: the very same, and no model is asked', len(h.mind.got) == 1 and places() == ["a1"] and GOOD in sent()[0][1] and len(h.cards) == 2, (sent(), h.cards))
    a, h, g = made(ASK, yes=False); a.serve(FIX, g); quiet(a); h.order = "No, to the Firefox menu thread"; then(a, h, g, to=["the firefox menu thread"]); check('"no, to the Firefox one"', places() == ["b2"], sent())
    for said, to in (("this thread", "this thread"), ("the other thread", "the other thread")):
        a, h, g = made(f"write {said} a proper prompt to fix it", GOOD, SECOND, yes=False, at="a1" if to == "this thread" else "b2"); g.url = ""; want = a.find(to, window=g)["id"]
        h.mind.meanwhile = lambda: setattr(g, "at", "c3"); a.serve(dict(FIX, to=[to]), g); quiet(a); h.mind.meanwhile = None; first = a.names if hasattr(a, "names") else a.draft["names"]; then(a, h, g, change="shorter")
        check(f'"{said}" is the one that he meant when he said it, also for "shorter"', places() == [want] and len(h.cards) == 2 and h.cards[0][0] == h.cards[1][0], (want, sent(), first, h.cards, h.spoken))
    for field, replacement, allowed in (("modelSelection", dict(instanceId="codex-other", model="gpt-6.3"), False),
                                        ("modelSelection", dict(instanceId="codex", model="different"), False),
                                        ("createdAt", t3.iso(20), False), ("lastVisitedAt", t3.iso(1), True)):
        a, h, g = made(ASK, GOOD, SECOND, yes=False); a.serve(FIX, g); quiet(a)
        row = W.threads[0]
        was, row[field] = row[field], replacement
        try:
            then(a, h, g, change="shorter")
            check(f"T3 {field} {replacement}: the same recipient alone can receive the edit",
                  len(h.cards) == 1 + int(allowed) and places() == (["a1"] if allowed else []), (h.cards, sent()))
        finally:
            row[field] = was
    page, other = W.threads[0], t3.thread("other", "Login page", 1, project="p2")          # the same title, somewhere else
    for what, now in (("another chat has its name by then", lambda: W.threads.__setitem__(0, other)), ("it is in another project by then", lambda: page.update(projectId="p2"))):
        for step in ({}, dict(change="shorter"), dict(to=["the login page thread"]), dict(to=["the login page thread in T3 Code"])):
            a, h, g = made(ASK, GOOD, SECOND, yes=False); a.serve(FIX, g); quiet(a); now(); h.order = "Send it to " + step["to"][0] if step.get("to") else "Send it after all"; got = then(a, h, g, **step); check(f"{what}, {step or 'send it after all'}: he hears it, and nothing goes there", "not there any more" in got and not sent() and len(h.cards) == 1, (got, h.cards, sent()))
            got = then(a, h, g); check("  and once more: he is asked which one", "which agent" in got and not sent(), (got, sent())); h.order = "The login page thread"; then(a, h, g, to=["the login page thread"]); check("  he names it: there it goes, and he sees it first", len(sent()) == 1 and len(h.cards) == 2, (sent(), h.cards)); W.threads[0] = page; page["projectId"] = "p1"
        for when in ("while it is written", "while he is asked"):
            a, h, g = made(ASK, GOOD)
            if "asked" in when: h.yes = lambda: now() or True
            else: h.mind.meanwhile = now
            a.serve(FIX, g); quiet(a); check(f"{what}, {when}: it does not go there", not sent() and h.spoken, (sent(), h.cards, h.spoken)); W.threads[0] = page; page["projectId"] = "p1"
    W.threads.append(other); a, h, g = made(ASK, GOOD, yes=False); W.threads.remove(other); a.serve(FIX, g); quiet(a); W.threads.append(other); a.look(); h.order = "The latest login page thread"; then(a, h, g, to=["the latest login page thread"]); check("both are there and he names the other one: it goes there at once", places() == ["other"], (sent(), h.spoken)); W.threads.remove(other)
    a, h, g = made(ASK); h.yes = lambda: setattr(h, "engaged", True); a.serve(FIX, g); quiet(a); check('"no, shorter" is being done already: nobody talks into it', not h.spoken and not sent(), h.spoken)
    a, h, g = made(ASK, GOOD, SECOND); h.yes = lambda: len(h.cards) > 1 or bool(a.serve(dict(AGAIN, change="shorter"), g)); a.serve(FIX, g); quiet(a); check("a yes on the card that a newer one took the place of sends nothing", len(h.cards) == 2 and places() == ["a1"] and SECOND in sent()[0][1], (h.cards, sent()))
    a, h, g = made(ASK, GOOD, SECOND, yes=False); a.serve(FIX, g); quiet(a); up = threading.Event(); h.mind.first = lambda: up.wait(9); h.yes = True; a.serve(dict(AGAIN, change="friendlier"), g); a.serve(dict(AGAIN, change="and leave the tests alone"), g); up.set(); quiet(a); asked = h.mind.got[-1]
    check("a second change while the first one is being made: one message, and it has both", len(h.cards) == 2 and len(sent()) == 1 and "friendlier\nand leave the tests alone" in asked, (h.cards, len(sent()), asked[-300:]))
    a, h, g = made("make it shorter"); check("nothing to change", "no message here" in then(a, h, g, change="shorter"))
    a, h, g = made(ASK, yes=False); a.serve(FIX, g); quiet(a); a.draft["at"] -= 700; check("ten minutes later the brain is not told any more", not left(a)); a.draft["at"] -= 1200; check("and after half an hour it is gone", "what should the agent do" in then(a, h, g))
    a, h, g = made("write codex and the video edit chat in claude a proper prompt to fix the test", plain=True); x, c = a.hub["codex"], a.hub["claude"]; real = c.send; c.send = lambda *_, **__: (_ for _ in ()).throw(agents.ConnectError("claude: no answer"))
    a.serve(dict(CODEX, to=["Codex", "Video edit in Claude"])); quiet(a); c.send = real; check("one of two has it: his next word does not send it there again", len(x.sent) == 1 and "no answer" in h.spoken[-1] and "what should the agent do" in then(a, h, g) and len(x.sent) == 1, (x.sent, h.spoken))
    a, h, g = made(ASK_CODEX, plain=True); x = a.hub["codex"]; real = x.send; x.send = lambda *_, **__: (_ for _ in ()).throw(agents.ConnectError("codex: no answer")); a.serve(CODEX); quiet(a); x.send = real; then(a, h, g); check("nobody has it, because the app did not take it: he can send it after all", len(x.sent) == 1 and x.sent[0][1] == GOOD, (x.sent, h.spoken))


def destinations():
    """A draft uses the same spoken title as a short message, even after the planner shortened it."""
    original = [row["title"] for row in W.threads[:2]]
    try:
        for one, two, names in (("Update", "T3 Code Update", ["Update"]), ("Update", "T3 Code Update", ["T3 Code", "Update"]),
                                ("C", "C++", ["C"]), ("Update 2", "Update 3", ["Update"])):
            W.threads[0]["title"], W.threads[1]["title"] = one, two
            a, h, g = made(f"Write the {two} thread a proper prompt to fix it", at="d4")
            says(lambda: a.serve(dict(FIX, to=names), g)); quiet(a)
            check(f"draft for {two}, heard as {names}, is shown and sent there only",
                  len(h.cards) == 1 and two in h.cards[0][0] and places() == ["b2"], (h.cards, sent()))
    finally:
        W.threads[0]["title"], W.threads[1]["title"] = original
    literal = "Check my Obsidian notes"
    a, h, g = made('Write the login page thread a proper prompt that says "Check my Obsidian notes".', literal, yes=False)
    a.serve(dict(FIX, text=literal), g); quiet(a)
    check("quoted note instructions remain draft text for the named thread until approved",
          len(h.mind.got) == 1 and literal in h.mind.got[0] and h.cards == [(f'Send "{literal}" to Login page in T3 Code', ["Login page"])] and not sent(), (h.cards, sent()))
    then(a, h, g)
    check("the approved instructions go once to the original thread", places() == ["a1"] and literal in sent()[0][1] and len(h.cards) == 2)
    for extra in ({"from": "Claude"}, {"pack": "A separate attachment"}):
        a, h, g = made(ASK)
        got = says(lambda: a.serve(dict(FIX, **extra), g)); quiet(a)
        check("clarify a combined expansion and attachment before drafting", "original message" in got and not h.mind.got and not h.cards and not sent(), got)
    a, h, g = made(ASK, GOOD, SECOND, yes=False)
    a.serve(FIX, g); quiet(a)
    waiting, release = threading.Event(), threading.Event()
    def hold():
        waiting.set()
        assert release.wait(6)
    h.mind.first, h.yes = hold, True
    a.serve(dict(AGAIN, change="leave out the session and do not touch the tests"), g)
    try:
        assert waiting.wait(4)
        says(lambda: a.serve(AGAIN, g))
    finally:
        release.set()
    quiet(a)
    check("send during an edit never reuses the superseded draft",
          len(h.cards) == 2 and places() == ["a1"] and SECOND in sent()[0][1], (h.cards, sent()))


def revisions():
    for label in ('"Check my notes"', '“Keep the green heading”'):
        message = "Show this exact caption " + label
        check("the closing quote belongs to the label", agents.Agents.tidy(message) == message)
    order = "Write the Fix flaky test thread a proper prompt to speed up the form, show me first and wait for my feedback."
    a, h, g = made(order, GOOD, SECOND, plain=True, yes=False)
    a.serve(dict(CODEX, text="Please speed up the form.")); quiet(a)
    check("the writing model receives the spoken constraint but no chat title",
          len(h.mind.got) == 1 and "wait for my feedback" in h.mind.got[0] and "Fix flaky test" not in h.mind.got[0])
    x, c = a.hub["codex"], a.hub["claude"]
    h.order = 'Make it shorter and add the words "Video edit".'
    then(a, h, g, change="make it shorter", to=["Video edit"])
    check("text in quotes cannot reroute an edit", len(h.cards) == 1 and not x.sent and not c.sent)
    from words import order as current_order
    replay = current_order("Send it again", ["user: Open Video edit", "assistant: Done."])
    check("the replay still has the previous name for context", " user: Open Video edit" in replay)
    for h.order, edit in (("Send it after all.", ""), ("Go ahead.", ""), ("Shorter and mention Video edit.", "shorter"), (replay, "")):
        then(a, h, g, change=edit, to=["Video edit"])
        check("no new address from the planner for " + h.order, len(h.cards) == 1 and not x.sent and not c.sent)
    h.order = "No, that is the wrong person."
    answer = then(a, h, g, to=["Codex"])
    check("a rejected recipient needs clarification", "Which chat" in answer and len(h.cards) == 1 and not x.sent)
    h.order = "Send it after all."
    then(a, h, g)
    check("the rejected address cannot carry over", len(h.cards) == 1 and not x.sent and not c.sent)
    h.order = "Send it to Video edit in Claude instead."
    then(a, h, g, yes=False, to=["Video edit in Claude"])
    check("the new recipient gets a separate preview", len(h.cards) == 2 and "Video edit" in h.cards[-1][0] and not c.sent)
    h.order = "Shorter please."
    then(a, h, g, change="shorter")
    check("the approved revision goes to the corrected recipient only",
          len(h.cards) == 3 and not x.sent and [row[:2] for row in c.sent] == [("c3", SECOND)], (h.cards, x.sent, c.sent))
    a, h, g = made(ASK_CODEX, GOOD, plain=True)
    def dispute():
        h.order = "No, wrong thread."
        says(lambda: a.serve(AGAIN))
        return True
    h.yes = dispute
    a.serve(CODEX); quiet(a)
    check("a disputed destination invalidates an answer on the previous card", len(h.cards) == 1 and not a.hub["codex"].sent)
    h.order = "I meant Video edit in Claude."
    then(a, h, g, to=["Video edit in Claude"])
    check("the message stays available to show for the corrected chat", len(h.cards) == 2 and
          [row[:2] for row in a.hub["claude"].sent] == [("c3", GOOD)] and not a.hub["codex"].sent, (h.cards, h.spoken))
    a, h, g = made(ASK_CODEX, GOOD, plain=True, yes=False)
    a.serve(dict(CODEX, text="fix it with " + KEY)); quiet(a)
    check("a declined draft retains no raw key", a.draft and KEY not in str(a.draft) and not a.hub["codex"].sent)
    a, h, g = made("start a new codex chat with a proper prompt to fix the form", GOOD, plain=True)
    a.serve(dict(act="new", proper=True, app="Codex", text="fix the form", title="test " + KEY)); quiet(a)
    check("a supplied title keeps the key out of the new chat and speech", "codex" in a.last and KEY not in str([a.last["codex"][0]["title"], h.spoken]))
    a, h, g = made(ASK_CODEX, MADE_UP, plain=True, yes=False)
    a.serve(CODEX); quiet(a); h.spoken.clear()
    then(a, h, g, yes=False)
    check("another preview warns again without regenerating", len(h.mind.got) == 2 and "src/other.js" in h.spoken[0])
    h.mind.got.clear(); h.spoken.clear()
    then(a, h, g, yes=False, change="shorter")
    check("the model's earlier invented file is still checked and called out", len(h.mind.got) == 2 and "src/other.js" in h.spoken[0])
    then(a, h, g, yes=False, change="use src/other.js after all")
    check("a file the user has now named is allowed", len(h.mind.got) == 3)
    for now in ("x1", "x2"):
        a, h, g = made(ASK_CODEX, GOOD, SECOND, plain=True, yes=False)
        a.serve(CODEX); quiet(a)
        app = a.hub["codex"]
        app.down = agents_test.NotOpen("codex: Codex is not open")
        def reopen():
            app.down = None
            app.rows[0] = (now, *app.rows[0][1:])
        h.mind.meanwhile = reopen
        then(a, h, g, change="shorter")
        if now == "x1":
            check("the same chat reopens during the edit", len(h.cards) == 2 and [x[:2] for x in app.sent] == [("x1", SECOND)])
        else:
            check("a different chat reopens with its name", len(h.cards) == 1 and not app.sent and not a.kept)


def fresh():
    """A new chat, in the project he named."""
    text, folder = "Show the wind too.\nLeave the rain as it is.\nFind out where that belongs.\nTell me how you checked it.", Path(W.projects[1]["workspaceRoot"]); folder.mkdir(parents=True, exist_ok=True); (folder / "forecast.py").write_text("x", "utf-8")
    a, h, g = made(ASK_NEW, text, "Show the wind.\nOnly that.\nFind out where.\nTell me when it is done.", yes=False); a.serve(NEW, g); quiet(a); asked = h.mind.got[0]
    check("the model gets his words and that it is a new chat: not what lies in the folder, nor the project", asked.endswith("=== The order ===\nshow the wind too\n\n=== Where it goes ===\nIt begins a new chat."), asked[-300:]); check("he sees where it goes", h.cards == [("Send this to a new chat in weather notes in T3 Code", text.split("\n"))], h.cards)
    h.said = "no, shorter"; then(a, h, g, change="shorter"); check('"shorter" names no project, and it still begins in the same one', len(sent()) == 1 and sent()[0][0] == "p2" and "Only that." in sent()[0][1], sent())
    a, h, g = made("start a new claude thread in weather notes with a proper prompt to show the wind too", text); g.url = ""; h.mind.meanwhile = lambda: setattr(a, "t3s", lambda *_: False); a.serve(dict(NEW, app="Claude", folder="weather notes"), g); quiet(a); check("T3 Code was in front when he said it and is not any more: it still begins there", len(sent()) == 1 and sent()[0][0] == "p2", (h.cards, h.spoken))
    a, h, g = made("start a new codex chat with a proper prompt to compare two lamps", plain=True); a.serve(dict(act="new", proper=True, app="Codex", text=f"compare two lamps for my desk and say which one is brighter {KEY}")); quiet(a)
    check("in Codex the chat is called what he wanted, and not after the first line of the message", "compare two lamps for my desk and" in h.spoken[-1] and len(h.cards) == 1, h.spoken); check("and the key is nowhere", KEY not in f"{h.spoken} {h.cards} {h.mind.got}")
    a, h, g = made("start a new thread in the banana project with a proper prompt to fix it"); got = says(lambda: a.serve(dict(NEW, folder="banana"), g)); check("a project that is not there: he hears it before anything is written", "no project 'banana'" in got and not h.mind.got, got)
    a, h, g = made("start a new claude chat with a proper prompt to fix it", plain=True); check("an app that cannot start one: the same", "only" in says(lambda: a.serve(dict(NEW, app="Claude"))) and not h.mind.got)
    a, h, g = made(ASK_NEW, text); h.yes = lambda: hide("weather notes") or True; a.serve(NEW, g); quiet(a); shown(); check("the project is private by the time he says yes: nothing goes there", len(h.cards) == 1 and not sent(), (h.cards, sent()))


def wrong():
    """What can go wrong while it is written, or while he looks at it."""
    a, h, g = made(ASK, MADE_UP, "Fix it, find out where, and tell me."); a.serve(FIX, g); quiet(a); check("a file that he did not name: it is written once more, without", len(h.mind.got) == 2 and "src/other.js. Write the message again" in h.mind.got[1] and len(sent()) == 1 and "other.js" not in sent()[0][1], (h.mind.got[-1][-200:], sent()))
    a, h, g = made(ASK, MADE_UP); a.serve(FIX, g); quiet(a); check("still there: he hears where to look", "src/other.js" in h.spoken[0] and "did not say that" in h.spoken[0] and len(h.mind.got) == 2, h.spoken)
    for text, why in ((agents.ConnectError("claude: no answer"), "no answer"), (RuntimeError("x"), "nothing was sent"), ("Ok.", "nothing was sent")):
        a, h, g = made(ASK, text); a.serve(FIX, g); quiet(a); check(f"the model {'says ' + text if isinstance(text, str) else 'fails'}: he hears it, and nothing goes out", why in h.spoken[-1] and not sent() and not h.cards and h.over == h.owners, h.spoken)
    lets = dict(stop=lambda a: a.stop(), letgo=lambda a: a.letgo(), forget=lambda a: a.forget(time.time() - 60), private=lambda a: hide("Login"), closed=lambda a: hide("T3 Code"))
    for what, now in lets.items():
        for when in ("before the model gets it", "while it is written", "before it is written once more", "while he is asked"):
            a, h, g = made(ASK, *([MADE_UP] if "once" in when else [GOOD]))
            if "gets" in when: h.mind.first = lambda: now(a)
            elif "asked" in when: h.yes = lambda: now(a) or True
            else: h.mind.meanwhile = lambda: now(a)
            a.serve(FIX, g); quiet(a); check(f"{what} {when}: it does not go out", not sent() and len(h.cards) == ("asked" in when), (sent(), h.cards, h.spoken))
            what in ("stop", "forget") and check("  and nothing of it is left", not left(a) and not a.draft, a.draft); shown()
    for step in ({}, dict(change="shorter")):
        a, h, g = made("write this thread a proper prompt to fix it", yes=False); g.url = ""; a.serve(dict(FIX, to=["this thread"]), g); quiet(a); n, cards = len(h.mind.got), len(h.cards); hide("Login"); told = a.around(); got = then(a, h, g, **step); shown()
        check("private since he said no: it goes nowhere, and its name is not said", not sent() and "Login" not in told + got + str(h.spoken[1:]) and (len(h.mind.got), len(h.cards)) == (n, cards), (told[-300:], got, h.spoken))
    a, h, g = made(ASK); h.yes = lambda: W.threads.pop(0) and True; first = W.threads[0]; a.serve(FIX, g); quiet(a); W.threads.insert(0, first); check("that chat is gone by the time he says yes: he hears it", not sent() and len(h.cards) == 1 and h.spoken, h.spoken)
    a, h, g = made(ASK, yes=False); a.serve(FIX, g); quiet(a); a.forget(time.time() + 1); check("forgotten is only what was from then on", bool(a.draft)); a.forget(0); check("and all of it with the rest", a.draft is None and not left(a))
    for flag in ("TRUE", ["true"], 1, "false", False, None, "no"):
        his = "Fix the login without changing the layout."; a, h, g = made(f"tell codex to {his}", his, plain=True); a.serve(dict(CODEX, text=his, proper=flag)); quiet(a); proper = flag in ("TRUE", 1) or flag == ["true"]
        check(f"proper={flag!r}: it is {'written and shown, also if the model only repeats him' if proper else 'sent as he said it'}", len(h.mind.got) == len(h.cards) == proper and len(a.hub["codex"].sent) == 1, (h.mind.got, h.cards))
    a = agents_test.made()[0]; check("what a model at home carries stays short", len(a.SHORT) < 1000 and "proper prompt" in a.SHORT, len(a.SHORT)); check("and it gets the rest when he asks for one", all(a.WHEN.search(x) for x in ("write codex a proper prompt to fix the menu", "turn that into a good prompt for the login thread", "give it detailed instructions")))
    check("while it is written there is something to stop", not a.summing() and (a.wording.update({1: 1}), a.summing())[1] and (a.letgo(), not a.summing())[1])


def real(use):
    """The real model. A person reads what it writes."""
    import host, parts
    parts.NOW = parts.read("none"); parts.NOW["brain"]["use"] = use
    for act, said, text in (("ask", "write the login page thread a proper prompt to make those calls run at the same time but don't break the session thing", "make those calls run at the same time but don't break the session thing"),
                            ("ask", "give the login page thread a detailed prompt, is it worth caching the settings", "is it worth caching the settings"), ("new", "start a new thread in lamp shop with a proper prompt to clean up the prices", "clean up the prices")):
        a, h, g = made(said, yes=False); h.brain = lambda kind="fast", whose=None: host.Mind("brain"); t = time.time(); a.serve(dict(act=act, proper=True, text=text, **(dict(app="T3 Code", folder="lamp-shop") if act == "new" else dict(to=["the login page thread"]))), g); until(lambda: h.cards, 90)
        print(f"--- {said}\n" + "\n".join([h.cards[0][0], *h.cards[0][1]] if h.cards else h.spoken) + f"\n    ({time.time() - t:.1f} s; {h.spoken[:1]})\n", flush=True); quiet(a)


if __name__ == "__main__":
    t3.T.subprocess = SimpleNamespace(run=command, Popen=lambda *_, **__: None, DEVNULL=subprocess.DEVNULL, TimeoutExpired=subprocess.TimeoutExpired)
    server = ThreadingHTTPServer(("127.0.0.1", 0), t3.Server); threading.Thread(target=server.serve_forever, daemon=True).start()
    for p in W.projects: p["workspaceRoot"] = str(t3.HOME / "code" / Path(p["workspaceRoot"]).name)
    t3.home(server.server_address[1])
    if sys.argv[1:]: real(sys.argv[1]); sys.stdout.flush(); os._exit(0)
    for part in [f for f in (words, goes, changes, revisions, destinations, fresh, wrong) if f.__name__ in os.environ.get("ONLY", f.__name__)]: part()
    print("prompt: " + (f"{len(BAD)} bad: {BAD}" if BAD else "all good") + f", after {time.time() - START:.0f} s"); sys.stdout.flush(); os._exit(bool(BAD))
