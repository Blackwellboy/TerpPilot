"""Menus, lists and trees by voice: what is understood, what is read out, and that a risky entry still asks.

    python lab/menuing_test.py          stand-in windows with the real planner's hands and rules. No model, and nothing on the screen
"""
from here import LAB, ROOT
import os, sys, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import chords, knobs, menuing, native, pilot, reflex
from pc import Trouble
Fake, bad, KIT = types.SimpleNamespace, [], {}


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else f"| {more!r}"[:700], flush=True)
    bad.append(what) if not ok else None


# ---- stand-in windows ------------------------------------------------------------
FILE = dict(New=None, Open=None, Save=None, Close=None, **{"Save &as...": None, "Recent files": {"a.txt": None, "b.txt": None}, "Print...": None, "Page setup": None, "Export": None, "Share": None, "Options": None, "Delete file": None, "Exit": None})
EDIT = {"Undo": None, "Cu&t\tCtrl+X": None, "Select All": None, "Word wrap": None}
RIGHT = {"&Open": None, "Rename": None, "&Delete": None, "Send to": {"Desktop": None, "Mail": None}}


class Desk(pilot.Window):
    """A normal window: a menu bar, a list of files and a tree. Its numbers move at every reading, as the driver's do when a line is added."""
    def __init__(self, files=("Budget.xlsx", "Letter.docx", "Photos", "Plan.pdf", "Taxes.xlsx"), multi=False):
        super().__init__(self, 7, 70); self.files, self.on, self.did, self.shift, self.open, self.dull = list(files), set(), [], 0, dict(Documents=False, Music=False, Empty=None), False
        self.bar, self.ticks, self.home, self.multi = dict(File=FILE, Edit=EDIT), set(), None, multi
    def read(self):
        rows = [("MenuItem", x, None, None) for x in self.bar] + [("Button", "Delete", None, None), ("Edit", "Name", None, None)] + [("ListItem", x, x in self.on, None) for x in self.files]
        for x, on in self.open.items():
            rows.append(("TreeItem", x, False, on)); rows += [("TreeItem", f"{x} {k}", False, None) for k in ("2025", "2026")] * bool(on)
        if self.multi: rows += [("DataItem", f"Line {k}", False, None) for k in range(4)]
        out, top = {}, 0
        for n, (role, label, on, open_) in enumerate(rows, 10 + self.shift):
            kid = role == "TreeItem" and label.endswith(("2025", "2026")); out[n] = dict(element_index=n, role=role, label=label, selected=on, enabled=True, value="", frame=dict(x=20 + 20 * kid, y=20 * n, w=100, h=18), parent_index={"ListItem": 1, "DataItem": 2, "TreeItem": top if kid else 3}.get(role, 0))
            if role == "TreeItem" and not kid: top = n
            if open_ is not None and role == "TreeItem": out[n]["open"] = open_
        self.rows, self.labels, self.options, self.snapshot, self.title, self.app, self.blind = out, [], {}, "s", "Files", "files.exe", False; self.text = "\n".join(r["label"] for r in out.values()); return self
    def recent(self, old=4): return self.read()
    def around(self, id): return "", False
    def call(self, tool, **a):
        if tool == "click":
            r = self.rows[int(a["element_token"].partition(":")[2])]; self.did.append(("click", r["label"])); self.on = {r["label"]} if r["role"] == "ListItem" and not self.dull else self.on
        return dict(ok=True, ms=1, text="", data={})


class Page:
    """A page whose menu really opens, and whose numbers stay."""
    blind, painted, canvas, app, title, url, tabs, options, labels, snapshot, asks, cleared, doc = False, None, None, "chrome.exe", "Board", "https://board.example/x", [], {}, [], True, "", "", None
    def __init__(self):
        self.at, self.did, self.menu, self.sub, self.on, self.unfolded = dict(pid=8, window_id=80), [], None, False, None, False; self.read()
    def row(self, id, role, label, **k): return dict(dict(id=id, role=role, label=label, value="", enabled=True, selected=None, web=True, at=(0, 20 * id % 900, 90, 20 * id % 900 + 18), hint="", el=None), **k)
    def read(self):
        rows = [self.row(1, "Button", "More"), self.row(2, "MenuItem", "File"), self.row(3, "Text", "Budget"), self.row(4, "Hyperlink", "Budget"), self.row(5, "ListItem", "Just a line")] + [self.row(6 + k, "ListItem", f"Size {x}", selected=self.on == 6 + k) for k, x in enumerate("SML")]
        rows += [self.row(20 + k, "MenuItem", x) for k, x in enumerate(("Copy link", "Delete board", "Move to"))] * (self.menu is not None) + [self.row(30 + k, "MenuItem", x) for k, x in enumerate(("Archive", "Inbox"))] * self.sub
        rows += [self.row(40, "TreeItem", "Reports", selected=False, open=int(self.unfolded), el=self)] + [self.row(41 + k, "TreeItem", x, selected=False, open=3, el=None, at=(20, 0, 90, 18)) for k, x in enumerate(("May", "June"))] * self.unfolded
        self.body, self.rows = rows, {r["id"]: r for r in rows if r["role"] != "Text"}; self.text = "\n".join(r["label"] for r in rows); return self
    steady = glance = read
    def recent(self, old=4): return self.read()
    def reach(self, r, clear=True): return 1, 1
    def signature(self, step): return sorted(self.rows), step.get("id")
    def describe(self): return self.text
    def around(self, id): return "", False
    def tap(self, *a): pass
    def cursor(self): return None
    def set(self, r, value): self.did.append(("set", r["label"], value)); self.unfolded = value == "open"; self.read()
    def key(self, name): self.did.append(("key", name)); self.menu, self.sub = None, False
    def click(self, r):
        self.did.append(("click", r["label"]))
        if r["label"] == "More": self.menu = None if self.menu else "More"
        elif r["label"] == "Move to": self.sub = True
        elif r["role"] == "ListItem": self.on = r["id"]
        elif r["role"] == "MenuItem" and r["label"] != "File": self.menu, self.sub = None, False


def bar(window, path, row=None, check=lambda: None):
    """What knobs.menu does with such a window: the same rules for names, and a note of what was chosen."""
    at, said = RIGHT if row else window.bar, []
    for name in path:
        names = list(at); hit = names[knobs.one(name, names, "in this menu")]; said.append(menuing.tidy(hit)); at = at[hit]
    if at is None:
        window.did.append(("menu", row and row["label"], *said)); return []
    window.ticks = {"Word wrap"} if "Word wrap" in at else set(); return [said + [x] for x in at]


def stage():
    """The add-on with the real hands: what he is asked is written down, and answered with yes[0]."""
    asked, yes, picks = [], [True], []
    L = pilot.TerpPilot(None, Fake(ask=lambda *a, **k: 1 / 0, drop=lambda: True, long=1, short=False, sees=False), lambda what, chosen=(): (asked.append(what), yes[0])[1])
    host = Fake(terppilot=L, said="", addons={}, draw=Fake(touch=lambda *a, **k: None, untouch=lambda: None)); m = menuing.Menuing(host)
    def pick(step, window):
        picks.append(step); names = [window.rows[i]["label"] for i in step["rows"]] if "rows" in step else []
        window.on = (window.on ^ set(names) if step.get("hold") else set(names)) if names else window.on; window.read()
    host.strokes, host.owner, host.quick = Fake(serve=pick), lambda do: m if do == "menuing" else None, lambda text, w: m.quick(reflex.plain(text), w); L.host = host
    desk = Fake(front=None, seen={}, elsewhere=lambda *a, **k: None, has=lambda n: False, running=lambda n: None, describe=lambda w: "", rolling=lambda: False, current=lambda: None)
    def say(text, window):
        L.hands = stage.window = window; asked.clear(); r = L.run(text, window, 3, desk, quick=True) or dict(status="to the brain", say=""); return r["status"], r["say"]
    return Fake(m=m, L=L, say=say, asked=asked, yes=yes, picks=picks)


# ---- the words -------------------------------------------------------------------
def understood():
    s, w, p = stage(), Desk().read(), Page(); q = lambda t, w=w: s.m.quick(reflex.plain(t), w) or {}
    act = lambda t, w=w: q(t, w).get("act")
    for t in ("Open the File menu.", "open file menu", "show me the Edit menu please", "what's in the file menu", "read the edit menu", "the file menu"): check(t, act(t) == "open", q(t))
    for t in ("right click on Budget", "right-click Letter", "Right click the budget file.", "open the context menu for Budget"): check(t, act(t) == "right", q(t))
    for t, way in {"expand Documents": "open", "expand the documents folder": "open", "collapse Documents": "closed", "what's under Documents": "read"}.items(): check(t, (act(t), q(t).get("way")) == ("fold", way), q(t))
    for t, a in {"next item": "step", "previous item": "step", "go down one item": "step", "first item": "step", "select the first three": "some", "select the first three files": "some", "select the last two": "some", "select items two to four": "some", "select the second to the fourth": "some",
                 "add the fifth to the selection": "add", "add Budget to the selection": "add", "take the second out of the selection": "drop", "remove Budget from the selection": "drop", "read the list": "list"}.items(): check(t, act(t) == a, q(t))
    check("which ones", [(q(t).get("a"), q(t).get("b")) for t in ("select the first three", "select the last two", "select items two to four", "select the second to the fourth")] == [(1, 3), (-2, -1), (2, 4), (2, 4)])
    check("on a page: a button that is called so", act("open the More menu", p) == "open" and not q("open the Settings menu", p))
    # what must give nothing: talk, half sentences, dictation, and what others do
    LEFT = ["open the start menu", "open the lunch menu", "what's on the menu tonight", "close the menu", "what's in this menu", "open file", "open the file", "the third one", "third", "open it", "open that", "choose save as", "more", "next", "previous", "back", "the last one", "save as",
            "expand on that", "expand this idea a little", "expand the text to two paragraphs", "collapse", "expand", "select the first three words", "select the first three lines", "select the first", "select all", "select the last sentence", "select the paragraph", "add milk to the list", "add the fifth", "add a comment",
            "add three to the total", "right click", "right click here", "right click on Bananas", "right click 14", "next song", "next photo", "next message", "next tab", "next week", "the next item on the agenda is lunch", "delete the first three", "I like the file menu", "the menu of this place is great", "what is under the table",
            "remove Budget", "remove Budget from the list", "take the second exit", "previous owner", "read the menu from the restaurant", "documents", "budget", "say file menu to him and then leave", "the first three were fine", "open", "choose", "number three", "unselect"]
    for t in LEFT: check(f"left alone: {t}", not q(t), q(t))
    for t in ("next item", "select the first three", "read the list"):
        x = Page(); x.body = [r for r in x.body if r["selected"] is None]; x.rows = {r["id"]: r for r in x.body if r["role"] != "Text"}; check(f"a page with nothing to pick in it: {t}", not q(t, x), q(t, x))
    x = Desk(); x.hasty = True; check("while he is still talking nothing is read for it", not q("right click on Budget", x) and not x.rows)
    check("no window, no menu", not s.m.quick("open the file menu", None))


# ---- a normal window ---------------------------------------------------------------
def classic():
    s, w = stage(), Desk(); q = lambda t: s.m.quick(reflex.plain(t), w) or {}
    st, text = s.say("Open the File menu.", w); check("the menu is read out", st == "done" and text.startswith("The File menu, 13 entries: New, Open, Save, Close, Save as, Recent files") and "Say more for the other 3" in text and "In that menu" not in text and not w.did, text)
    st, text = s.say("more", w); check("more reads the rest", text == "Options, Delete file, Exit.", text); check("and then there is no more", not q("more"))
    for t in ("the third one", "third", "number three", "the third option", "choose the third one"): check(f"while it is open: {t}", (q(t).get("act"), q(t).get("n")) == ("choose", 3), q(t))
    for t in ("choose save as", "click on save as", "save as", "Save as."): check(f"while it is open: {t}", q(t).get("act") == "choose", q(t))
    for t in ("close", "exit", "open notes", "top", "bottom", "go to the top", "scroll down", "what time is it", "save as many as you can", "the third one is broken", "open it", "I want the third one gone", "delete that mail", "yes", "no"): check(f"while it is open, left alone: {t}", not q(t), q(t))
    st, text = s.say("choose save as", w); check("chosen by name", st == "done" and w.did == [("menu", None, "File", "Save as")] and text == "Chose Save as." and not s.asked, (st, text, w.did)); check("and the menu is over", not s.m.now and not q("the third one"))
    s.say("open the file menu", w); s.say("the third one", w); check("chosen by its place", w.did[-1] == ("menu", None, "File", "Save"), w.did)
    # a menu in a menu
    s.say("open the file menu", w); n = len(w.did); st, text = s.say("choose recent files", w); check("a menu behind an entry is read out", "The Recent files menu, 2 entries: a.txt, b.txt" in text and len(w.did) == n, text); s.say("the last one", w); check("and chosen from", w.did[-1] == ("menu", None, "File", "Recent files", "b.txt"), w.did)
    # going through it
    s.say("open the edit menu", w); check("ticks are told", "Word wrap (on)" in s.say("read the menu", w)[1]); check("next item", s.say("next item", w)[1] == "Undo, 1 of 4." and s.say("next", w)[1] == "Cut, 2 of 4." and s.say("previous", w)[1] == "Undo, 1 of 4."); st, text = s.say("previous item", w); check("not above the first", st == "fail" and "first" in text, text)
    n = len(w.did); s.say("the next one", w); s.say("choose it", w); check("that one", w.did[n:] == [("menu", None, "Edit", "Cut")], w.did[n:])
    s.say("open the file menu", w); st, text = s.say("the twentieth one", w); check("no such place", st == "fail" and "only 13" in text, text); st, text = s.say("choose e", w); check("nothing is guessed from a letter", st == "to the brain", text)
    st, text = s.say("close the menu", w); check("closed", text == "The menu is closed." and not s.m.now, text); check("and nothing left to close", not q("close the menu"))
    for t in ("next song", "next message", "the second song", "open the last email", "the last message", "the first photo", "open the first file"): check(f"no entry of a menu: {t}", not q(t), q(t))
    s.say("open the file menu", w); n = len(w.did); st, text = s.say("highlight the last one", w); check("highlight only goes there", text == "Exit, 13 of 13." and len(w.did) == n, (text, w.did[n:])); s.say("go to the third one", w); check("and so does go to", len(w.did) == n); s.say("choose it", w); check("until he chooses it", w.did[-1] == ("menu", None, "File", "Save"), w.did)
    # what asks
    s.say("open the file menu", w); s.yes[0] = False; n = len(w.did); st, text = s.say("the twelfth one", w); check("Delete asks, also by its place, and a no leaves it", len(s.asked) == 1 and "Delete file" in s.asked[0] and len(w.did) == n and st == "declined" and not s.m.now, (st, s.asked, w.did[n:]))
    s.yes[0] = True; s.say("open the file menu", w); s.say("delete file", w); check("and is done after a yes", len(s.asked) == 1 and w.did[-1] == ("menu", None, "File", "Delete file"), (s.asked, w.did[-1]))
    w.dull = True; s.say("open the file menu", w); st, text = s.say("choose export", w); check("nothing changed: that is said", "nothing in the window changed" in text, text); w.dull = False
    # how long it lasts
    s.say("open the file menu", w); s.m.now.time -= 41; check("forgotten after a while", not q("the third one") and s.m.around() == ""); s.say("open the file menu", w); x = Desk(); x.at = dict(pid=9, window_id=90); x.read(); check("another window: not meant", not s.m.quick("the third one", x)); check("the model hears of it", "Save as" in s.m.around()); s.m.stop(); check("stop forgets it", not q("the third one"))
    try: s.m.serve(dict(do="menuing", act="choose", n=3), w); check("too late is said", False)
    except Trouble as e: check("too late is said", "Open it again" in str(e), e)

    w = Desk().read(); s.m.now = None; s.say("open the file menu", w); q = lambda t: s.m.quick(t, w)
    check("the third one is of the menu", (q("the third one") or {}).get("act") == "choose", q("the third one")); s.L.open = True; check("a question was asked since: the second one is his answer", not q("the second one"), q("the second one")); s.L.open = False
    s.m.noted("open the file menu", dict(steps=[dict(do="menuing")])); s.m.noted("what did you say", dict(steps=[dict(do="narrate")])); check("hearing it again changes nothing", q("the third one")); s.m.noted("send the report to Kim", dict(steps=[], status="ask")); check("another request: the menu is forgotten", not q("the second one") and not q("next one"), q("the second one")); check("  but it can still be closed", (q("close the menu") or {}).get("act") == "close", q("close the menu"))


def right():
    s, w = stage(), Desk().read()
    st, text = s.say("right click on Budget", w); check("the right-click menu is read out", text == "The menu of Budget.xlsx, 4 entries: Open, Rename, Delete, Send to." and not w.did and not s.asked, (st, text))
    w.shift = 5; s.say("rename", w); check("chosen for the same file, whose number has moved", w.did == [("menu", "Budget.xlsx", "Rename")], w.did)
    s.yes[0] = False; s.say("right click Budget", w); n = len(w.did); st, text = s.say("the third one", w); check("Delete asks, with the file's name", len(s.asked) == 1 and "Delete" in s.asked[0] and "Budget.xlsx" in s.asked[0] and len(w.did) == n and st == "declined", (st, s.asked)); s.yes[0] = True
    s.say("right click Budget", w); s.say("choose send to", w); s.say("the second one", w); check("a menu behind it", w.did[-1] == ("menu", "Budget.xlsx", "Send to", "Mail"), w.did)
    s.say("right click Budget", w); w.files.remove("Budget.xlsx"); st, text = s.say("rename", w); check("the file is gone: nothing is chosen", st == "fail" and "not there any more" in text and w.did[-1][-1] == "Mail", (text, w.did)); w.files.append("Budget 2.xlsx"); w.files.append("Budget 3.xlsx"); w.read()
    st, text = s.say("right click budget", w); check("two that fit: he is told", st == "fail" and "Budget 2.xlsx, Budget 3.xlsx" in text, text)
    w.on = {"Letter.docx"}; w.read(); check("right click that", s.say("right click that", w)[1].startswith("The menu of Letter.docx")); w.on = {"Photos"}; w.read(); s.say("read the list", w); w.on = {"Letter.docx"}; w.read(); s.m.mine = False; s.m.noted("click 2", dict(steps=[dict(do="click")])); check("an old list does not say what that is", s.say("right click that", w)[1].startswith("The menu of Letter.docx")); w.on = set(); w.read(); s.m.now = None; check("that is nothing when nothing is selected", not s.m.quick("right click that", w))
    RIGHT.update({"Re&move": None, "S&end copy": None})
    for t, name in {"choose remove": "Remove", "remove": "Remove", "choose send copy": "Send copy"}.items():
        for yes in (False, True):
            s.yes[0] = yes; s.say("right click Letter", w); n = len(w.did); st, text = s.say(t, w); check(f"its letter is underlined inside the word: {t} asks with the whole name, and {'a yes does it' if yes else 'a no leaves it'}", len(s.asked) == 1 and name in s.asked[0] and "Letter.docx" in s.asked[0] and w.did[n:] == [("menu", "Letter.docx", name)] * yes, (st, text, s.asked, w.did[n:]))
    for t in ("choose move", "choose end", "choose end copy"): s.say("right click Letter", w); n = len(w.did); st, text = s.say(t, w); check(f"and the rest of such a word does not reach it: {t}", st == "to the brain" and not s.asked and len(w.did) == n, (st, text, s.asked))
    del RIGHT["Re&move"], RIGHT["S&end copy"]; s.m.now = None
    was, menuing.runs = menuing.runs, lambda *a: True; n = len(w.did); st, text = s.say("right click Letter", w); menuing.runs = was; check("never in a terminal", st == "fail" and "terminal" in text and len(w.did) == n, text)


def lists():
    s, w = stage(), Desk().read(); q = lambda t: s.m.quick(reflex.plain(t), w) or {}
    st, text = s.say("next item", w); check("the first one, when nothing is selected", text == "Budget.xlsx, 1 of 5." and w.on == {"Budget.xlsx"}, (text, w.on)); s.say("next", w); st, text = s.say("next one", w); check("on to the third", text == "Photos, 3 of 5." and w.on == {"Photos"}, text); s.say("previous item", w); check("and back", w.on == {"Letter.docx"}, w.on)
    s.say("last item", w); st, text = s.say("next item", w); check("after the last", st == "fail" and "Taxes.xlsx is the last one" in text, text); s.say("the fourth one", w); check("the fourth one", w.on == {"Plan.pdf"}, w.on)
    s.say("open it", w); check("open it is a double click", s.picks[-1]["act"] == "double" and w.rows[s.picks[-1]["at"]]["label"] == "Plan.pdf", s.picks); check("and then the list is another one", not q("the fourth one"))
    st, text = s.say("select the first three", w); check("the first three", w.on == {"Budget.xlsx", "Letter.docx", "Photos"} and text == "3 selected: Budget.xlsx, Letter.docx, Photos.", (text, w.on)); st, text = s.say("add the fifth to the selection", w); check("and the fifth", "Taxes.xlsx" in w.on and len(w.on) == 4 and s.picks[-1]["hold"] == "ctrl", (text, w.on))
    st, text = s.say("add the fifth to the selection", w); check("twice does not take it out again", len(w.on) == 4 and "already" in text, text); s.say("take the second out of the selection", w); check("the second is out", "Letter.docx" not in w.on and len(w.on) == 3, w.on); s.say("add Letter to the selection", w); check("by name", "Letter.docx" in w.on, w.on)
    s.say("select the last two", w); check("the last two", w.on == {"Plan.pdf", "Taxes.xlsx"}, w.on); s.say("select items two to four", w); check("two to four", w.on == {"Letter.docx", "Photos", "Plan.pdf"}, w.on); st, text = s.say("select the first nine", w); check("more than there are", st == "fail" and "only 5" in text, text)
    st, text = s.say("read the list", w); check("the list, with what is selected", text == "The list, 5 entries: Budget.xlsx, Letter.docx (selected), Photos (selected), Plan.pdf (selected), Taxes.xlsx.", text)
    w.dull = True; s.m.now = None; st, text = s.say("last item", w); check("what is not seen is not said", "does not say that it is selected" in text, text); w.dull = False
    # the third one is the third of what he heard
    w = Desk().read(); s.m.now = None; s.say("read the list", w); check("the next song is not a line of it", not q("next song"), q("next song")); w.files.insert(0, "New.exe"); st, text = s.say("open the third one", w); check("a line came: still the one that was read out", w.rows[s.picks[-1]["at"]]["label"] == "Photos", (text, s.picks[-1]))
    s.m.now = None; w.files.remove("New.exe"); s.say("read the list", w); w.files.insert(0, "New.exe"); s.say("the third one", w); s.say("the fourth one", w); check("and the next one he names as well", w.on == {"Plan.pdf"}, w.on)
    s.m.now = None; s.say("read the list", w); w.files.remove("Budget.xlsx"); n, d = len(s.picks), len(w.did); st, text = s.say("open the second one", w); check("a line has gone: nothing else is opened in its place", st == "fail" and "has changed" in text and (len(s.picks), len(w.did)) == (n, d), text)
    s.say("read the list", w); w.files.insert(0, "Another.txt"); w.on = set(); s.say("the first one", w); check("nor selected", w.on == {"New.exe"}, w.on); s.m.now = None; s.say("read the list", w); w.files.insert(0, "More.txt"); s.say("select the first two", w); check("nor several", w.on == {"Another.txt", "New.exe"}, w.on)
    w = Desk(multi=True).read(); s.m.now = None; st, text = s.say("next item", w); check("two lists: he is asked for one", st == "fail" and "more than one list" in text.lower() and not w.did, text); w.on = {"Photos"}; w.read(); check("the one with a selection counts", s.say("next item", w)[1] == "Plan.pdf, 4 of 5.")


def tree():
    s, w = stage(), Desk().read()
    st, text = s.say("expand Documents", w); check("opened, and what is in it", w.open["Documents"] is True and text == "Documents is open, 2 entries: Documents 2025, Documents 2026.", text); st, text = s.say("expand Documents", w); check("open already is no second press", w.did.count(("set", "Documents", "open")) == 1 and "2 entries" in text, (text, w.did))
    n = len(w.did); st, text = s.say("the second one", w); check("the second of what is under it, and not of the list beside it", w.did[n:] == [("click", "Documents 2026")], (text, w.did[n:]))
    s.say("collapse documents", w); check("closed", w.open["Documents"] is False); st, text = s.say("collapse documents", w); check("closed already", text == "Documents is closed already.", text); st, text = s.say("expand Empty", w); check("nothing under it", st == "fail" and "nothing to open" in text, text)


# ---- a page --------------------------------------------------------------------------
def page():
    s, p = stage(), Page()
    st, text = s.say("open the More menu", p); check("a menu on a page", p.did == [("click", "More")] and text == "The More menu, 3 entries: Copy link, Delete board, Move to.", (st, text, p.did))
    s.yes[0] = False; st, text = s.say("the second one", p); check("a risky entry of a page asks", len(s.asked) == 1 and "Delete board" in s.asked[0] and p.did == [("click", "More")] and st == "declined", (st, text, s.asked, p.did)); s.yes[0] = True
    p.menu = None; p.read(); s.say("open the more menu", p); st, text = s.say("move to", p); check("a menu behind it", text == "The Move to menu, 2 entries: Archive, Inbox." or text == "Move to, 2 entries: Archive, Inbox.", text); s.say("choose inbox", p); check("and chosen from", p.did[-1] == ("click", "Inbox") and not p.menu, p.did)
    s.say("open the more menu", p); st, text = s.say("close the menu", p); check("closed with Escape", p.did[-1] == ("key", "escape") and not p.menu, (st, text, p.did)); s.say("open the more menu", p); p.menu = None; p.read(); n = len(p.did); s.say("close the menu", p); check("no Escape when it has gone by itself", len(p.did) == n, p.did[n:])
    s.say("open the more menu", p); s.m.mine = False; s.m.noted("the timer rang", dict(steps=[dict(do="timer")])); s.m.now.time -= 600; check("ten minutes and a timer later its numbers mean nothing any more", not s.m.quick("the second one", p), s.m.now.names); st, text = s.say("close the menu", p); check("  but it is closed when he says so", p.did[-1] == ("key", "escape") and not p.menu and text == "The menu is closed.", (st, text, p.did))
    s.say("open the more menu", p); s.m.now.time -= 600; p.menu = None; p.read(); check("and one that is long gone is no menu to close", not s.m.quick("close the menu", p))
    s.say("open the more menu", p); p.menu = None; p.read(); n = len(p.did); st, text = s.say("the first one", p); check("nor is anything pressed", st == "fail" and "not open any more" in text and len(p.did) == n, text)
    s.say("open the more menu", p); p.url = "https://board.example/y"; check("another page: over", not s.m.quick("the first one", p)); p.menu = None; p.read()
    st, text = s.say("expand reports", p); check("a tree on a page", text == "Reports is open, 2 entries: May, June." and p.did[-1] == ("set", "Reports", "open"), (st, text)); st, text = s.say("expand May", p); check("and nothing under that one", "nothing to open" in text, text)
    st, text = s.say("open the file menu", p); check("nothing came up", "no menu came up" in text, text); s.m.now = None; st, text = s.say("next item", p); check("a list to pick from", text == "Size S, 1 of 3.", text)


def small():
    check("names", [menuing.said(menuing.tidy(x)) for x in ("Save &as...", "Cu&t\tCtrl+X", "Pin (Ctrl+Shift+P)", "A && B", "Open\u2026")] == ["Save as", "Cut", "Pin", "A & B", "Open"])
    check("which fits", (menuing.fits("save", ["Save as", "Save"]), menuing.fits("save", ["Save as", "Save all"]), menuing.fits("window", ["New window", "New"]), menuing.fits("ave", ["Save"]), menuing.fits("", ["Save"])) == ([1], [0, 1], [0], [], []))
    # The mark of the underlined letter stands inside a word. Some programs leave such marks out, and there "&" belongs to the name, as on a page
    native_, page_ = ["Sa&ve\tCtrl+S", "Save &As...", "Pr&int...", "&Print Preview", "S&end", "&Go to end", "Re&move", "Mo&ve to folder", "R&&D"], ["R&D", "Q&A notes"]
    def hit(names, text, kind="popup"):
        m = menuing.Menuing(Fake(terppilot=None)); m.now = menuing.Offer(Desk().read(), kind, names); s = m.in_menu(reflex.plain(text), m.now)
        try: return s and names[m.entry(s, m.now)]
        except Trouble: return "several"
    for text, want in {"choose print": 2, "print": 2, "choose print preview": 3, "choose save": 0, "save": 0, "save as": 1, "choose send": 4, "choose remove": 6, "choose move": 7, "choose end": 5, "choose R&D": 8}.items(): check(f"an underlined letter inside a word: {text}", hit(native_, text) == native_[want], hit(native_, text))
    check("and two that begin alike are still two", hit(["Pr&int page", "Print pre&view"], "choose print") == "several" and hit(["Pr&int page", "Print pre&view"], "print") is None)
    for kind in ("menu", "popup", "page", "browser"): check(f"a name with & in it: {kind}", hit(page_, "choose R&D", kind) == "R&D", hit(page_, "choose R&D", kind))
    for kind in ("menu", "popup"):
        check("a literal & in a prefix beats a word later in another command", hit(["R&D settings", "Export R D"], "choose R&D", kind) == "R&D settings")
        check("two spellings of a literal & are still ambiguous", hit(["R&&D archive", "R&D settings"], "choose R&D", kind) == "several")
        check("a shortcut does not hide an exact name with &", hit(["R&D\tF1", "R&&D settings"], "choose R&D", kind) == "R&D\tF1")
        check("a suffix of a word is not a command", hit(["S&end copy"], "choose end copy", kind) is None)
    check("on a page nothing is taken out of a name", hit(["Q&A notes"], "choose QA", "page") is None and hit(["Q&A notes"], "choose q&a", "page") == "Q&A notes")
    check("nothing in the planner's standing instructions", menuing.Menuing.PROMPT == "")
    up, kinds, shut = [501], {501: "#32768"}, []            # one that he opened with a key
    was = knobs.tops, native.kind, knobs.send, knobs.entries, knobs.ticked, menuing.Menuing.escape
    knobs.tops, native.kind, knobs.send, knobs.entries, knobs.ticked = lambda pid: list(up), lambda h: kinds.get(h, ""), lambda *a, **k: 9, lambda menu: [("&Open", True, None, 1), ("", True, None, 0), ("&Delete", True, None, 2)] if menu == 9 else [], lambda menu, i: i == 2
    menuing.Menuing.escape = staticmethod(lambda open_: (shut.extend(open_), up.clear()))
    try:
        s, w = stage(), Desk().read(); st, text = s.say("what's in this menu", w); check("a menu that was open already", text == "This menu, 2 entries: Open, Delete (on).", (st, text)); st, text = s.say("the second one", w); check("what cannot be pressed through the hands is not pressed", st == "fail" and "not press in it" in text and not w.did, text)
        s.say("close the menu", w); check("and closed", shut == [501], shut)
    finally:
        knobs.tops, native.kind, knobs.send, knobs.entries, knobs.ticked, menuing.Menuing.escape = was


if __name__ == "__main__":
    def put(window, row, value): window.did.append(("set", row["label"], value)); window.open[row["label"]] = value == "open"; return True
    knobs.menu, knobs.put, knobs.commands, knobs.tops, knobs.java, knobs.opener = bar, put, lambda hwnd, most=60: [[x] for x in ("File", "Edit")], lambda pid: [], lambda hwnd: None, lambda el: el and Fake(CurrentExpandCollapseState=int(el.unfolded))
    chords.looks = lambda hwnd: 0 if stage.window.dull else len(stage.window.did); native.press = lambda *a: None
    pilot.handover.above = lambda pid: False              # no program is behind these windows, and Windows takes a number like 7 for its own System
    pilot.TerpPilot.honest = lambda self: ""
    for f in (small, understood, classic, right, lists, tree, page): f()
    print("all good" if not bad else f"{len(bad)} failed: {bad}"); os._exit(bool(bad))
