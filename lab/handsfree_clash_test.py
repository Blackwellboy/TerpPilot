"""All parts together: which one answers a hands-free phrase. Each part's own test knows only its own words, and "more", "the third one", "stop", "faster" and
"down" mean something else in each of them. The last thing he did is what he means.

    python lab/handsfree_clash_test.py              every phrase of the table, in every state it names
    python lab/handsfree_clash_test.py show NAME    what each phrase of the table gives in this state

No window is opened. The parts are the real ones, asked by the real Host.quick in the real order; only what they have on the screen is made up here.
"""
from here import LAB, ROOT, SCRATCH
import importlib, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import glide, host as hosting, reflex
import retouch, dictate, listen, menuing, headings, quiz, scrolls
bad, HWND = [], 1


class Nothing:
    """Whatever a part asks of the program that no phrase depends on."""
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        return Nothing()
    def __call__(self, *a, **k): return None
    def __bool__(self): return False
    def __iter__(self): return iter(())


class Loose(Fake):
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        return Nothing()


def row(i, role, label, **more): return dict(dict(id=i, role=role, label=label, value=None, web=True, enabled=True, selected=None, at=[0, 0, 9, 9]), **more)


class Page:
    """A shop in the browser."""
    url, title, app, painted, hasty, blind, term, canvas, doc, snapshot = "https://example.com/shop", "Shop", "chrome.exe", None, False, False, None, None, None, None
    tabs, text = [dict(id=20, label="Shop", selected=True, role="TabItem"), dict(id=22, label="Home / X", selected=False, role="TabItem")], ""
    def __init__(self):
        self.at, self.labels = dict(window_id=HWND, pid=0), []
        self.body = [row(1, "Edit", "Search"), row(2, "Button", "Share"), row(3, "Hyperlink", "Prices"), row(4, "CheckBox", "Gift wrap", selected=False)]
        self.rows = {r["id"]: r for r in self.body}
    def tap(self): pass
    def read(self, *a, **k): return self
    recent = steady = look = filled = read


class Folder:
    """A normal window with a list in it."""
    title, app, painted, hasty, blind, term, canvas, text = "Downloads", "explorer.exe", None, False, False, None, None, ""
    def __init__(self):
        self.at = dict(window_id=HWND, pid=0)
        self.rows = {i: row(i, "ListItem", x, web=False, selected=i == 2) for i, x in enumerate(("Budget.xlsx", "Letter.docx", "Photo.jpg", "Notes.txt"), 1)}
        self.rows[9] = row(9, "MenuItem", "File", web=False)
    def read(self, *a, **k): return self
    recent = look = read


class Desktop:
    seen, front = {}, HWND
    def __init__(self): self.now = Page()
    def has(self, name): return name in ("discord", "calculator")
    def running(self, name): return None
    def elsewhere(self, pick, here=None): return None
    def known(self, hwnd): return None
    def current(self): return self.now


class NoBox:
    def __init__(self, host): pass
    def read(self, *a): raise dictate.NoBox("")


def program():
    """The real Host with every part of ADDONS in it."""
    past = Fake(last=1, jobs=lambda *a: [], add=lambda *a, **k: None, meant=lambda *a: None)
    session = Loose(data=Path(tempfile.mkdtemp(dir=SCRATCH)), state="live", mode="", saying="", rest=None, lastly="hello there", voice=Loose(kind="local"), desktop=Desktop(), hands=Nothing(), pending=None, worker=None, active=None,
                    log=lambda *a, **k: None, push=lambda *a, **k: None, speak=lambda *a, **k: None, asking=threading.RLock(), secrets=[], recent=[], hush=False, playing=False, speaking=False, dictation=Fake(on=False), timers=None, wanted=0)
    session.terppilot = Loose(guest=None, open=False, spoken="", order="", goal="", steps=[], past=past, window=None, halted=False, check=lambda: None)
    h, lost = hosting.Host(session), {}
    retouch.Place = NoBox                         # the keyboard is in no text
    for name, kind in hosting.ADDONS.items():
        try: h.addons[name] = getattr(importlib.import_module(name), kind)(h)
        except Exception as e: lost[name] = repr(e)[:150]
    return h, lost


# ---- what is going on ---------------------------------------------------------
def nothing(h): pass
def did(h, name, do): h.noted("", dict(steps=[dict(do=do)])) if name in h.addons else None
def numbers(h): h.addons["digits"].shown = Fake(grid=None, marks={i: dict(label="", role="Button") for i in range(1, 30)}); did(h, "digits", "numbers")
def grid(h): h.addons["digits"].shown = Fake(grid=[(0, 0, 900, 900)], marks={}); did(h, "digits", "numbers")
def menu(h): offer(h, "popup", ["New tab", "Print...", "Save as...", "Zoom", "Settings"]); did(h, "menuing", "menuing")
def rows(h):
    h.desktop.now = Folder(); offer(h, "rows", ["Budget.xlsx", "Letter.docx", "Photo.jpg", "Notes.txt"], 1); did(h, "menuing", "menuing")
def offer(h, kind, names, at=None):
    now = menuing.Offer(h.desktop.now, kind, names, "The menu"); now.told, now.at = 2, at; h.addons["menuing"].now = now
def links(h, kind="link"):
    o, those = h.addons["headings"], [dict(name=x, kind=kind, id=i) for i, x in enumerate(("Home", "Prices", "Contact"))]
    o.talk = headings.Talk(kind, HWND, "", 9, lambda at: ("", those, at)); o.talk.those, o.when, o.last, o.kind, o.mine = those, time.time(), HWND, "", True
    o.places[HWND] = dict(key="", id=(1,), table=None, row=-1); did(h, "headings", "headings")
def heading(h): links(h, "heading"); o = h.addons["headings"]; o.kind, o.talk = "heading", None
def table(h): heading(h); o = h.addons["headings"]; o.kind = ""; o.places[HWND].update(table=(1,), row=0)
def windows(h):
    w = h.addons["windowing"]; w.told_, w.rest, w.at, w.here = [(5, 1), (6, 2), (7, 3), (8, 4)], [1, 2], time.time(), HWND; did(h, "windowing", "windowing")
def gliding(h): glide.now = Fake(end=threading.Event(), way=(1, 0), thread=threading.current_thread()); h.addons["pointer"].spoken = time.monotonic(); did(h, "pointer", "pointer")
def mouse(h): p = h.addons["pointer"]; p.spoken, p.last = time.monotonic(), ((1, 0), ""); did(h, "pointer", "pointer")
def dragging(h): mouse(h); h.addons["pointer"].held = dict(since=time.monotonic(), hwnd=HWND, at=(1, 1), frame=(0, 0, 9, 9), name="Budget")
def reading(h): read(h); h.addons["listen"].reading = True
def paused(h): read(h); h.addons["listen"].book.at = 2
def read(h):
    b = listen.Book("Shop", Page.url, [(False, "One thing. Two things. Three things."), (False, "More of it. And the end.")]); b.when, b.hwnd = time.monotonic(), HWND
    h.addons["listen"].book = b; did(h, "listen", "listen")
def walking(h): h.addons["formfill"].walk.on = True; did(h, "formfill", "field")
def choices(h): f = h.addons["formfill"]; f.mine, f.offered = True, (time.time(), HWND, "x", ["Small", "Medium", "Large"]); did(h, "formfill", "field")
def scrolled(h): h.addons["scrolls"].last = scrolls.Last(HWND, dict(way="down"), time.time()); did(h, "scrolls", "scrolls")
def captioned(h): x = h.addons["captions"]; x.on, x.asked = True, time.monotonic(); did(h, "captions", "captions")
def tested(h):
    t = quiz.Test(h.desktop.now, True, False); t.items = [quiz.Item("carbon", "Coal is ...", n=1), quiz.Item("oxygen", "We breathe ...", n=2)]; t.now, t.put = t.items[0], time.monotonic()
    h.addons["quiz"].test = t; did(h, "quiz", "quiz")
def resting(h): h.addons["dwell"].on = True; did(h, "dwell", "dwell")
def song(h): h.addons["tunes"].last = Fake(what="jazz", on="youtube", some=True, had=[], at=time.time(), job=1, tab=None, song="So What", name="YouTube"); did(h, "tunes", "play")


def fresh(h): return {n: {k: v.copy() if type(v) in (dict, list, set) else v for k, v in a.__dict__.items()} for n, a in h.addons.items()}


def clear(h, fresh):
    glide.now = None
    for name, a in h.addons.items(): a.__dict__.clear(); a.__dict__.update({k: v.copy() if type(v) in (dict, list, set) else v for k, v in fresh[name].items()})
    h.addons["formfill"].walk.on = False
    h.desktop.now, h.lately = Page(), []


def winner(h, text):
    """Who answers, and with what. "reflex" for what needs no part, "" when a model has to think about it."""
    step = h.quick(text, h.desktop.now)
    if isinstance(step, dict): return next((n for n, a in h.addons.items() if step["do"] in a.DO), step["do"]), step
    hit = step or reflex.find(text, h.desktop.now, desktop=h.desktop)
    return ("reflex", hit) if hit else ("", None)


# ---- the table: "what is going on, the last thing last": {who answers: his words, one after the other}. "listen:read" also says what it does -------
TABLE = {
    "nothing": {
        "": "more; the third one; next one; next; stop; faster; slower; down; up; left; right; click; right click; double click; go on; open it; click 3; open 3; 3; drop it here; bigger; too far; a little more; next row; next item; other way; close the menu; hint; medium; another one",
        "digits": "show numbers; grid; hide the numbers", "pointer": "where is the mouse; move the mouse left; mouse up a little; drag from here; click here", "headings": "next heading; next section; next link; where am i; read the headings; list the links; read this section",
        "scrolls": "scroll down three pages; scroll half a page; scroll the sidebar down; scroll left a bit", "windowing": "next window; switch window; what windows are open; close this window; make the window bigger", "formfill": "next field; tick it; clear this field; what's in this field",
        "listen": "read this page to me; read the next paragraph; read what is selected; speak slower; talk faster; speak louder", "keys": "press enter; press tab three times; copy that; undo; select all; press escape", "retouch": "select the last word; delete the last word; go to the end of the line",
        "spelling": "spell a b c; spell that", "ease": "turn on the magnifier; make everything bigger; bigger mouse pointer", "barsize": "make your text bigger", "system": "paste; show desktop; dark mode; lock the pc", "narrate": "say it again; what is on the screen; where is the cursor",
        "unhurried": "wait longer before you answer", "surf": "zoom in; scroll to the comments", "reflex": "scroll down; next song; pause; skip; go back; next tab; switch to discord", "strokes": "hold control", "hello": "what can I say here"},
    "numbers": {"digits": "click 14; 14; open 3; three; right click 14; drag 5 to 12; bigger numbers; type hello into 7", "": "more; the third one; click; down; faster", "reflex": "scroll down; next tab", "listen": "speak slower"},
    "grid": {"digits": "4; click; right click; click it; drop it here; back; bigger", "": "more; the third one; faster"},
    "menu": {"menuing:choose": "the third one; third; the last one; print; save as; number three; open the third one", "menuing:step": "next one; next; previous one; next item", "menuing:more": "more; what else; the rest; go on", "menuing:close": "close the menu", "reflex": "next song; scroll down", "": "down; click; faster; open it"},
    "rows": {"menuing:select": "the third one; the last one; select it; choose the second one", "menuing:open": "open it; open the third one", "menuing:step": "next one; next; previous one; next item; next row", "menuing:add": "add the third one", "menuing:more": "more", "reflex": "next song", "digits": "show numbers"},
    "links": {"headings:pick": "the third one; open the third one; click 3; open 3; number three; the last one; click the second link; read the third one", "headings:more": "more; what else; the rest; next one", "": "down; click; faster; 3"},
    "heading": {"headings:move": "next one; the one before; next heading; previous one", "headings:it": "open it; click it", "": "more; the third one"},
    "table": {"headings:row": "next row; previous row; row two", "": "more"},
    "windows": {"windowing:to": "the second window; go to the second one; open the third one; window two", "windowing:more": "more; what else; the rest", "windowing:close": "close the second one; close number 2", "windowing:next": "next window"},
    "gliding": {"pointer:pace": "faster; slower", "pointer:glide": "down; up; left; right", "pointer:stop": "stop; enough", "pointer:turn": "other way; back; turn around", "pointer:press": "click; right click; double click; click it", "pointer:drag": "pick it up", "": "the third one; next one"},
    "mouse": {"pointer:press": "click; right click; double click", "pointer:more": "more; a little more", "pointer:move": "right a little; up a lot", "": "faster; next one; the third one"},
    "dragging": {"pointer:drop": "drop it here; drop it", "pointer:move": "right a little; down a bit"},
    "reading": {"listen:voice": "faster; slower; slow down; speed up", "listen:read": "go on; next section; skip this; next paragraph; say it again; read it again", "listen:stop": "pause", "listen:left": "how much is left", "": "down; click; more; the third one", "headings": "next heading", "reflex": "scroll down"},
    "paused": {"listen:read": "go on; continue; resume; read on; read it again", "reflex": "pause; skip", "": "faster; next one"},
    "choices": {"formfill:choose": "the third one; choose the second one; the last one; option two; choose medium", "formfill:next": "next field", "": "more; click"},
    "scrolled": {"scrolls": "more; a little more; again; too far; back up a bit; a little higher; down a bit", "": "the third one; faster; click; next one"},
    "captioned": {"captions": "bigger; smaller; a little higher; lower", "": "down; more"},
    "tested": {"quiz:show": "skip; next one", "quiz:hint": "hint", "quiz:again": "again", "quiz:say": "carbon; it's carbon", "headings": "next heading", "digits": "show numbers", "reflex": "scroll down"},
    "resting": {"dwell": "stop clicking; next one right click", "": "stop; click"},
    "song": {"tunes": "another one; not this one", "reflex": "next song; pause"},
    # two things, one after the other: what he did last wins. What it does not know still goes to the one before, but a scroll and a list of links are forgotten once something else is done
    "numbers menu": {"menuing": "number three; the third one; more", "digits": "click 14; 14"}, "numbers rows": {"menuing": "number three; the third one", "digits": "click 14"},
    "numbers links": {"headings": "click 3; open 3; number three; the third one; more", "digits": "click 14; right click 2"}, "links numbers": {"digits": "click 3; open 3; number three", "": "more; the third one"},
    "grid links": {"headings": "click 3; number three"}, "grid mouse": {"pointer": "click; right click; click it", "digits": "4"}, "mouse grid": {"digits": "click; right click", "pointer": "more"}, "grid dragging": {"pointer": "drop it here; drop it"}, "grid gliding": {"pointer": "click; back; down"},
    "mouse menu": {"menuing": "more; the third one", "pointer": "click"}, "menu mouse": {"pointer": "more; click", "menuing": "the third one"}, "mouse links": {"headings": "more; the third one", "pointer": "click; a little more"}, "mouse heading": {"headings": "click it; next one", "pointer": "click"},
    "mouse rows": {"menuing": "more; click it"}, "mouse windows": {"windowing": "more; go to the second one"}, "mouse scrolled": {"scrolls": "more; a little more; down a bit", "pointer": "click"}, "scrolled mouse": {"pointer": "more; a little more; down a bit", "": "too far"},
    "menu windows": {"windowing": "more; go to the second one; open the third one"}, "windows menu": {"menuing": "more; open the third one", "windowing": "close the second one"}, "menu links": {"headings": "the third one; more; next one"}, "links menu": {"menuing": "the third one; more; next one"},
    "links windows": {"windowing": "more; open the third one"}, "windows links": {"headings": "more; open the third one", "windowing": "the second window"}, "links scrolled": {"scrolls": "more", "": "the third one"}, "scrolled links": {"headings": "more", "": "too far"},
    "menu choices": {"formfill": "the third one; choose the second one; option two", "menuing": "more"}, "choices menu": {"menuing": "the third one; option two", "": "choose medium"}, "links choices": {"formfill": "the third one"}, "choices links": {"headings": "the third one"},
    "reading gliding": {"pointer": "faster; slower; down", "listen": "go on"}, "gliding reading": {"listen": "faster; slower; go on", "pointer": "down; stop"}, "reading links": {"headings": "more; the third one", "listen": "faster; go on"}, "paused menu": {"menuing": "go on; more; read on"}, "menu paused": {"listen": "go on; read on", "menuing": "more"},
    "captioned scrolled": {"scrolls": "a little higher; more", "captions": "bigger"}, "scrolled captioned": {"captions": "a little higher; bigger", "": "more"}, "grid captioned": {"captions": "bigger"}, "captioned grid": {"digits": "bigger"}, "table rows": {"menuing": "next row; more"},
    "links nothing": {"headings": "more; the third one", "": "down"},
}
ALIKE = "give me three more reasons; the third one was better; I want more; click bait is annoying; it went down; up to you; stop it dad; he is faster than me; right so what now; the next one is on Friday; go on holiday; more or less; back in the day; drop it off at school; the last one I saw"


def main():
    h, lost = program(); check("every part loads", not lost, lost)
    new, n = fresh(h), 0
    for states, wants in TABLE.items():
        for who, said in wants.items():
            for text in said.split("; "):
                clear(h, new); [globals()[s](h) for s in states.split()]; got, step = winner(h, text); act = step.get("act") if isinstance(step, dict) else ""; n += 1
                name, _, does = who.partition(":"); check(f"{states}: {text}: {who or 'none of them'}", got == name and (not does or act == does), f"but {got} {step}")
    for states in ("numbers", "menu", "links", "windows", "gliding", "mouse", "reading", "scrolled", "choices"):
        for text in ALIKE.split("; "): clear(h, new); globals()[states](h); got = winner(h, text); n += 1; check(f"{states}, ordinary talk: {text}", not got[0], got)
    clear(h, new); numbers(h); links(h); h.lately = [(name, at - 999) for name, at in h.lately]; check("after a while the usual order is back", winner(h, "click 3")[0] == "digits")
    h.noted("", dict(steps=[dict(do="scroll", way="down")])); check("a plain scroll counts as well", h.lately[0][0] == "scrolls"); h.noted("", dict(steps=[])); h.noted("", {}); check("what needed no part changes nothing", h.lately[0][0] == "scrolls")
    clear(h, new); print(f"{n} phrases, {len(bad)} of them went wrong"); return bool(bad)


def check(what, ok, more=""):
    if not ok: bad.append(what)
    if not ok or "," in what or ":" not in what: print("PASS" if ok else "FAIL", what, "" if ok else str(more)[:200], flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["show"]:
        h, _ = program(); new = fresh(h)
        for text in dict.fromkeys(t for wants in TABLE.values() for said in wants.values() for t in said.split("; ")): clear(h, new); globals()[sys.argv[2]](h); print(f"{text:34} {winner(h, text)}", flush=True)
        ok = False
    else: ok = main()
    import os; sys.stdout.flush(); os._exit(int(ok))          # some parts keep threads of their own
