"""The keyboard by voice: which words are keys and which are not, what is asked, how often it is pressed and when it stops by itself. Made-up windows; the planner and its rules are the real ones.

    python lab/keys_test.py
"""
from here import LAB, ROOT
import sys, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import chords, disguise, gaming, host as hosting, keys, page, pilot, reflex, tongue, words
bad = []


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else f"| {str(more)[:500]}", flush=True)
    bad.append(what) if not ok else None


for said in ("press control plus plus s", "press control and and s", "press control and plus s"):
    check(said + " is not a shortcut", keys.read(said) is None)
for said, want in (("press control plus plus", "ctrl+plus"), ("press control plus s", "ctrl+s")):
    check(said, (keys.read(said) or {}).get("keys") == want)


class Page:
    """A browser page that writes down what was pressed. does(key) is what the page makes of it."""
    tabs, options, snapshot, old, painted, sight, blind, canvas, labels, hasty, asks, menus = [], {}, 1, False, {}, None, False, None, [], False, "", []

    def __init__(self, *rows, does=None, url="https://shop.example/", app="chrome.exe", title="Practice"):
        self.rows = {i: dict(dict(id=i, role="Button", label="", value="", selected=None, enabled=True, focused=False, hint="", is_password=False, at=(0, 40 * i, 200, 40 * i + 30)), **r) for i, r in enumerate(rows, 1)}
        self.title, self.url, self.app, self.at, self.did, self.does = title, url, app, dict(pid=1, window_id=7), [], does or (lambda k: None)
    body = property(lambda s: list(s.rows.values()))
    text = property(lambda s: "\n".join(f"{r['label']}\n{r['value']}" for r in s.body))
    def read(self): return self
    recent = steady = filled = glance = settle = read
    def cursor(self): return next((r for r in self.body if r["focused"]), None)
    def value_of(self, r): return str(r["value"])
    def typing(self): return self.cursor()
    def pictures(self, r): return 0
    def says(self, r, text): return str(r["value"]), ""
    def picking(self): return []
    def around(self, id): return "", False
    def named(self, r): return r["label"]
    def signature(self, step): return [(r["label"], r["value"], r["focused"]) for r in self.body]
    def describe(self): return repr(self.signature(None))
    def tap(self, *a): self.did.append("tap")
    def key(self, k): self.did.append(k); self.does(k)
    chord = key
    def on(self, n): [r.update(focused=i == n) for i, r in self.rows.items()]


class App(Page):
    """A normal window: keys go through the driver, shortcuts through chords.py."""
    tap = property(lambda s: (_ for _ in ()).throw(AttributeError("tap")))


class Desk:
    front = 7
    def look(self): pass
    def __getattr__(self, name): raise AttributeError(name)


WIN = dict(there=1, usable=1, clip=1, focus=70, title="Notes")
fake = Fake(IsWindow=lambda h: WIN["there"], IsWindowEnabled=lambda h: WIN["usable"], GetClipboardSequenceNumber=lambda: WIN["clip"])
keys.u = fake
keys.native = Fake(kind=lambda h: "Edit" if h == 70 and WIN.get("edit") else "Frame", title=lambda h: WIN["title"], popups=lambda h: [9], message=lambda h: ("Save changes to Notes?", ["Yes", "No"]))
keys.chords.focus = lambda hwnd: WIN["focus"]
gaming.closed = lambda hwnd: WIN.get("closed", "")


class Rig:
    """The planner with this one add-on, and somebody who answers. No model: whatever would go to one is a failure here."""
    def __init__(self, window, yes=True):
        WIN.update(there=1, usable=1, clip=1, focus=70, title="Notes", edit=0, closed=""); self.window, self.asked, self.cards, self.yes, self.desk = window, [], [], yes, Desk(); self.desk.front = 7
        class Driver:
            def call(me, what, **k):
                name = "+".join(k["keys"]) if "keys" in k else str(k.get("key") or what); window.did.append(name); window.does(name); return dict(ok=True, ms=1, text="", data={}, back=None)
        L = self.L = pilot.TerpPilot(Driver(), Fake(ask=None, drop=lambda: True), self.approve)
        host = Fake(terppilot=L, desktop=self.desk, said="", draw=Fake(touch=lambda *a, **k: None, untouch=lambda: None), system=Fake(selected=lambda w: "all of it")); it = self.it = keys.Keys(host)
        host.quick, host.owner = (lambda t, w: it.quick(reflex.plain(t), w)), lambda do: it if do == "keyboard" else None; L.host = host
    def approve(self, what, chosen=()): self.asked.append(what); self.cards.append(dict(self.L.card)); return self.yes() if callable(self.yes) else self.yes
    def __call__(self, said):
        self.asked.clear(); self.cards.clear(); self.window.did.clear()
        r = self.L.run(said, self.window, 2, self.desk, quick=True) or dict(status="to the brain", say=""); r["did"] = list(self.window.did); return r


def chord(window, key, box=None, agreed=lambda: True):          # what chords.press does in a real program is tried in chords_test.py
    if not agreed(): raise ValueError(chords.MOVED)
    window.did.append(key); return window.does(key)
chords.press, chords.says = chord, lambda hwnd, k: MENU.get(k)
MENU = {}
see = lambda r, *more: (r["status"], r["say"], r["did"], *more)


# ---- 1. the words -------------------------------------------------------------------------------------------------------------------
it, shop, box = keys.Keys(Fake()), Page(dict(label="Share"), dict(label="Open")), Page(dict(role="Edit", label="Message", focused=True, value="hi"), dict(label="Delete"), dict(label="Enter"))
q = lambda text, window=shop: it.quick(reflex.plain(text), window) or {}
got = lambda text, window=shop: (q(text, window).get("keys"), q(text, window).get("times"))
for said, want in {"Press enter.": ("enter", 1), "hit enter please": ("enter", 1), "can you press enter": ("enter", 1), "press return": ("enter", 1), "press the enter key": ("enter", 1), "click enter": ("enter", 1), "press tab three times": ("tab", 3), "tab three times": ("tab", 3), "press tab tab tab": ("tab", 3),
                   "hit the down arrow five times": ("down", 5), "press down": ("down", 1), "press arrow up twice": ("up", 2), "down arrow": ("down", 1), "press Ctrl+Shift+T": ("ctrl+shift+t", 1), "press control shift t": ("ctrl+shift+t", 1), "press control shift tea": ("ctrl+shift+t", 1), "press shift control t": ("ctrl+shift+t", 1),
                   "press control and k": ("ctrl+k", 1), "press Ctrl Plus": ("ctrl+plus", 1), "Press Alt F4.": ("alt+f4", 1), "press alt f four": ("alt+f4", 1), "press f 5": ("f5", 1), "press f eleven": ("f11", 1), "press escape": ("escape", 1), "escape": ("escape", 1), "Page down three times": ("pagedown", 3),
                   "press page up": ("pageup", 1), "backspace": ("backspace", 1), "press backspace twenty five times": ("backspace", 25), "shift tab": ("shift+tab", 1), "press shift tab four times": ("shift+tab", 4), "press space": ("space", 1), "press the home key": ("home", 1), "press control home": ("ctrl+home", 1),
                   "press the letter j": ("j", 1), "press the k key": ("k", 1), "press control zero": ("ctrl+0", 1), "press tab a couple of times": ("tab", 2), "press tab to times": ("tab", 2), "press delete": ("delete", 1), "control w": ("ctrl+w", 1), "press shift delete": ("shift+delete", 1)}.items():
    check(f"{said} is {want}", got(said) == want, q(said))
for said, act in {"undo": "undo", "Redo.": "redo", "select all": "all", "select everything": "all", "copy that": "copy", "copy": "copy", "copy the selected text": "copy", "paste": "paste", "paste it here": "paste", "cut that": "cut", "undo my typing": "undo", "press control c": "copy", "press ctrl v": "paste"}.items():
    check(f"{said} is {act}", q(said).get("act") == act, q(said))
note = App(dict(role="Document", label="Text", focused=True), app="notes.exe"); term = App(app="WindowsTerminal.exe")
for said in ("save", "save the file", "save my work", "press control s"): check(f"{said} is save in a program", q(said, note).get("act") == "save", q(said, note))
for said in ("press", "press the", "press a", "press y", "press 5", "press on", "press play", "press pause", "press save", "press send", "press the red button", "press the enter button", "press enter to continue", "press any key", "one key", "two key", "the one key", "press a key", "press enter and then tab", "press tab and enter", "press end call",
             "hit the road", "hit me up", "hit home", "hit the lights", "tap the first mail", "tap in", "enter", "enter the room", "tab", "space", "delete", "delete that", "delete it", "return", "home", "the end", "end", "up", "up three times", "down", "I told you three times", "three times", "try it three times", "page down", "page up",
             "scroll down three times", "page three", "control", "control the volume", "control panel", "open control panel", "shift", "shift a", "press shift a", "alt", "option b", "press control", "press shift", "press alt tab", "press control alt delete", "press the windows key", "press windows d", "f five", "press f 30",
             "escape from tarkov", "how do I escape this", "the escape", "copy the link", "copy that link", "copy this page into a note", "paste the address in the search box", "cut it out", "cut", "cut the video", "cut it", "save that", "save it", "save it as budget", "save me", "save 20 percent", "undo that", "undo everything",
             "undo the last three", "redo that", "select all the mails from Tom", "select all my photos", "mark all as read", "mark everything", "don't press enter", "never press enter", "should I press enter", "I press enter", "he pressed enter", "why press tab three times", "press tab zero times", "press tab many times", "click left", "click right",
             "click home", "press enter if it asks", "tab three", "backspace key is broken", "", "press control control c"):
    check(f"no key: {said!r}", not q(said), q(said))
check("save on a page is left alone: ctrl+s would save the page itself", not q("save") and q("press control s").get("act") == "press", q("press control s"))
check("nothing of it ends what runs in a terminal", not any(q(x, term) for x in ("copy that", "undo", "select all", "cut that", "save")) and q("paste", term) and q("press control c", term).get("act") == "press", q("press control c", term))
check("press tab waits for the three times, press control k for nothing", q("press tab").get("more") and q("control k").get("more") and not q("press control k").get("more") and not q("press tab twice").get("more"))
check("no window, no key", it.quick("press enter", None) is None)
check("a press heard twice is one, and another number is another one", words.same_request("press enter", "Press Enter.") and not words.same_request("press tab three times", "press tab five times"))

# a button called Enter
gate = Page(dict(label="Enter"), dict(label="Leave")); check("a page with a button Enter: that is meant", not q("press enter", gate) and not q("click enter", gate)); check("but the key, when he says key", got("press the enter key", gate) == ("enter", 1))
check("in a text box it is the key", got("press enter", box) == ("enter", 1) and got("press delete", box) == ("delete", 1)); check("unless he clicks it", not q("click enter", box))
row = Page(dict(label="Delete"), dict(role="ListItem", label="Mail")); check("Delete on a page is the button, twice is the key", not q("press delete", row) and got("press delete twice", row) == ("delete", 2)); check("home in a text box is the key", got("press home", box) == ("home", 1))
check("a box of its own for all of a list is that box", not q("select all", Page(dict(role="Button", label="Select all"))))
heard = Fake(kind="menu", names=["Open", "Delete"], holds=lambda w: True); it.host.addons = dict(menuing=Fake(now=heard)); plain = Page(dict(role="ListItem", label="Mail"))
check("Delete in a menu that was just read out is that entry", not q("press delete", plain) and got("press the delete key", plain) == ("delete", 1) and got("press enter", plain) == ("enter", 1)); heard.holds = lambda w: False; check("until that menu is over", got("press delete", plain) == ("delete", 1)); it.host.addons = {}
hit = reflex.find("press enter", gate); check("and it is found by the usual way", hit and hit.kind == "click" and hit.name == "Enter", hit)
for c, said in dict(de="Drück Enter", es="pulsa enter").items():
    if c in tongue.ALL: tongue.use(c); check(f"{c}: {said}", got(tongue.en(said)) == ("enter", 1), tongue.en(said)); tongue.use("en")

# ---- 2. pressing, and what is told ------------------------------------------------------------------------------------------------------
form = lambda **k: Page(dict(role="Edit", label="Name", focused=True), dict(role="Edit", label="Town"), dict(role="Button", label="Next"), dict(role="Button", label="Delete account"), **k)
p = form(); p.does = lambda k: k == "tab" and p.on(min(4, next(i for i, r in p.rows.items() if r["focused"]) + 1)); g = Rig(p); r = g("press tab twice")
check("tab twice, and where it is now", r["did"] == ["tab"] * 2 and r["status"] == "done" and r["say"] == "Pressed Tab twice. Now on Next, a button." and not g.asked, see(r, g.asked))
p = form(); r = Rig(p)("press escape"); check("nothing happened, and it says so", r["did"] == ["escape"] and "nothing that I can see changed" in r["say"], see(r))
p = Page(dict(role="Edit", label="Text", focused=True, value="abc")); r = Rig(p)("press the left arrow twice"); check("in a text nobody sees the cursor move, so nothing is claimed", r["say"] == "Pressed the left arrow twice.", see(r))
p = form(); r = Rig(p)("press down 60 times"); check("not without end", not r["did"] and "50 times at most" in r["say"], see(r)); r = Rig(p)("press backspace 30 times"); check("and fewer of those that change something", not r["did"] and "20 times at most" in r["say"], see(r))
a = App(dict(role="Document", label="Text", focused=True), app="notes.exe"); g = Rig(a); r = g("press down three times"); check("in a program too", r["did"] == ["down"] * 3 and r["say"] == "Pressed the down arrow 3 times.", see(r))
a.does = lambda k: f"{k} {chords.UNKNOWN}"; r = g("press control k"); check("a shortcut that the program may not know: told in plain words", r["did"] == ["ctrl+k"] and r["say"] == "I sent Control K, but nothing that I can see changed." and not g.L.unseen, see(r))

# ---- 3. what is asked, and once -------------------------------------------------------------------------------------------------------------
chat = lambda **k: Page(dict(role="Edit", label="Message Tom", focused=True, value="see you at noon"), **k)
p = chat(); g = Rig(p, False); r = g("press enter"); check("enter in a message asks with the message, and a no presses nothing", len(g.asked) == 1 and "see you at noon" in g.asked[0] and not r["did"] and r["status"] == "declined", see(r, g.asked))
p = chat(); p.does = lambda k: p.rows[1].update(value=""); g = Rig(p); r = g("press enter"); check("and is pressed after a yes", len(g.asked) == 1 and r["did"] == ["enter"] and r["say"] == "Pressed Enter.", see(r, g.asked))
p = chat(); p.does = lambda k: p.rows[1].update(value=""); g = Rig(p); r = g("press enter three times"); check("three enters are one question, and the second message would be another one", len(g.asked) == 1 and g.asked[0].endswith(", 3 times") and r["did"] == ["enter"] and "then stopped" in r["say"], see(r, g.asked))
p = form(); p.on(4); g = Rig(p, False); r = g("press enter"); check("enter on Delete account asks", len(g.asked) == 1 and "Delete account" in g.asked[0] and not r["did"], see(r, g.asked)); r = g("press space"); check("and so does the space bar", len(g.asked) == 1 and not r["did"], see(r, g.asked))
p = form(); p.on(0); g = Rig(p, False); r = g("press delete twice"); check("delete outside of a box asks", g.asked == ["Press delete, 2 times"] and not r["did"], see(r, g.asked)); check("the card has the number too", g.cards[0]["what"] == g.asked[0], g.cards)
a = App(dict(role="ListItem", label="report.docx", selected=True), app="explorer.exe")
for said, what in {"press enter": "enter", "press alt f4": "alt+f4", "press shift delete": "shift+delete", "press backspace": "backspace", "press control enter": "enter", "press alt d": "alt+d"}.items():
    g = Rig(a, False); r = g(said); check(f"{said} asks in a program", len(g.asked) == 1 and what in g.asked[0] and not r["did"] and r["status"] == "declined", see(r, g.asked))
MENU["ctrl+k"] = ["Edit", "Delete line"]; g = Rig(a, False); r = g("press control k"); check("what the program's own menu calls Delete asks under any key", len(g.asked) == 1 and "Delete line" in g.asked[0] and not r["did"], see(r, g.asked)); MENU.clear()
note = lambda **k: App(dict(role="Document", label="Text", focused=True), app="notes.exe", **k)
a = note(); g = Rig(a); r = g("press backspace five times"); check("five are one question", g.asked == ["Press backspace, 5 times"] and r["did"] == ["backspace"] * 5 and r["say"] == "Pressed Backspace 5 times.", see(r, g.asked)); check("the way to ask is put back afterwards", g.L.approve == g.approve)
t = App(dict(role="Document", label="Text"), app="WindowsTerminal.exe"); g = Rig(t, False); r = g("press enter"); check("in a terminal it asks", len(g.asked) == 1 and not r["did"], see(r, g.asked))
p = Page(dict(role="Edit", label="Password", focused=True, is_password=True)); g = Rig(p, False); r = g("press enter"); check("enter in a password box asks", len(g.asked) == 1 and not r["did"], see(r, g.asked)); r = g("paste"); check("and nothing is pasted there", not r["did"], see(r)); r = g("press the letter x"); check("or written", not r["did"], see(r))
p = form(); g = Rig(p, False); r = g("press alt f4"); check("alt f4 asks on a page as well", g.asked == ["Press alt+f4"] and not r["did"], see(r, g.asked))
p = form(); g = Rig(p); WIN["closed"] = gaming.GAME; r = g("press space three times"); check("never in a game", not r["did"] and r["status"] != "done", see(r)); WIN["closed"] = ""

# ---- 4. it stops by itself ------------------------------------------------------------------------------------------------------------------------
class Count:
    def __init__(self, n, then): self.n, self.then = n, then
    def __call__(self, k):
        self.n -= 1
        if not self.n: self.then()
a = note(); g = Rig(a); a.does = Count(2, lambda: WIN.update(focus=71)); r = g("press backspace five times"); check("the cursor went somewhere else: no further one", r["did"] == ["backspace"] * 2 and r["say"] == "Pressed Backspace twice, then stopped: the cursor is somewhere else now.", see(r))
a = note(); g = Rig(a); a.does = Count(1, lambda: a.rows[1].update(role="Button", label="Delete all")); r = g("press enter five times"); check("another control has it", r["did"] == ["enter"] and "Pressed Enter once, then stopped" in r["say"], see(r))
a = note(); g = Rig(a); a.does = Count(2, lambda: setattr(g.desk, "front", 8)); r = g("press down five times"); check("another window in front", r["did"] == ["down"] * 2 and "another window" in r["say"], see(r))
a = note(); g = Rig(a); a.does = Count(1, lambda: WIN.update(usable=0)); r = g("press control w three times"); check("a message in front", r["did"] == ["ctrl+w"] and "a message came up" in r["say"], see(r))
a = note(); g = Rig(a); a.does = Count(1, lambda: WIN.update(there=0)); r = g("press alt f4 three times"); check("the window is gone", r["did"] == ["alt+f4"] and "the window is closed" in r["say"] and len(g.asked) == 1, see(r))
a = note(); g = Rig(a); a.does = lambda k: WIN.update(usable=0); r = g("press alt f4"); check("what the program asks then is read out", r["say"] == "Pressed Alt F4. Now it asks: Save changes to Notes?", see(r))
p = form(); g = Rig(p); p.does = Count(1, lambda: setattr(p, "url", "https://shop.example/paid")); p.on(3); r = g("press enter four times"); check("another page: no second enter", r["did"] == ["enter"], see(r, g.asked))
p = form(); g = Rig(p); p.does = Count(3, lambda: setattr(g.L, "halted", True)); r = g("press tab twenty times"); check("stop is heard between two", r["did"] == ["tab"] * 3 and r["status"] == "stopped" and r["say"] == "Stopped. I had pressed Tab 3 times.", see(r))
p = form(); g = Rig(p); p.does = Count(3, g.it.stop); r = g("press tab twenty times"); check("and from the add-on's own stop", r["did"] == ["tab"] * 3 and r["status"] == "stopped", see(r)); check("the way to ask is put back then as well", g.L.approve == g.approve)
a = note(); g = Rig(a, lambda: (setattr(g.L, "halted", True), True)[1]); r = g("press enter twice"); check("a yes and a stop is a stop", not r["did"] and r["status"] == "stopped", see(r))
a = note(); g = Rig(a, lambda: (a.rows[1].update(label="Delete all"), True)[1]); r = g("press enter twice"); check("what changed while he was asked is not pressed", not r["did"], see(r, g.asked))

# ---- 4b. one yes, and for nothing else ------------------------------------------------------------------------------------------------------------
def breaks(): raise RuntimeError("broken")
for n, then in {"something breaks": breaks, "the hands say no": lambda: (_ for _ in ()).throw(pilot.Stop("gone")), "he is asked to do it himself": lambda: (_ for _ in ()).throw(pilot.His())}.items():
    a = note(); g = Rig(a); a.does = Count(2, then)
    try: r = g("press backspace five times")
    except RuntimeError: r = {}
    check(f"{n} in the middle: the next key asks again", g.L.approve == g.approve and (setattr(a, "does", lambda k: None), g("press backspace"))[1]["did"] == ["backspace"] and len(g.asked) == 1, (g.asked, a.did))
a = note(); a.rows[2] = dict(a.rows[1], id=2, role="ListItem", label="One", selected=True, focused=False); g = Rig(a); a.does = Count(1, lambda: a.rows[2].update(label="Two")); r = g("press delete three times"); check("another file is selected after the first: the yes was not about that one", r["did"] == ["delete"] and len(g.asked) == 1 and "something else" in r["say"], see(r, g.asked))
a = note(); g = Rig(a); was = []; a.does = lambda k: was.append(g.L.approve("Send the letter", [])); g.yes = lambda: not g.asked[1:]; r = g("press backspace twice"); check("a question from elsewhere meanwhile is a question of its own", was == [False, False] and g.asked.count("Send the letter") == 2, (was, g.asked))
check("no other program gets here: that needs OPEN, see outside.py", not hasattr(keys.Keys, "OPEN") and not hasattr(__import__("menuing").Menuing, "OPEN"))

# ---- 5. copy, paste, save ---------------------------------------------------------------------------------------------------------------------------
p = form(); g = Rig(p); p.does = lambda k: WIN.update(clip=2); r = g("copy that"); check("copied", r["did"] == ["ctrl+c"] and r["say"] == "Copied.", see(r)); p.does = lambda k: None
r = g("copy that"); check("copy that with nothing marked goes to the brain", r["status"] == "to the brain", see(r)); r = g("press control c"); check("but not when he named the keys", r["status"] == "fail" and "nothing was copied" in r["say"].casefold(), see(r))
r = g("cut that"); check("nothing to cut", r["status"] == "fail" and "nothing was cut" in r["say"].casefold(), see(r))
p = Page(dict(role="Edit", label="Text", focused=True, value="abc")); g = Rig(p); r = g("paste"); check("a paste that did nothing", r["did"] == ["ctrl+v"] and r["say"] == "I pasted, but nothing that I can see changed.", see(r))
text = dict(v="abc"); p.does = lambda k: p.rows[1].update(value={"ctrl+v": "abc def", "ctrl+z": "abc", "ctrl+y": "abc def"}.get(k, "")); r = g("paste"); check("pasted", r["say"] == "Pasted.", see(r))
r = g("undo"); check("undo right after it takes it back in the same box", r["did"] == ["ctrl+z"] and p.rows[1]["value"] == "abc" and r["status"] == "done", see(r)); r = g("undo"); check("undo with nothing of TerpPilot's is the program's own", r["did"] == ["ctrl+z"], see(r)); r = g("redo"); check("redo", r["did"] == ["ctrl+y"] and r["say"] == "Done again.", see(r))
check("and an undo is nothing to undo", not g.L.past.jobs(), g.L.past.done)
g("paste"); p.rows[1]["label"] = "Another"; r = g("undo"); check("the cursor is in another box: left alone, and said", not r["did"] and "I left it" in r["say"], see(r))
g.L.past.begin("", ""); went = []; g.L.past.add("files", "the file names", lambda: went.append(1)); r = g("undo"); check("undo is for what TerpPilot did first", went and not r["did"], see(r))
r = g("select all"); check("select all", r["did"] == ["ctrl+a"] and r["say"] == "Selected everything.", see(r)); g.L.host.system.selected = lambda w: ""; r = g("select all"); check("and not said when it is not seen", "cannot see" in r["say"], see(r))
a = note(); g = Rig(a); WIN["title"] = "*Notes"; a.does = lambda k: WIN.update(title="Notes"); r = g("save"); check("the star is gone: saved", r["did"] == ["ctrl+s"] and r["say"] == "Saved.", see(r))
a.does = lambda k: None; r = g("save"); check("else it was only told", r["say"] == "Told it to save.", see(r)); a.does = lambda k: f"{k} {chords.UNKNOWN}"; r = g("save"); check("or not even that is certain", "cannot see whether" in r["say"], see(r)); a.does = lambda k: WIN.update(usable=0); r = g("save"); check("a window for the name", r["say"].startswith("Now it asks"), see(r))

# ---- 6. where it stands among the others --------------------------------------------------------------------------------------------------------------
check("it is loaded, after the numbers", hosting.ADDONS.get("keys") == "Keys" and list(hosting.ADDONS).index("digits") < list(hosting.ADDONS).index("keys"))
check("nothing for the planner to read, and a key it can press is one that is judged", keys.Keys.PROMPT == "" and all(disguise.KEYS.fullmatch(k) for k in set(keys.NAMES.values()) - {"plus", "minus"}))
check("alt f4 can be pressed on a page", page.KEYS["f4"] == 115 and page.KEYS["f12"] == 123 and page.KEYS["f5"] == 116)
t = time.perf_counter(); [q(x) for x in ("press enter", "I went to the shop and bought three apples", "copy that") * 100]; check("the words take no time", time.perf_counter() - t < 1.5, time.perf_counter() - t)
print("all good" if not bad else f"{len(bad)} failed: {bad}"); sys.exit(bool(bad))
