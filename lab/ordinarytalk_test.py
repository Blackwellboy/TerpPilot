"""Ordinary talk while the hands-free parts listen: 150 things that are no command for them, each of them also cut off behind every word, because a phrase is tried while he is still talking.

    python lab/ordinarytalk_test.py

A whole one gives nothing. Half of one may be a real command ("next window" of "next window seat"): then it has to wait for the rest, more=True, unless it only reads something or is as harmless as in HARMLESS.
"""
from here import LAB, ROOT
import importlib, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import host, reflex, scrolls
bad, PARTS = [], "pointer digits barsize ease dwell spelling scrolls retouch headings keys menuing formfill windowing unhurried".split()


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else f"| {str(more)[:4000]}", flush=True); ok or bad.append(what)


# ---- stand-ins: a shop in a browser, and a host that does nothing ---------------------------------
def row(i, role, label): return dict(id=i, role=role, label=label, value=None, web=True, enabled=True, selected=None, at=[0, 0, 9, 9])


class Page:
    at, url, title, app, painted, hasty, blind, tabs, labels = dict(window_id=1), "https://example.com/shop", "Shop", "chrome.exe", None, True, False, [], []
    body = [row(1, "Edit", "Search"), row(2, "Button", "Share")]; rows = {r["id"]: r for r in body}
    def tap(self): pass
    def read(self): return self


class Any:
    """Answers everything with nothing."""
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        return Any()
    def __call__(self, *a, **k): return None
    def __bool__(self): return False
    def __iter__(self): return iter(())


class Host(Any):
    data, desktop, addons, asked, said = Path(tempfile.mkdtemp()), Fake(current=Page, running=lambda n: None), {}, "", ""
    terppilot = Fake(guest=None, open=False)
    def screens(self): return [dict(id=0, x=0, y=0, w=1920, h=1080, scale=1, main=True)]


H = Host(); H.addons = {n: getattr(importlib.import_module(n), host.ADDONS[n])(H) for n in PARTS}


def warm():
    """Right after a scroll, a move of the mouse and a list of windows: then "more" and "a bit" mean something."""
    a = H.addons; a["scrolls"].last = scrolls.Last(1, dict(way="down", pages=1), time.time()); a["pointer"].spoken = time.monotonic(); a["windowing"].at, a["windowing"].told_ = time.time(), ["Shop", "Mail", "Notes"]


def hits(text):
    """What each part makes of it, all of them and not only the first."""
    H.asked = reflex.smooth(text)
    return {n: s for n, a in H.addons.items() if (s := a.quick(H.asked if getattr(a, "WHOLE", False) else reflex.plain(H.asked), Page()))}


TALK = [
    "I clicked it twice already", "a bit more time would help", "a lot more expensive than last year", "again and again", "back a bit in time", "be more patient with your brother", "bring it to the front door",
    "check that he is home", "click and collect at the store", "click five times and nothing happened", "click here to subscribe is what he said", "click that subscribe button",
    "click when I rest the mouse is a nice idea", "click with people easily", "close the window it's cold", "copy that captain", "cut that out", "d n a test",
    "delete the first word of the title in the email to Sam", "delete the last word of the second verse", "did you press enter", "do you see the next button", "don't delete the last word",
    "double click on the icon to begin he says", "drag it out", "drag race tonight", "drag this out any longer", "drop me at the station", "escape from New York is a great movie", "give me a moment",
    "give me more time", "go back to the hotel idea", "go for number two", "go to the end of the video and tell me", "go to the next window and ask for the forms",
    "go to the section about refunds and tell me how long it takes", "grid is down in Texas", "hit enter magazine for the review", "hit the ground running", "hit the space station with a laser",
    "how do I make the text bigger", "how many headings should an essay have", "how many links are in the chain", "if you press escape it closes", "is the box ticked", "is the window open",
    "is there a shortcut for paste", "keep moving the goalposts", "keep scrolling through my life", "keyboard for my son", "last heading we had was better", "last section of the train",
    "last window we had fixed was in the kitchen", "list all the buttons in the game controller", "list links between the two companies", "list the buttons on that jacket",
    "list the headings of the article and say which is best", "list the regions of Italy", "list the tables we booked", "list the windows we need to replace", "make everything bigger for my grandma",
    "make the bar bigger so more people fit in", "make the mouse bigger than the cat in the picture", "make the window bigger in the plan of the house", "make the window smaller in the drawing",
    "make yourself bigger when you see a bear", "maybe the first one", "mouse left some droppings", "mouse up in the attic", "move the mouse cage to the left corner of the room", "much more than I wanted",
    "narrator on the audiobook is great", "next heading for the south", "next link in the chain", "next section of the exam is hard", "next window seat", "next window seat on the plane please", "not the first one",
    "number four on the list", "number one song in Germany", "numbers on the board", "one more", "page down the hall for doctor Smith", "paste is what kids eat", "press delete on his account only when he agrees",
    "press down on the wound until the ambulance comes", "press enter after you have checked the address", "press enter was all the manual said", "press escape rooms are getting popular here",
    "press for the election", "press space for the magazine is sold out", "press tab is not what I meant", "press up challenge starts on Monday", "previous section was easier", "previous window was cheaper",
    "read everything about the case", "read the first column of the report by Smith", "read the section on fees and tell me what I pay", "read the table of contents and tell me what to skip", "rest of the day off",
    "restore the window frames", "right click is broken on my mouse", "same again please bartender", "save me a seat", "select all that apply was the question on the exam",
    "select everything I need for the trip and put it in a list", "select the best laptop from these", "select the first paragraph and translate it to German", "select the last sentence and make it friendlier",
    "select the line that sounds the least angry", "select the paragraph about pricing and tell me if it is right", "select the word that fits best in this sentence", "seven is my lucky number",
    "she said go to the next page", "should I click it", "show me the grid of prices", "show numbers from last year", "show the numbers to my boss", "shut all the windows it is raining",
    "snap left my phone yesterday", "spell it out", "spell that out for me", "start menu for the wedding is soup", "sticky keys on my piano", "swap shifts with Tom", "switch windows in the kitchen",
    "that's too far to drive", "the enter key is stuck", "the grid is overloaded", "tick the boxes he said and you get the job", "too far for me to walk", "too fast for me",
    "turn off the animations in the app I am writing", "turn on the narrator voice in the video game", "two more beers", "u s elections are next week", "undo the damage somehow", "up a bit late yesterday",
    "what apps are open source", "what are the options for lunch", "what buttons does the controller have", "what headings would you use", "what is wrong with this sentence",
    "what links are there between smoking and cancer", "what links the two murders", "what windows are open in the house", "what's in this section of the law", "what's on the menu tonight",
    "where is the mouse in the house", "where is the pointer in this C code"]
# shown, read out, copied, or a step to the next heading: he loses nothing by it, and says some of them ten times in a row
HARMLESS = {"copy that", "select all", "select everything", "start menu", "restore the window", "numbers on", "show numbers", "show the numbers", "grid", "the grid", "show me the grid", "next section", "last section", "previous section", "next link"}
WAITS = {"scroll right": "a bit", "scroll left": "all the way", "scroll half a page": "up", "scroll two pages": "back", "scroll the sidebar down": "three pages", "press tab": "three times", "press shift tab": "twice", "press control z": "three times", "hit the up arrow": "four times",
         "next heading": "level two", "read the section": "about refunds", "list the links": "in this section", "select the last word": "of the line", "select the first sentence": "of the last paragraph", "delete the last word": "of the title", "put the cursor at the end": "of the line",
         "cut that": "out", "spell that": "word", "next window": "seat", "close all windows": "but this one", "make the bar bigger": "than that", "turn on the narrator": "voice in the game", "be more patient": "with him", "what apps are open": "source", "tick the box": "about marketing", "where am I": "going with this"}
DONE = ["scroll right a bit", "scroll up half a page", "press tab three times", "press shift tab twice", "next heading level two", "next section", "list the links in this section", "select all", "press control s", "spell that word", "make the window a bit bigger", "unselect"]


def main():
    check("150 different ones", len(set(TALK)) == len(TALK) == 150, len(set(TALK)))
    for t in TALK:
        got = hits(t); check(f"nothing: {t}", not got, got)
    early = {}
    for t in TALK:
        said = t.split()
        for i in range(1, len(said)):
            for n, s in hits(" ".join(said[:i])).items():
                s.get("more") or early.setdefault(" ".join(said[:i]), (n, s))
    check("half of one waits for the rest", set(early) <= HARMLESS, {k: v for k, v in early.items() if k not in HARMLESS})
    check("and none of the exceptions is out of date", HARMLESS <= set(early), HARMLESS - set(early))
    for t, rest in WAITS.items():
        got = hits(t); check(f"{t} ... {rest}", got and all(s.get("more") for s in got.values()), got)
    for t in DONE:
        got = hits(t); check(f"at once: {t}", got and not any(s.get("more") for s in got.values()), got)
    got = hits("tick the box"); check("the box is the one with the keyboard, and none that is called The", got["formfill"].get("name") is None and hits("tick the newsletter box")["formfill"]["name"] == "newsletter", got)
    warm(); check("more, after a scroll and a list", {"scrolls", "windowing", "pointer"} <= set(hits("more")), hits("more"))
    for t in ("no more", "no more, thanks"): check(f"nothing: {t}", not (got := hits(t)), got)
    for t in ("more wine please", "a bit more salt", "too much salt in this", "again with the excuses", "up a bit late yesterday", "the other way round is better"): check(f"nothing, although it is warm: {t}", not (got := hits(t)), got)


main()
print("all good" if not bad else f"{len(bad)} bad: {bad}"); sys.exit(bool(bad))
