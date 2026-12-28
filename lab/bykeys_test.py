"""Show me how, with the keyboard: what it tells him to press, where it says he is, and that it never goes on before the window says so.

    python lab/bykeys_test.py

No window, no model and no screen reader: the window is a list of controls in here with a focus that Tab and the arrows move, and the brain
is a script. So this shows what the guide makes of what a window says, and not what the programs on a real PC say.
"""
import json, re, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import bykeys, chords, guide, page

good = []


def ok(name, right, seen=""):
    good.append(bool(right)); print("PASS" if right else "FAIL", name, "" if right else f"| {str(seen)[:700]}", flush=True)


class El:
    def __init__(self, win, r): self.win, self.r = win, r
    def GetCurrentPropertyValue(self, p):
        r = self.r
        return {page.FOCUS: self.win.focus == r["id"], page.NAME: r["label"], page.VALUE: r["value"], page.TOGGLE: r["selected"], page.ENABLED: r["enabled"], 30006: r["accel"], 30007: r["letter"]}.get(p)
    CurrentBoundingRectangle = property(lambda self: Fake(**dict(zip(("left", "top", "right", "bottom"), self.r["at"]))))


class Window:
    """A practice window. keys() is his hand: nothing else in here ever moves the focus or presses."""
    def __init__(self, rows, focus=None):
        self.focus, self.title, self.url, self.did, self.down, self.ring, self.blind = focus, "Settings", "", [], set(), lambda hot: None, False
        self.rows = [dict(dict(id=i, role=role, label=label, value="", enabled=True, is_password=False, selected=None, accel="", letter="", at=(0, 40 * i, 100, 40 * i + 30), hint="", web=False), **more) for i, role, label, more in rows]
        for r in self.rows: r["el"] = El(self, r)
    def row(self, i): return next(r for r in self.rows if r["id"] == i)
    def keys(self, *keys):
        for k in keys:
            held, last = chords.read(k); code = chords.CODES.get(last) or ord(last.upper()); self.down |= {code, *(dict(ctrl=17, shift=16, alt=18)[h] for h in held)}
            ids = [r["id"] for r in self.rows if r["role"] != "Text" and not r.get("skipped")]; at = ids.index(self.focus) if self.focus in ids else -1; r = self.row(self.focus) if at >= 0 else None
            if hit := next((x for x in self.rows if chords.read(x["accel"] or "?") == (held, last) or chords.read(x["letter"] or "?") == (held, last)), None): self.use(hit) if hit["role"] != "Edit" else setattr(self, "focus", hit["id"])
            elif last == "tab": self.focus = ids[(at + (-1 if held else 1)) % len(ids)]
            elif last in ("space", "enter") and r: self.use(r)
            elif last == "down" and r["role"] == "ComboBox": r["value"] = r["all"][min(len(r["all"]) - 1, r["all"].index(r["value"]) + 1)]
            elif last in ("down", "right"): self.focus = ids[at + 1]; self.row(self.focus)["selected"] = True; r["selected"] = False
        self.ring(True)
    def use(self, r):
        self.did.append(r["label"])
        if r["role"] == "CheckBox": r["selected"] = not r["selected"]
        elif r.get("dead"): pass
        else: self.rows.append(dict(self.rows[0], id=90 + len(self.did), role="Text", label=f"{r['label']} was used", accel="", letter=""))
    def types(self, text): self.row(self.focus)["value"] = text; self.ring(True)


class Sight:
    doc, tabs = None, []
    def __init__(self, hands, hwnd, app=""): self.at, self.win, self.app = dict(window_id=1), WIN, app; self.steady()
    def steady(self):
        v = self.win; self.body, self.extra, self.url, self.title, self.blind = [dict(r, focused=r["id"] == v.focus) for r in v.rows if not r.get("own")], [dict(r, focused=r["id"] == v.focus) for r in v.rows if r.get("own")], v.url, v.title, v.blind
        self.rows, self.text = {r["id"]: r for r in self.body + self.extra if r["role"] != "Text"}, "\n".join(r["label"] for r in self.body); return self
    read = steady
    def value_of(self, r): return ("filled in" if self.win.row(r["id"])["value"] else "") if r["is_password"] else self.win.row(r["id"])["value"]
    def holds(self, x): return x["shows"] in self.text if "shows" in x else False
    def describe(self): return "\n".join(f'[{r["id"]}] {r["role"]} {r["label"]}' for r in self.body)


class Bell:
    def __init__(self, hwnd, ring): WIN.ring = ring
    def close(self): pass


class Brain:
    """Gives the first step of the script that is not done yet: what is done stands in the question."""
    def __init__(self, script): self.script, self.asked = script, []
    def ask(self, text, feed, picture=None):
        self.asked.append(text); done = len(json.loads(re.search(r"(?m)^Steps he did: (.*)$", text)[1]))
        feed(json.dumps(self.script[min(done, len(self.script) - 1)]) + "\n")


def down(code):
    """What Windows says of a key: 1 if it was pressed since it was last asked."""
    hit = code in WIN.down; WIN.down.discard(code); return int(hit)


guide.Sight, guide.Bell = Sight, Bell
guide.u = Fake(GetAsyncKeyState=down, IsWindow=lambda h: True, GetWindow=lambda *a: 0)
WIN = None


class Play:
    def __init__(self, win, script, kind=None):
        global WIN; WIN = win; self.win, self.said, self.drawn, self.ran, self.logs = win, [], [], [], []
        brain = self.brain = Brain(script)
        host = Fake(hands=None, desktop=Fake(front=None, current=lambda: Fake(at=dict(window_id=1), app="notes")), brain=lambda kind: brain, say=lambda t, exact=True: self.said.append(t), push=lambda **k: None, log=lambda *a, **k: self.logs.append((a, k)),
                    draw=Fake(show=lambda shapes, sight: self.drawn.extend(shapes)), s=Fake(asking=threading.Lock()), do=lambda *a, **k: self.ran.append(a))
        self.guide = guide.Guide(host); host.guide = self.guide
        self.guide.serve(dict(do="guide", goal="turn on dark mode", keys=True), host.desktop.current()); self.g = self.guide.lesson
    def hears(self, part, wait=5):
        """The next line with this in it. What was said before it is over."""
        end = time.time() + wait
        while time.time() < end:
            for n, x in enumerate(self.said):
                if part in x: self.said = self.said[n + 1:]; return x
            time.sleep(.02)
        return ""
    def close(self): self.guide.stop(); time.sleep(.05)


def step(on, act="click", **more): return dict(on=on, act=act, say="Do it.", **more)


# ---- words ----------------------------------------------------------------
for text, want in (("Ctrl+Shift+S", "Control Shift S"), ("Alt+F", "Alt F"), ("Alt, H, B", "Alt, then H, then B"), ("Ctrl+K Ctrl+S", "Control K, then Control S"), ("Strg+S", "Control S"), ("Ctrl+Y or F4", "Control Y"), ("F5", "F5"), ("pagedown", "Page Down")):
    ok(f"{text!r} is said as {want!r}", bykeys.spoken(text) == want, bykeys.spoken(text))
ok("a letter alone is no shortcut, it would be typed", not bykeys.steps("s") and not bykeys.steps("") and not bykeys.steps(None) and not bykeys.steps("the red one"))
ok("a guess that closes, deletes or sends is known as one", all(map(bykeys.loses, ("alt+f4", "ctrl+w", "ctrl+shift+w", "delete", "shift+delete", "ctrl+enter", "win+l", "ctrl+alt+delete", "ctrl+k ctrl+w", "alt+space, c"))) and not any(map(bykeys.loses, ("ctrl+s", "enter", "f5", "alt+down", "ctrl+shift+n"))))

G = guide.Guide(Fake()); W = Fake(rows={}, at=dict(window_id=1))
for text, goal in (("show me how to change the theme with the keyboard", "change the theme"), ("can you show me how to export this file using only the keyboard", "export this file"), ("show me with the keyboard how to add a comment", "add a comment"), ("teach me how to change the font without the mouse", "change the font")):
    ok(f"{text!r} is the guide by keys", G.quick(text, W) == dict(do="guide", goal=goal, keys=True), G.quick(text, W))
for text in ("show me how to turn on the keyboard", "show me how to remove dust from the keyboard", "show me how to turn on the on screen keyboard", "show me how to turn on dark mode", "show me how to turn on dark mode with the mouse", "show me how to turn on dark mode without the keyboard", "turn on dark mode with the keyboard",
             "show me how to do this with the keyboard", "with the keyboard", "show me how to open this with the keyboard", "show me how to change the volume in spotify with the keyboard"):
    ok(f"{text!r} is not, at once", not (G.quick(text, W) or {}).get("keys"), G.quick(text, W))
G.lesson = Fake(open=True, lending=None, request="", goal="turn on dark mode", of=0, video={}, one=False)
for text in ("show me how to do this with the keyboard", "with the keyboard", "how do i do that without the mouse", "show me with the keyboard"):
    ok(f"while a guide is open, {text!r} is the same goal by keys", G.quick(text, W) == dict(do="guide", goal="turn on dark mode", keys=True), G.quick(text, W))
ok("with the mouse is not", G.quick("show me with the mouse", W) is None and G.quick("without the keyboard", W) is None)
G.lesson.of = 4; ok("a lesson from a file goes on as it was", G.quick("with the keyboard", W) is None)

# ---- the window's own keys -------------------------------------------------
NAMES = lambda **more: [(1, "Edit", "Name", {}), (2, "Button", "Cancel", {}), (3, "Button", "Save", more)]
p = Play(Window(NAMES(accel="Ctrl+S", letter="Alt+S"), 1), [step(3, short="ctrl+shift+x"), dict(end="Saved.")])
x = p.hears("Press")
ok("where he is, and the shortcut the window names, before the letter and the model's guess", x == "You are in the Name box. Press Control S. The window names that key for the Save button.", x)
time.sleep(.8); ok("it waits, and presses nothing", p.g.open and p.g.step and not p.win.did and p.win.focus == 1 and not p.ran)
WIN.down.add(83); p.win.ring(True); time.sleep(1.8); ok("an s in his own text is not that shortcut", p.g.n == 1, p.said)
p.win.keys("ctrl+s"); ok("he presses it, and the guide goes on", p.hears("Saved.") and p.win.did == ["Save"], p.said)
ok("the model is told of the step, not of where he was", '["Do it."]' in p.brain.asked[-1] and "works with the keyboard alone" in p.brain.asked[0], p.brain.asked[-1][-300:]); p.close()

p = Play(Window(NAMES(letter="Alt+S"), 1), [step(3, short="ctrl+s")]); x = p.hears("Press")
ok("no shortcut there: the window's own letter, still no guess", "Press Alt S. That is the window's own letter for the Save button." in x, x); p.close()

# ---- a guess ---------------------------------------------------------------
p = Play(Window([(1, "Edit", "Name", {}), (3, "Button", "Save", dict(dead=True))], 1), [step(3, short="ctrl+s")]); x = p.hears("Try")
ok("the window names nothing: the model's shortcut, called a guess", "Try Control S." in x and "it is my guess" in x, x)
p.win.keys("ctrl+s"); time.sleep(2.2)
ok("a guess after which nothing changed is not taken for done", p.g.n == 1 and not p.g.past, (p.g.n, p.said))
p.g.post("order", ("says", "nothing happened")); x = p.hears("Press")
ok("then he is walked there", x.endswith("We want the Save button. Press Tab."), x); p.close()

p = Play(Window(NAMES(), 1), [step(3, short="ctrl+w")]); x = p.hears("Press")
ok("no guess that could close his work", "Control W" not in x and "Press Tab." in x, x); p.close()

# ---- one key at a time ------------------------------------------------------
p = Play(Window(NAMES(), 1), [step(3), dict(end="Saved.")]); x = p.hears("Press")
ok("Tab, when there is no other way", x == "You are in the Name box. We want the Save button. Press Tab.", x)
time.sleep(.6); ok("nothing more until he does", not p.said, p.said)
p.win.keys("tab"); x = p.hears("You are"); ok("where the focus really went, and once more", x == "You are on the Cancel button. We want the Save button. Press Tab.", x)
p.win.keys("tab"); x = p.hears("You are"); ok("there: now it is pressed", x == "You are on the Save button. Press Space.", x)
time.sleep(1.6); ok("that the focus is there is not done", p.g.n == 1 and not p.win.did)
p.win.keys("space"); ok("he presses Space, and it goes on", p.hears("Saved."), p.said)
ok("no line needs the drawing", not re.search(r"(?i)lit up|click|mouse|left|below", " ".join(p.said)), p.said); p.close()

p = Play(Window(NAMES(), 3), [step(1, "type", text="Ada")]); x = p.hears("Press"); ok("backwards when it is before", x.endswith("Press Shift Tab."), x)
p.win.keys("shift+tab"); p.hears("Cancel"); p.win.keys("shift+tab"); x = p.hears("You are"); ok("in the box: what to type", x == "You are in the Name box. Type: Ada", x); p.close()

p = Play(Window([(1, "Edit", "Name", {}), (2, "Button", "", {}), (3, "Button", "Save", dict(skipped=True)), (4, "Button", "Help", {})], 1), [step(3)]); p.hears("Press Tab")
p.win.keys("tab"); x = p.hears("You are"); ok("a button without a name is called that", "on a button without a name" in x, x)
p.win.keys("tab"); p.hears("Help"); p.win.keys("tab"); x = p.hears("all the way round"); ok("Tab does not get there: said, and another key", "Press F6" in x, x); p.close()

p = Play(Window([(1, "TabItem", "General", {}), (2, "TabItem", "Display", {}), (3, "TabItem", "Sound", {})], 1), [step(3)]); x = p.hears("Press"); ok("the arrows inside a list", "Press Down arrow." in x, x)
p.win.keys("down"); x = p.hears("You are"); ok("what an arrow selects on the way is no other step", "on the Display tab" in x and len(p.brain.asked) == 2, (x, len(p.brain.asked))); p.close()

p = Play(Window([(1, "ComboBox", "Role", dict(value="Viewer", all=["Viewer", "Commenter", "Editor"]))], 1), [step(1, "choose", text="Editor"), dict(end="Set.")]); x = p.hears("It says"); ok("a drop-down says what it holds", "It says Viewer. Press Down arrow until it says Editor." in x, x)
p.win.keys("down"); x = p.hears("It says"); ok("and what each arrow made of it", x.startswith("It says Commenter. We want Editor."), x)
p.win.keys("down"); ok("until it is right", p.hears("Set.") and p.win.row(1)["value"] == "Editor", p.said); p.close()

p = Play(Window([(1, "CheckBox", "Dark mode", dict(selected=False)), (2, "CheckBox", "Sounds", dict(selected=False))], 1), [step(1), dict(end="On.")]); p.hears("Press Space"); p.win.keys("space"); ok("a check box that changed is done", p.hears("On.", 1.5), p.said); p.close()

p = Play(Window([(1, "Edit", "Name", {}), (2, "Button", "Menu", dict(own=True))], 1), [step(2)]); p.hears("Press Tab"); p.win.keys("tab"); x = p.hears("You are"); ok("the browser's own buttons can have the focus too", x == "You are on the Menu button. Press Space.", x); p.close()

# ---- what must not happen ------------------------------------------------
p = Play(Window([(1, "Edit", "Name", {}), (3, "Button", "Delete account", dict(accel="Ctrl+D"))], 1), [step(3, warn="deletes", short="ctrl+d")]); x = p.hears("Press")
ok("what deletes has no shortcut from afar", "Control D" not in x and x.endswith("Press Tab."), x)
p.win.keys("tab"); x = p.hears("You are"); ok("and is warned of on the control, before the key", x == "You are on the Delete account button. Careful, this really deletes it. Press Space.", x); p.close()

p = Play(Window([(1, "Edit", "Password", dict(is_password=True, value="hunter2"))], 1), [step(1, "type")]); x = p.hears("password"); ok("a password is his, and never said", "I do not read it" in x and "hunter2" not in x + str(p.said) + str(p.logs), x); p.close()

p = Play(Window(NAMES(), 1), [dict(look=True)]); ok("no picture: it says it cannot, and stops", p.hears("can't lead you there") and not p.g.open, p.said); p.close()

p = Play(Window(NAMES(), 1), [step(1, "key", keys="ctrl+enter")]); x = p.hears("Press"); ok("a key of the model alone is a guess, and careful where it could send", "Careful, this can" in x and "my guess" in x, x); p.close()

# ---- keys that lose something, and keys that hit something else ------------
p = Play(Window([(1, "Edit", "Name", {}), (3, "Button", "Close", dict(accel="Alt+F4"))], 1), [step(3)]); x = p.hears("Press"); ok("Alt F4 is walked round, even if the window names it", "Alt F4" not in x and x.endswith("Press Tab."), x); p.close()

p = Play(Window([(1, "Edit", "Name", {}), (3, "Button", "Reset", dict(accel="Ctrl+R"))], 1), [step(3)]); x = p.hears("Press"); ok("nor a button that would need his yes, of whatever kind", x.endswith("Press Tab."), x)
p.win.keys("tab"); x = p.hears("You are"); ok("which is warned of as well", x.startswith("You are on the Reset button. Careful, ") and x.endswith("Press Space."), x); p.close()

p = Play(Window([(1, "Edit", "Name", {}), (3, "Hyperlink", "Delete account", dict(accel="Ctrl+D"))], 1), [step(3)]); x = p.hears("Press"); ok("a link that deletes is walked to", x.endswith("Press Tab."), x)
p.win.keys("tab"); x = p.hears("You are"); ok("and warned of", "Careful, this really deletes it. Press Enter." in x, x); p.close()

p = Play(Window([(1, "Edit", "Message", {}), (3, "Button", "Send", dict(accel="Ctrl+Enter"))], 3), [step(3, "key", keys="enter")]); x = p.hears("Press"); ok("Enter on a Send button is warned of, though the model said nothing", "Careful, this really sends it." in x, x); p.close()
p = Play(Window([(1, "Edit", "Message", {}), (3, "Button", "Send", {})], 3), [step(None, "key", keys="enter")]); x = p.hears("Press"); ok("also when the model names no control", "Careful, this" in x, x); p.close()
p = Play(Window([(1, "Edit", "Message", {}), (3, "Button", "Send", {})], 1), [step(1, "key", keys="enter")]); x = p.hears("Press"); ok("and Enter in a box, which often sends it", "Careful, this can" in x and "my guess" in x, x); p.close()
p = Play(Window([(1, "Edit", "Search", {})], 1), [step(1, "key", keys="enter")]); x = p.hears("Press"); ok("but not in a search box", "Careful" not in x and "Press Enter." in x, x); p.close()
p = Play(Window([(1, "ListItem", "A mail", {})], 1), [step(1, "key", keys="#")]); x = p.hears("Press"); ok("a sign alone may do anything", "Careful, this can" in x, x); p.close()

p = Play(Window(NAMES(), 1), [dict(act="do", say="Press Alt+F4 to close it.")]); x = p.hears("Alt+F4"); ok("a key in the model's own words is a guess too, and careful", x.index("Careful") < x.index("Alt+F4") and "my guess" in x, x); p.close()
p = Play(Window(NAMES(), 1), [dict(act="do", say="Open the Settings app.")]); x = p.hears("Settings"); ok("words without a key stay as they are", x == "You are in the Name box. Open the Settings app.", x); p.close()

p = Play(Window(NAMES(), 3), [step(3)]); p.hears("Press Space"); p.win.keys("shift+tab", "space"); time.sleep(1); ok("Space on another control is not this step", p.win.did == ["Cancel"] and not any(x.say == "Do it." for x in p.g.past), p.said); p.close()

p = Play(Window([(1, "Edit", "Name", {}), (3, "Button", "Bold", dict(letter="Alt, H, B"))], 1), [step(3)]); p.hears("then B"); WIN.down.add(66); p.win.ring(True); time.sleep(2); ok("a b in his text is not Alt, then H, then B", p.g.n == 1 and not p.g.step.hit, p.said)
WIN.down.add(18); p.win.ring(True); time.sleep(.4); WIN.down.add(72); p.win.ring(True); time.sleep(.4); WIN.down.add(66); p.win.ring(True); time.sleep(2); ok("all three are", p.g.n == 2, p.said); p.close()

p = Play(Window(NAMES(accel="Ctrl+S"), 1), [step(3)]); p.hears("Control S"); p.g.host.desktop.front = 7; guide.native.u.GetWindowThreadProcessId = lambda h, out: setattr(out._obj, "value", h.value); time.sleep(.5); WIN.down.update({17, 83}); time.sleep(.5); p.g.host.desktop.front = None; time.sleep(2)
ok("the same shortcut in another window is not this step", p.g.n == 1 and not p.win.did, (p.g.n, p.said)); p.close()

p = Play(Window(NAMES(), 1), [step(3)]); p.hears("Press"); p.win.focus = None; p.win.ring(True); x = p.hears("can't read", 4); ok("focus on something it cannot read: it says so", "I can't read where the focus is." in x, x)
ok("nothing was pressed in any of these for him", not p.ran and not p.win.did); p.close()

print(f"{sum(good)} of {len(good)}"); sys.exit(sum(good) != len(good))
