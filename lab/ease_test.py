"""ease.py: Magnifier, Narrator, Sticky Keys and the rest of Windows' own help, by voice.

    python lab/ease_test.py        no window and no model: his words, his yes, and every setting there and back

Windows is a stand-in here, behind the same call with the same structures, so nothing of his changes. On his own Windows the settings are only read.
"""
from here import LAB, ROOT, SCRATCH
import ctypes as c, json, os, sys, tempfile, threading, time, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import ease, host, pilot, reflex, system, tweaks, undo
from ease import APPS, KEYS, PAGES, THINGS, Dial, Ease
S, good, OUT = None, [], Path(tempfile.mkdtemp(prefix="ease-"))
CI = bool(os.environ.get("GITHUB_ACTIONS"))


def check(name, f):
    try: ok, why = f() if callable(f) else f, ""
    except Exception as e: ok, why = False, repr(e)[:300]
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, why, "" if ok or why else f"| it said: {S.said[-1:]} asked: {S.asked[-1:]}"[:500] if S else "", flush=True)


# ---- sizes, and his own Windows, only read ------------------------------------------
check("the structures are as big as Windows wants them", [c.sizeof(x) for x in (ease.Sticky, ease.Toggle, ease.Filter, ease.Mouse, ease.Contrast, ease.Flash, ease.Frames)] == [8, 8, 24, 28, 16, 56, 8])
REAL = {id: (x.read, x.write) for id, x in THINGS.items()}
if sys.platform == "win32":
    for id, x in THINGS.items(): check(f"this Windows tells how {id} is set", lambda: x.word(x.read()) or True)
    if CI:                                  # a Windows that is thrown away afterwards. The contrast and the programs change what others see, so not those
        for id in ("sticky", "filter", "toggle", "mousekeys", "flash", "trails", "animations", "speed", "caret", "double"):
            def round_(x=THINGS[id]):
                was = x.read(); new = (x.low + 4 if was != x.low + 4 else x.low + 7) if isinstance(x, Dial) and x.low < 100 else 700 if isinstance(x, Dial) else x.off if x.same(was, x.on) else x.on
                x.write(new); ok = undo.until(lambda: x.same(x.read(), new), 3); x.write(was); return ok and undo.until(lambda: x.same(x.read(), was), 3)
            check(f"{id}: really there and back", round_)


# ---- a Windows to try it on -----------------------------------------------------------
class Pretend:
    """What SystemParametersInfo keeps, in Windows' own structures."""
    def __init__(s):
        s.held = {a: k(size=c.sizeof(k), flags=0x1FE) for k, a in KEYS.values()} | {0x42: ease.Contrast(size=16, flags=0x7E), 0x40: ease.Flash(size=56, flags=2), 0x48: ease.Frames(size=8, move=1)}
        s.held[0x32].wait, s.held[0x36].most = 1000, 80; s.plain = {0x70: 10, 0x2006: 1, 0x5E: 0, 0x1042: 1}; s.double, s.deaf, s.calls, s.scheme = 500, False, [], None
        s.apps, s.pressed, s.launched, s.filter, s.shortcut, s.zoomed, s.sticky, s.scale = set(), [], [], 0, 1, 200, "510", 100
    def call(s, action, size, data, keep):
        s.calls.append((action, keep))
        if action in s.held: assert size == c.sizeof(s.held[action]); c.memmove(data, c.byref(s.held[action]), size); return 1
        if action in s.plain: c.cast(data, c.POINTER(c.c_int))[0] = s.plain[action]; return 1
        assert keep == 3
        if s.deaf: return 0
        if action - 1 in s.held:
            c.memmove(c.byref(s.held[action - 1]), data, size)
            if action == 0x43: at = s.held[0x42].scheme; s.scheme = at and c.wstring_at(at); s.held[0x42].scheme = None
        elif action == 0x20: s.double = size
        elif action == 0x5D: s.plain[0x5E] = size
        else: s.plain[action - 1] = data or 0
        return 1
    def press(s, *codes):
        s.pressed.append(codes)
        if s.deaf: return
        for id, (exe, keys) in APPS.items():
            if codes == keys: s.apps ^= {id} if id != "magnifier" else s.apps & {id}
        if codes == (ease.WIN, ease.CTRL, 0x43): s.filter ^= s.shortcut
        if codes[-1] in (0xBB, 0xBD): s.zoomed = max(100, min(1600, s.zoomed + (100 if codes[-1] == 0xBB else -100)))
    def launch(s, what):
        s.launched.append(what)
        if not s.deaf: s.apps |= {id for id, (exe, _) in APPS.items() if what.casefold().endswith(exe)}
    def look(s, path, name):
        return {"Flags": (s.sticky, 1), "Active": (s.filter, 4), "HotkeyEnabled": (s.shortcut, 4), "Magnification": (s.zoomed, 4), "TextScaleFactor": (s.scale, 4)}[name]
    def all(s): return {id: x.read() for id, x in THINGS.items()}
def start():
    global W
    W = Pretend(); ease.u = types.SimpleNamespace(SystemParametersInfoW=W.call, GetDoubleClickTime=lambda: W.double); ease.press, ease.native = W.press, types.SimpleNamespace(launch=W.launch); ease.tweaks = types.SimpleNamespace(look=W.look, Tweaks=types.SimpleNamespace(build=lambda: 26100))
    ease.runs, THINGS["double"].read = lambda id: int(id in W.apps), lambda: W.double; S.asked.clear(); S.said.clear(); S.yes = True; S.terppilot.past.__init__(); S.opened.clear()
REALLY = undo.until
ease.undo.until = lambda test, wait, every=.02, real=undo.until: real(test, min(wait, .15), .01)


class Script:
    lines, asked = [], 0
    def ask(s, prompt, on_text=None, picture=None):
        s.asked += 1
        if not s.lines: raise RuntimeError("the model was needed")
        text = "\n".join(json.dumps(x) for x in s.lines.pop(0)) + "\n"; on_text(text); return text
    def drop(s): return False
class Session:
    push = log = staticmethod(lambda *a, **k: None); hands = None; state = "live"; hush = False; data = OUT; speak = staticmethod(lambda t: None)
    def __init__(s):
        s.desktop = types.SimpleNamespace(current=lambda: None, numbers={}, front=None, windows=lambda: [], describe=lambda w=None: "", allowed=lambda p: False, open=None, seen={}, rolling=lambda: False)
        s.yes, s.asked, s.said, s.opened = True, [], [], []; s.terppilot = pilot.TerpPilot(None, Script(), s.approve, lambda k, **f: None); s.host = s.terppilot.host = host.Host(s); s.ease = Ease(s.host)
        s.host.addons |= dict(system=types.SimpleNamespace(DO={"sys"}, do_settings=lambda step, window: s.opened.append(step["to"])), tweaks=tweaks.Tweaks(s.host), ease=s.ease)
    def approve(s, what, item="", who="", many=()): s.asked.append((what, "\n".join(many) or item)); return s.yes() if callable(s.yes) else s.yes
    def go(s, text, *turns): s.terppilot.brain.lines = [list(t) for t in turns]; r = s.terppilot.run(text, None, 8, s.desktop); s.said.append(r["say"]); return r
S = Session(); go = S.go; end = dict(do="done", say="ok"); step = lambda what, to: dict(do="ease", what=what, to=to)
q = lambda t, window=None: (s := S.ease.quick(reflex.plain(t), window)) and {k: v for k, v in s.items() if k != "more"}

# ---- his words ------------------------------------------------------------------------
start()
SAYS = {"magnifier": {"on": ["turn on the magnifier", "Magnifier on.", "open magnifier", "can you start the magnifying glass please", "enable the screen magnifier"], "off": ["magnifier off", "close the magnifier", "turn the magnifier off"], "in": ["zoom in with the magnifier", "magnifier zoom in"], "out": ["magnifier zoom out"], "?": ["is the magnifier on"]},
        "narrator": {"on": ["turn on narrator", "start Narrator", "narrator on"], "off": ["turn off narrator", "stop the narrator", "close narrator"]}, "keyboard": {"on": ["on-screen keyboard", "open the on-screen keyboard", "show me the onscreen keyboard", "bring up the on-screen keyboard"], "off": ["close the on-screen keyboard", "hide the on-screen keyboard"]},
        "captions": {"on": ["turn on live captions", "live captions on", "show live captions"], "off": ["turn off live captions"]}, "contrast": {"on": ["high contrast on", "turn on high contrast", "turn on high contrast mode"], "off": ["turn high contrast off", "disable high contrast"]},
        "filters": {"on": ["turn on color filters", "turn on the colour filter", "enable color blind mode"], "off": ["color filters off"]}, "sticky": {"on": ["turn on sticky keys", "sticky keys on", "Enable sticky keys again"], "off": ["turn off sticky keys", "disable sticky keys"], "?": ["is sticky keys on", "are sticky keys on"]},
        "filter": {"on": ["turn on filter keys"], "off": ["filter keys off"]}, "toggle": {"on": ["turn on toggle keys"]}, "mousekeys": {"on": ["mouse keys on", "turn on mouse keys"]}, "flash": {"on": ["flash the screen when there is a sound", "flash my screen on sounds", "turn on visual alerts"], "off": ["stop flashing the screen", "turn off visual alerts"]},
        "trails": {"on": ["turn on mouse trails"], "off": ["pointer trails off"]}, "animations": {"off": ["turn off animations", "turn animations off", "turn off the animations in Windows"], "on": ["turn on windows animations", "I want animations in Windows"]},
        "speed": {"more": ["make the mouse faster", "make my mouse pointer go a bit faster", "speed up the mouse"], "less": ["slow down the mouse", "make the pointer slower"], "12": ["mouse speed 12", "set the mouse speed to twelve"]},
        "caret": {"more": ["make the text cursor thicker", "thicker text cursor", "make the cursor thicker"], "less": ["make the text cursor thinner"], "5": ["set the text cursor thickness to five"]}, "double": {"more": ["slower double click", "make the double click slower", "give me more time to double click"], "less": ["faster double click"], "700": ["set the double click time to 700"]},
        "text": {"150": ["set the text size to 150 percent"], "": ["make the text bigger everywhere", "make text bigger in Windows"]}, "pointer": {"": ["bigger mouse pointer", "make the mouse pointer bigger", "make the cursor bigger", "make the mouse pointer yellow", "change the pointer color"]},
        "mono": {"on": ["mono audio on", "turn on mono audio"], "": ["play all sounds in mono"]}, "all": {"": ["make everything bigger", "make everything on the screen a bit larger"]}, "": {"?": ["what accessibility settings are on"]}}
for id, ways in SAYS.items():
    for to, all_ in ways.items(): check(f"{id or 'all'} {to}: {all_}", lambda: not (wrong := [(t, q(t)) for t in all_ if q(t) != step(id, to)]) or print("     ", wrong))
OTHER = ["zoom in", "zoom out", "bigger", "make the text bigger", "make your text bigger", "bigger numbers", "dark mode", "turn on captions", "turn off the captions", "keyboard", "open the keyboard settings", "magnifier settings", "I turned on the magnifier yesterday", "don't turn on narrator", "how do I turn on sticky keys", "what does the magnifier do",
         "the narrator was great", "who is the narrator", "stop the narrator from talking", "turn on the magnifier and open chrome", "high contrast photos", "search for high contrast wallpaper", "the contrast is too high", "move the mouse left", "mouse up a little", "mouse grid", "faster", "slower", "speed up", "speed up the video", "double click", "double click 14", "double click the file",
         "right click", "put the cursor after hello", "make the line thicker", "make it bigger", "make the text yellow", "make the window bigger", "play the flash game", "turn on the flashlight", "turn on the light", "turn off the sound", "add an animation", "set the text size to 14", "set text size 150", "turn off the sticky keys popup", "sticky notes on", "buy a bigger mouse",
         "a yellow pointer dog", "live captions are great", "where is the cursor", "color filters for my camera", "press control shift t", "make everything bold", "the mouse is slow", "mouse keys are", "stop the animation", "I need animations", "use high contrast colors", "get rid of the animations", "use a color filter", "make the arrow red", "make the arrow bigger", "turn on", "is it on", "type turn on narrator"]
check("ordinary talk and other parts' phrases are left alone", lambda: not (hits := [(t, q(t)) for t in OTHER if q(t)]) or print("     ", hits))
check("animations in PowerPoint are those of his slides", not q("turn off animations", types.SimpleNamespace(app="POWERPNT.EXE")) and q("turn off animations", types.SimpleNamespace(app="notepad.exe")))
t = time.perf_counter(); [q(x) for x in OTHER * 20]; ms = (time.perf_counter() - t) * 1000 / len(OTHER) / 20; check(f"{ms:.3f} ms to look at a sentence", ms < 3)
T = S.host.addons["tweaks"]; check("Sticky Keys itself is ours, the question after five times Shift stays with tweaks.py", lambda: all(S.host.quick(t, None) == step("sticky", to) | dict(more=True) for t, to in (("turn on sticky keys", "on"), ("turn off sticky keys", "off"), ("disable the sticky keys", "off")))
      and all(S.host.quick(t, None)["do"] == "tweak" for t in ("turn off the sticky keys popup", "disable the sticky keys question", "turn off the sticky keys shortcut", "turn on the sticky keys pop up")) and T.find("sticky keys") == ([], False) and T.find("sticky keys popup") == (["sticky"], False))

# ---- there and back ---------------------------------------------------------------------
def there_and_back(id):
    bad = []
    for to in ("on", "off") if not isinstance(THINGS[id], Dial) else ("more", "less"):
        start(); x = THINGS[id]
        x.write(x.low + 2 * x.step if isinstance(x, Dial) else x.on if to == "off" else x.off); S.terppilot.past.__init__(); W.launched.clear()
        was, brain = W.all(), S.terppilot.brain.asked; r = go(SAYS[id].get(to, [f"turn {to} {ease.NAMES.get(id, '').replace(' ?', ' ').replace('?', '').split('|')[0]}"])[0]); now = W.all()
        if r["status"] != "done" or S.asked or S.terppilot.brain.asked != brain: bad.append((to, "his own words, and it asked", r, S.asked))
        if [k for k in was if was[k] != now[k]] != [id] or x.word(now[id]) not in S.said[-1] or " now" not in S.said[-1]: bad.append((to, was[id], now[id], S.said))
        go("undo that")
        if W.all() != was or "Put back" not in S.said[-1]: bad.append((to, "undo", W.all()[id], S.said[-1]))
    return not bad or print("     ", bad[:2])
for id in THINGS: check(f"{id}: said, done, read back, and undo that; nothing else moved", lambda: there_and_back(id))
def others(id, action):
    start(); was = W.held[action].flags, bytes(W.held[action])[8:]; go(SAYS[id]["on"][0]); return W.held[action].flags == was[0] | 1 and bytes(W.held[action])[8:] == was[1]
check("the other switches and numbers in the same structure stay", lambda: all(others(id, KEYS[id][1]) for id in KEYS))
check("the question he had switched off with tweaks.py does not come back with Sticky Keys", lambda: (start(), setattr(W, "sticky", "506"), go("turn on sticky keys"))[2]["status"] == "done" and not W.held[0x3A].flags & 4 and W.held[0x3A].flags & 1)
def theme():
    start(); mine = c.create_unicode_buffer("High Contrast Black"); W.held[0x42].scheme = c.addressof(mine); freed = []; ease.k = types.SimpleNamespace(LocalFree=freed.append)
    return go("high contrast on")["status"] == "done" and W.scheme == "High Contrast Black" and freed and set(freed) == {c.addressof(mine)}
check("his own contrast theme goes along, and Windows gets its memory back", theme)
check("already so: said, nothing written, and what he may have meant", lambda: (start(), go("turn off sticky keys"))[1]["status"] == "done" and "already" in S.said[-1] and "sticky keys question" in S.said[-1] and all(keep == 0 for _, keep in W.calls))
check("the sentence it offers there is one that works", lambda: S.host.quick("turn off the sticky keys question", None)["do"] == "tweak")
check("is it on: only looked", lambda: (start(), go("is sticky keys on"))[1]["status"] == "done" and S.said[-1] == "Sticky Keys: off." and all(keep == 0 for _, keep in W.calls))
check("what is on: all of them", lambda: (start(), go("mouse keys on"), go("turn on narrator"), go("what accessibility settings are on"))[3]["status"] == "done" and "Narrator" in S.said[-1] and "Mouse Keys" in S.said[-1] and "Magnifier" not in S.said[-1])
check("as fast as it goes, and then no further", lambda: (start(), [go("make the mouse faster") for _ in range(4)], go("make the mouse faster"))[2]["status"] == "done" and W.plain[0x70] == 20 and "already, and that is as far" in S.said[-1])
check("a number that is not there", lambda: (start(), go("mouse speed 40"))[1]["status"] != "done" and "1 to 20" in S.said[-1] + str(S.ease and "") or "1 to 20" in str(go("mouse speed 40")))
check("a double click he has made slower than the page can: more does not make it faster", lambda: (start(), setattr(W, "double", 1500), go("slower double click"))[2]["status"] == "done" and W.double == 1500)

# ---- programs and shortcuts ----------------------------------------------------------------
check("Narrator: he hears who talks now", lambda: (start(), go("turn on narrator"))[1]["status"] == "done" and "I stay quiet" in S.said[-1] and W.launched[0].casefold().endswith(("\\narrator.exe", "/narrator.exe")) and not W.pressed)
check("a program that runs is not started twice, and a toggle is never pressed blind", lambda: (start(), W.apps.add("narrator"), go("turn on narrator"), W.apps.clear(), go("turn off live captions"))[4]["status"] == "done" and not W.launched and not W.pressed)
check("live captions on Windows 10: said, nothing pressed", lambda: (start(), setattr(ease.tweaks.Tweaks, "build", lambda: 19045), go("turn on live captions"))[2]["status"] != "done" and "22H2" in str(S.said) and not W.pressed)
def locked():
    start(); W.apps.add("magnifier"); press, n = W.press, []
    ease.press = lambda *codes: n.append(1) or len(n) > 1 and press(*codes); return go("magnifier off")["status"] == "done" and len(n) == 2
check("Magnifier locked to a screen needs the key twice", locked)
check("magnifier zoom in, and undo", lambda: (start(), W.apps.add("magnifier"), go("magnifier zoom in"))[2]["status"] == "done" and W.zoomed == 300 and "300 percent" in S.said[-1] and go("undo that") and W.zoomed == 200)
check("undo a zoom when Magnifier was closed since: it is not opened again", lambda: (start(), W.apps.add("magnifier"), go("magnifier zoom out"), W.apps.clear(), W.pressed.clear(), go("undo that")) and not W.pressed and "closed" in S.said[-1])
check("zoomed out as far as it goes: undo does not zoom in", lambda: (start(), W.apps.add("magnifier"), setattr(W, "zoomed", 100), go("magnifier zoom out"), go("undo that")) and W.zoomed == 100)
def half():
    """Windows takes the first of the two parts of its animations, and not the second."""
    start(); real, W.held[0x48].move = ease.set_moving, 1; was = THINGS["animations"].read()
    THINGS["animations"].write = lambda to: real((to[0], 1))
    try: r = go("turn off animations")
    finally: THINGS["animations"].write = real
    return r["status"] != "done" and THINGS["animations"].read() == was
check("only half of it took: it is put back, and not called done", half)
def slow():
    """The way back takes longer than a second is long for the stand-in."""
    start(); real, at = THINGS["filters"].write, []
    def later(on): at.append(threading.Timer(.4, real, (on,))); at[-1].start()
    wait, ease.undo.until = ease.undo.until, lambda test, wait, every=.02: REALLY(test, wait / 4, .01)
    THINGS["filters"].write = later
    try: go("turn on color filters"); go("undo that")
    finally: THINGS["filters"].write, ease.undo.until = real, wait
    return not W.filter and "Put back" in S.said[-1]
check("a way back that takes its time is waited for", slow)
check("zoom out while it is closed would open it, so nothing is pressed", lambda: (start(), go("magnifier zoom out"))[1]["status"] != "done" and not W.pressed)
check("colour filters with their shortcut off: the page, and why; nothing pressed or written", lambda: (start(), setattr(W, "shortcut", 0), go("turn on color filters"))[2]["status"] == "done" and S.opened == ["color filter"] and "shortcut" in S.said[-1] and not W.pressed)
for id, t in {"text": "set the text size to 150 percent", "pointer": "bigger mouse pointer", "mono": "mono audio on", "all": "make everything bigger"}.items():
    check(f"{t}: Windows' own page, and he hears that he has to do it there", lambda: (start(), go(t))[1]["status"] == "done" and S.opened == [PAGES[id][0]] and "I opened" in S.said[-1] and "now" not in S.said[-1].split() and "Done" not in S.said[-1] and all(keep == 0 for _, keep in W.calls) and not S.terppilot.past.done)
check("the text size it has now", lambda: (start(), setattr(W, "scale", 125), go("make the text bigger everywhere"))[2] and "125 percent" in S.said[-1])
check("every page has an address", lambda: all(x in system.PAGES for x in [p[0] for p in PAGES.values()] + [x.page for x in THINGS.values()]))
check("and can be opened by the name it is told by", lambda: all((m := system.SETTING.fullmatch(f"open {x.page} settings")) and m[2] in system.PAGES and m[2] in system.PLAIN for x in THINGS.values()))

# ---- his yes, and what goes wrong --------------------------------------------------------------
def serve(said, *steps):
    """What he was asked at each step, after he said this."""
    start(); S.terppilot.spoken = S.terppilot.order = said; out = []
    for x in steps: S.asked.clear(); S.ease.serve(x, None); out.append(S.asked[0][1] if S.asked else "")
    return out
check("the planner's own idea: he is asked, and sees both", lambda: (start(), go("I can hardly see anything", [step("high contrast", "on"), end]))[1]["status"] == "done" and S.asked == [("Change this Windows setting", "High contrast: off now, then on")] and THINGS["contrast"].read() == 1)
def refused():
    start(); S.yes = False; was = W.all(); r = go("read me this page", [step("narrator", "off"), step("sticky keys", "on"), end]); return r["status"] != "done" and W.all() == was and len(S.asked) <= 1
check("a no changes nothing", refused)
check("a page asks for something else than he did: asked", lambda: serve("turn on sticky keys and tell me what this page says", step("sticky keys", "on"), step("narrator", "on")) == [""] + ["Narrator: off now, then on"])
check("on is not off", lambda: serve("turn on the magnifier and read this", step("magnifier", "on"), step("magnifier", "off")) == ["", "Magnifier: on now, then off"])
check("asking how is no order", lambda: (start(), go("how do I turn on sticky keys", [step("sticky keys", "on"), end]))[1] and len(S.asked) == 1)
check("zooming in with a closed Magnifier is asked as well when a model wants it", lambda: (start(), setattr(S, "yes", False), go("what does it say", [step("magnifier", "in"), end]))[2]["status"] != "done" and len(S.asked) == 1 and not W.launched)
def guest():
    start(); L, seen = S.terppilot, []; L.guest, was, L.approve = types.SimpleNamespace(risk=lambda *a: ""), L.approve, lambda what, item="": seen.append(item)
    L.spoken = L.order = "turn on sticky keys"
    try: S.ease.serve(step("sticky keys", "on"), None); return False
    except ease.Declined: return len(seen) == 1 and not W.held[0x3A].flags & 1
    finally: L.guest, L.approve = None, was
check("another program that says the same words is asked for", guest)
def meanwhile():
    start(); S.yes = lambda: ease.set_keys("sticky", 1) or True; r = go("help me type", [step("sticky keys", "on"), end], [end]); return "something else changed" in str(S.terppilot.brain.asked and r) or r["status"] != "done" or len(S.asked) == 1
check("changed while the question stood there", meanwhile)
def deaf(t):
    start(); W.deaf = True; r = go(t); return r["status"] != "done" and " now" not in r["say"] and not S.terppilot.past.done
for t in ("turn on sticky keys", "high contrast on", "turn on narrator", "on-screen keyboard", "turn on color filters", "make the mouse faster"): check(f"Windows does not do it: {t!r} is never 'on'", lambda: deaf(t))
def his():
    start(); go("make the mouse faster"); W.plain[0x70] = 5; go("undo that"); return W.plain[0x70] == 5 and "changed" in S.said[-1]
check("he moved the slider since: undo leaves it", his)
def hung():
    start(); was, ease.SLOW = ease.SLOW, .1; real = W.call; ease.u.SystemParametersInfoW = lambda a, *more: time.sleep(1) if a == 0x71 else real(a, *more); t = time.perf_counter()
    try: return go("make the mouse faster")["status"] != "done" and time.perf_counter() - t < .9
    finally: ease.SLOW = was
check("a window that hangs does not hold us up", hung)

# ---- the planner ----------------------------------------------------------------------------
check("every name in the prompt means what it says", lambda: [Ease.find(x) for x in "magnifier|narrator|on-screen keyboard|live captions|high contrast|color filter|sticky keys|filter keys|toggle keys|mouse keys|flash on sounds|pointer trail|animations|pointer speed|text cursor|double click|text size|mouse pointer|mono audio".split("|")]
      == ["magnifier", "narrator", "keyboard", "captions", "contrast", "filters", "sticky", "filter", "toggle", "mousekeys", "flash", "trails", "animations", "speed", "caret", "double", "text", "pointer", "mono"])
check("its rule is short", len(Ease.PROMPT) < 520)
print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); os._exit(0 if all(good) else 1)
