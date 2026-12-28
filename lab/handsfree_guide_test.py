"""docs/HANDSFREE.md and the short list in docs/COMMANDS.md: every phrase in their tables is taken at once, by the part that the table is about. No window, no model, no sound.

    python lab/handsfree_guide_test.py            all of it
    python lab/handsfree_guide_test.py try "scroll left" ...      which part takes these words, in each state

All parts are there, in their order, so a phrase that another part takes away is found as well. Only their quick() is asked: what comes of it on a
real window is told by the tests of each part. A phrase that means something only after another one stands in AFTER, with the state it needs.
"""
from here import LAB, ROOT
import os, re, sys, tempfile, threading, time, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
import access, retouch, glide, host, listen, menuing, parts, pilot, reflex, scrolls, words
Fake, bad, DOCS = types.SimpleNamespace, [], Path(LAB).parent / "docs"


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else more); bad.append(what) if not ok else None


# ---- what is in front of him ----------------------------------------------------
def row(i, role, label, value=None, **more): return dict(dict(id=i, role=role, label=label, value=value, web=True, enabled=True, selected=None, focused=False, hint="", at=(0, 20 * i, 90, 20 * i + 18), is_password=False), **more)


class Page:
    """A shop in Chrome with two tabs, a form and a menu. Nothing on it can be pressed: whoever tries it fails."""
    at, app, title, url, painted, hasty, blind, canvas, doc, hwnd = dict(window_id=1, pid=1), "chrome.exe", "Shop", "https://shop.example/lamps", None, False, False, False, None, 1
    tabs = [dict(id=90, label="Shop", selected=True, role="TabItem"), dict(id=91, label="News", selected=False, role="TabItem")]
    body = [row(1, "Edit", "Search"), row(2, "Button", "Share"), row(3, "Edit", "Full name"), row(4, "CheckBox", "Newsletter", selected=False), row(5, "Hyperlink", "Prices", "https://shop.example/prices"),
            *(row(n, "ListItem", x, selected=False) for n, x in enumerate(("Budget", "Letter", "Notes", "Plan", "Recipes"), 6)), row(11, "TreeItem", "Documents", selected=False), row(12, "Button", "File")]
    rows = {r["id"]: r for r in body}; labels, text = [], "Shop"
    def tap(self, *a): pass
    def read(self): return self
    recent = steady = glance = lambda self, *a: self
    def stir(self): pass
    def cursor(self): return self.rows[3]
    def value_of(self, r): return r["value"] or ""


class App(Page):
    """The same without a page in it: a normal program."""
    app, title, url, tabs, at, hwnd = "notepad.exe", "Letter", "", [], dict(window_id=2, pid=2), 2
    tap = property(lambda self: (_ for _ in ()).throw(AttributeError("tap")))


class Desktop:
    seen, numbers, front, open = {}, {}, None, None
    now = Page()
    def current(self): return self.now
    def windows(self): return []
    def describe(self, w=None): return ""
    def allowed(self, p): return True
    def rolling(self): return False
    def has(self, name): return name in ("discord", "calculator")
    def running(self, name): return dict(window_id=77, id=77) if name in ("discord", "calculator") else None
    def elsewhere(self, pick, here=None): return None


class Nobody:
    """Any question to it is answered with nothing."""
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        return self
    def __call__(self, *a, **k): return None
    def __bool__(self): return False
    def __iter__(self): return iter(())


class Session:
    """What the parts ask of the app. Whatever is not here is not there."""
    log, speak = staticmethod(lambda *a, **k: None), staticmethod(lambda text: None)
    def __getattr__(self, name): return getattr(Nobody(), name)
    def __init__(self):
        self.pushed, self.state, self.mode, self.data, self.desktop, self.recent = [], "live", "", Path(tempfile.mkdtemp(prefix="handsfree-")), Desktop(), []
        self.push = lambda **m: self.pushed.append(m); self.ears, self.dictation, self.voice = Fake(talking=False, whole=False), Fake(on=False), Fake(kind="local")
        self.terppilot = pilot.TerpPilot(None, None, lambda *a, **k: False, lambda k, **f: None); self.host = self.terppilot.host = host.Host(self)
    def approve(self, *a, **k): return False


# ---- what came before -------------------------------------------------------------


class Box:
    """The box with the cursor, as retouch.py reads it."""
    text = "Hello Sam. We meet on Tuesday at 3. Bring the red folder."
    def __init__(self, host): pass
    def id(self): return 1
    def read(self, line=False): return retouch.State(self.text, 22, 29, line=(0, len(self.text)))


def load():
    """All parts, in their order. A folder of its own keeps them from anything he has."""
    global S, A
    S = Session(); S.host.fill(S.host.addons, host.ADDONS, parts.now())
    A = S.host.addons; retouch.Place = Box


def before(state=""):
    """Nothing is up and nothing was said just now, but for this one thing."""
    glide.now = None; A["digits"].shown, A["digits"].gone = None, 0.0; A["pointer"].spoken, A["pointer"].held = -1e9, None; A["windowing"].at = A["headings"].when = 0.0; A["menuing"].now = A["scrolls"].last = A["listen"].book = None
    A["listen"].reading = False; A["formfill"].offered, A["dwell"].on, A["barsize"].changed, access.wants["size"] = (0.0, 0, None, []), None, -1e9, 100; now, window = time.time(), Page(); Desktop.now, S.lastly = window, "Hello there."
    items = [dict(id=(n,), name=x, kind="link", off=False) for n, x in enumerate(("Prices", "News", "Help"), 1)]
    if state in ("numbers", "grid"): A["digits"].shown = Fake(grid=[(0, 0, 900, 900)] if state == "grid" else None, marks={n: dict(label="") for n in range(1, 60)}, hwnd=1)
    elif state == "mouse": A["pointer"].spoken = time.monotonic()
    elif state == "gliding": glide.now = Fake(end=threading.Event(), way=(1, 0), pace=1)
    elif state == "dragging": A["pointer"].held = dict(since=time.monotonic(), hwnd=1, at=(5, 5), frame=None, name="Budget")
    elif state == "windows": A["windowing"].at, A["windowing"].told_, A["windowing"].here = now, [(1, 1), (2, 2), (3, 3)], 1
    elif state in ("links", "table"): o = A["headings"]; o.when, o.last, o.kind, o.talk = now, 1, "link", Fake(what="link", those=items, n=9, at=3); o.places[1] = dict(id=(1,), table=state == "table")
    elif state == "menu": A["menuing"].now = menuing.Offer(window, "page", ["New", "Open", "Save as"])
    elif state == "list": A["menuing"].now = menuing.Offer(window, "rows", ["Budget", "Letter", "Notes", "Plan"])
    elif state == "choices": A["formfill"].offered = now, 1, (3,), ["Small", "Medium", "Large"]
    elif state == "reading": A["listen"].book = b = listen.Book("Shop", window.url, [(False, "One. Two. Three.")]); b.at, b.when, b.hwnd = 1, time.monotonic(), 1; A["listen"].reading = True
    elif state == "paused": before("reading"); A["listen"].reading = False
    elif state == "resting": A["dwell"].on = object()
    elif state == "scrolled": A["scrolls"].last = scrolls.Last(1, dict(way="down"), now)
    elif state == "bigger": A["barsize"].changed, access.wants["size"] = time.monotonic(), 150
    elif state == "program": Desktop.now = App()
    elif state: raise KeyError(state)


STATES = ("", "numbers", "grid", "mouse", "gliding", "dragging", "windows", "links", "table", "menu", "list", "choices", "reading", "paused", "resting", "scrolled", "bigger", "program")


def takes(said, state=""):
    """Who takes these words at once: the "do" of a part, or for what needs none "stop", "mode", "short" or "bye"."""
    before(state); S.terppilot.spoken = S.terppilot.goal = said
    if step := S.host.quick(said, Desktop.now): return getattr(step, "kind", None) or step["do"]
    if words.mode(said): return "mode"
    if words.is_goodbye(said): return "bye"
    if words.is_stop(said): return "stop"
    return "short" if reflex.find(said, Desktop.now, desktop=Desktop()) else ""


# ---- the guide --------------------------------------------------------------------
# heading: the parts its phrases may go to. "short", "mode", "stop" and "bye" are those of reflex.py and words.py, which belong to no part
PARTS = {"Three ways in": "numbers narrate headings windowing barsize ease patience hello stop", "Setting it up, with a helper": "numbers stop", "Always": "stop short hello narrate mode bye", "Press anything by its number": "numbers", "The mouse": "pointer dwell stop",
         "The keyboard": "keyboard sys retouch", "Write and correct": "retouch spell mode", "Read and get around": "narrate listen headings scrolls short web", "Forms": "field formcheck stop", "Menus and lists": "menuing", "Windows": "windowing short sys", "Easier to see, hear and type": "barsize ease",
         "More time to speak": "patience", "What it asks before it does it": "keyboard pointer windowing numbers", "What does not work yet": "sys narrate"}
# what means something only after something else: the state it needs, under its heading
AFTER = {"Three ways in": dict(numbers="click 14"),
         "Press anything by its number": dict(numbers="Click 14.|14.|Right click 14.|Double click 14.|Type hello into 7.|Hover over 14.|Drag 5 to 12.|Bigger numbers.", grid="Four.|Click here."),
         "The mouse": dict(gliding="Faster.|Slower.|Other way.|Down.", mouse="A little more.|Right 200.|Click.|Double click.|Right click.", dragging="Drop it here.|Let go.", resting="Next one is a right click.|Next one is a double click.|Next one is a drag."),
         "The keyboard": dict(program="Save."), "Read and get around": dict(reading="Read that again.|How much is left?|Go on.|stop reading", links="More.|Open the third one.", table="Next row.", scrolled="Too far.|A little more."),
         "Forms": dict(choices="Choose the third one."), "Menus and lists": dict(menu="The third one.|Choose save as.|Close the menu."), "Windows": dict(windows="Go to the second one.")}
NAMES = {"Hey Terp", "done", "turn off", "Skip", "back", "Write and correct"}          # the phrase itself, answers to a part that listens by itself (fields_test.py, spelling_test.py), half a sentence, and a heading


def phrases(text):
    """[(heading, phrase)] for all that stands in quotes. Not only the tables: what is said to work further up has to work too."""
    out, head = [], ""
    for line in text.splitlines():
        head = line[3:] if line.startswith("## ") else head
        out += [(head, x) for x in re.findall(r'"([^"]+)"', line) if x not in NAMES]
    return list(dict.fromkeys(out))


def wrong(head, said):
    """Why this phrase does not belong there, or nothing."""
    state = next((k for k, all_ in AFTER.get(head, {}).items() if said in all_.split("|")), "")
    got = takes(said, state)
    return "" if got in PARTS.get(head, "").split() and got else f"goes to {got or 'the model'}" + (f" (after: {state})" if state else "")


if __name__ == "__main__":
    load()
    if sys.argv[1:2] == ["try"]:
        for said in sys.argv[2:]: print(f"{said:40}", {state or "at any time": got for state in STATES if (got := takes(said, state))})
        os._exit(0)
    check("every part is there", not S.host.failed, S.host.failed)
    text = (DOCS / "HANDSFREE.md").read_text("utf-8"); all_ = phrases(text)
    for head, said in all_: why = wrong(head, said); check(f"{head}: {said}", not why, why)
    for head, states in AFTER.items():
        for x in [x for these in states.values() for x in these.split("|")]: (head, x) in all_ or check(f"{x} is still in the guide, under {head}", False)
    part = (DOCS / "COMMANDS.md").read_text("utf-8").split("## Without hands, or without the screen")[1].split("\n## ")[0]; few = [x for _, x in phrases(part)]
    check("the short list has twelve", len(few) == 12, len(few))
    for said in few: got = takes(said); check(f"COMMANDS.md: {said}", got not in ("", "model"), "goes to the model")
    check("a phrase that is nobody's is noticed", wrong("Forms", "Next feeling.") and wrong("Forms", "Press enter.") and wrong("Windows", "Go to the ninth thing."))
    print(f"{len(all_) + len(few)} phrases:", "all right" if not bad else f"{len(bad)} wrong"); sys.stdout.flush(); os._exit(bool(bad))          # some parts still watch something, and would keep it open
