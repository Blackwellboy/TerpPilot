"""One press in a browser counts once, and as the key that was meant. Enter once sent a form twice. And he may be typing in another program and hold shift, ctrl or alt there: a browser counts that in, so enter
became shift+enter, and ctrl+a became ctrl+shift+a. A Chrome of its own, on the hidden desktop. Nobody can hold a key there, so Windows is made to say that one is held.

    TERPPILOT_LAB=heldkeys python lab/aside.py lab/heldkeys_test.py
"""
from here import LAB, ROOT
import http.server, json, os, sys, threading, time, urllib.request
import psutil
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc
import page
import pc
import strokes
from hands import Hands
PAGE = b"""<!doctype html><meta charset=utf-8><title>Keys</title><textarea id=a rows=5 cols=60></textarea><form id=f><input id=b value=x><button>Send</button></form><button id=c>Count</button>
<input type=checkbox id=k><details id=d><summary id=s>More</summary>text</details><script>
window.LOG = []; window.N = 0; window.LETTERS = 0; f.onsubmit = e => { N++; e.preventDefault() }; c.onclick = () => N++; k.onchange = () => N++; d.ontoggle = () => N++; addEventListener('keypress', () => LETTERS++, true); const with_ = e => (e.ctrlKey ? 'ctrl+' : '') + (e.shiftKey ? 'shift+' : '') + (e.altKey ? 'alt+' : '') + (e.metaKey ? 'win+' : '')
addEventListener('input', () => { const t = performance.now(); while (performance.now() - t < (window.SLOW || 0)); }, true);
window.UPS = 0; addEventListener('keyup', () => UPS++, true); addEventListener('keydown', e => { LOG.push(with_(e) + e.key); if (e.key == 'Tab') e.preventDefault() }, true); a.focus()</script>"""
KEYS, good, bad = {"nothing": [], "shift": [16, 0xA0], "the right shift": [16, 0xA1], "ctrl": [17, 0xA2], "alt": [18, 0xA4], "ctrl and shift": [17, 0xA2, 16, 0xA0], "the Windows key": [91]}, 0, 0
STOPS = []
u, async_, state, post = page.u, page.u.GetAsyncKeyState, page.u.GetKeyboardState, page.u.PostMessageW


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:500]}", flush=True)


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(PAGE)
    def log_message(self, *a): pass


def holds(keys, posted):
    """What Windows says while he holds these: also to whoever joins the browser's keyboard."""
    def of(now):
        said = state(now)
        for k in keys: now[k] = 0x80
        return said
    def by_post(hwnd, message, *more): posted.append(message); return post(hwnd, message, *more)
    u.GetAsyncKeyState, u.GetKeyboardState, u.PostMessageW = (lambda k: -0x8000 if k in keys else 0), of, by_post


web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site); threading.Thread(target=web.serve_forever, daemon=True).start()
at, h = f"http://127.0.0.1:{web.server_port}/", Hands("heldkeys")
try:
    p, hwnd = lc.start(h, at); time.sleep(2); tab = lc.Tab(next(x for x in lc.pages() if at in x["url"])["webSocketDebuggerUrl"])
    g = page.Page(h, p.pid, hwnd); g.app = "chrome.exe"; g.read(); g.click(next(r for r in g.rows.values() if r.get("web") and r["role"] in ("Edit", "ComboBox"))); time.sleep(.4)
    js = lambda what: json.loads(tab.js(f"JSON.stringify({what})"))

    fox = g.fox                 # Firefox shows an emoji to the page as a key of its own, and makes the letter of a key by itself
    keys_ = lambda: [k for k in js("LOG") if not fox or k != "\U0001F600"]

    def seen(do, want, letters=0):
        """What the page got. It is asked until that is there, or for a second."""
        tab.js("LOG.length = 0; a.value = ''; a.focus(); 1"); do(); end = time.time() + 1 + letters / 60
        while (len(keys_()) < want or letters and js("a.value.length") < letters) and time.time() < end: time.sleep(.02)
        time.sleep(.05); return keys_(), js("a.value")

    for name, keys in KEYS.items():
        posted = []; holds(keys, posted)
        for what, do, want in (("enter", lambda: g.key("enter"), "Enter"), ("tab", lambda: g.key("tab"), "Tab"), ("left", lambda: g.key("left"), "ArrowLeft"), ("ctrl+a", lambda: g.chord("ctrl+a"), "ctrl+a"),
                               ("shift+tab", lambda: g.chord("shift+tab"), "shift+Tab"), ("ctrl+shift+end", lambda: g.chord("ctrl+shift+end"), "ctrl+shift+End"), ("escape", lambda: g.chord("escape"), "Escape")):
            got = seen(do, 1)[0]; check(f"he holds {name}: {what} arrives as {want}", got == [want], got)
        long = "Dear Ada, it's 5 PM: \u00dcber 40 people \U0001f600 came. " * 3
        got = seen(lambda: (g.chars(long), g.key("enter"), g.chars("Bye")), 1); check(f"he holds {name}: letters, enter and letters arrive whole and in order", got == (["Enter"], long + "\nBye"), got)
        check(f"he holds {name}: nothing is left in the queue, where it would come too late", not posted, posted[:9])
    for name, keys in KEYS.items():
        for what, on, key in (("enter sends a form", "b", "enter"), ("enter presses a button", "c", "enter"), ("space presses a button", "c", "space"), ("space ticks a box", "k", "space"), ("enter opens a part of the page", "s", "enter")):
            holds(keys, []); tab.js(f"N = 0; {on}.focus(); 1"); g.key(key); time.sleep(.35); got = js("N"); check(f"he holds {name}: {what} once", got == 1, got)
        for what, key, want in (("enter", "enter", "\n"), ("space", "space", " ")): got = seen(lambda: g.key(key), 1)[1]; check(f"he holds {name}: {what} writes one", got == want, got)
        holds(keys, []); tab.js("LOG.length = LETTERS = 0; a.value = ''; a.focus(); 1"); pen = strokes.Pen(hwnd, lambda *a: None); down = [(0x100, 32, 0x390001), (0x102, 32, 0x390001)]        # space held down, as strokes.py does it for games and videos
        pen.look(); [(pen.send(down), time.sleep(.03)) for _ in range(5)]; pen.send([(0x101, 32, 0xC0390001)]); time.sleep(.3); got = js("[LOG.length, LETTERS, a.value]"); check(f"he holds {name}: a key that stays down writes once for each time", got == [5, 5, " " * 5], got)
    # He lets go of it, or takes it, between two of our letters: all of them still arrive, and in order
    turn = [0]; holds([], []); u.GetAsyncKeyState = lambda k: -0x8000 if k == 16 and (turn.__setitem__(0, turn[0] + 1) or turn[0] % 2) else 0
    u.GetKeyboardState = lambda now: (state(now), now.__setitem__(16, 0x80))[0]; long = "".join(chr(97 + n % 26) for n in range(400))
    got = seen(lambda: (g.chars(long), g.key("enter")), 1); check("he presses and lets go of shift in the middle of a text: nothing is lost or swapped", got == (["Enter"], long + "\n"), got)
    # A page that needs a while for every letter, and an enter that must not come before the last of them
    holds([], []); long = "".join(chr(97 + n % 26) for n in range(300)); tab.js("window.SLOW = 12; f.onsubmit = e => { window.SENT = b.value; N++; e.preventDefault() }; b.value = ''; N = 0; window.SENT = ''; b.focus(); 1")
    g.chars(long); g.key("enter"); end = time.time() + 20
    while not js("N") and time.time() < end: time.sleep(.1)
    got = js("[SENT, N]"); check("a slow page: the form is sent once, with all of the text", got == [long, 1], got)
    got = seen(lambda: (g.chars(long), g.chord("ctrl+a"), g.chars("New")), 1); time.sleep(4); got = js("a.value"); check("a slow page: ctrl+a marks all that was typed before it", got == "New", got); tab.js("SLOW = 0")
    # Two of our threads at once
    def many(do, n): return threading.Thread(target=lambda: [(do(), time.sleep(.003)) for _ in range(n)])
    def both(): both_ = [many(lambda: g.chord("ctrl+shift+end"), 40), many(lambda: page.Page.key(other, "left"), 40), many(lambda: page.Page.chars(other, "x"), 40)]; [t.start() for t in both_]; [t.join() for t in both_]
    other = page.Page(h, p.pid, hwnd); other.app = "chrome.exe"
    tab.js("LETTERS = 0"); got, text = seen(both, 80); came = js("LETTERS"); got = {x: got.count(x) for x in got}; check("two at once: neither gets the other's ctrl", got == {"ctrl+shift+End": 40, "ArrowLeft": 40} and text.strip("x") == "" and came == 40, (got, text, came))
    # He holds shift in this very browser, for something of his own
    front, u.GetForegroundWindow = u.GetForegroundWindow, lambda: hwnd
    try:
        holds([16, 0xA0], []); began = time.time()
        def tried():
            try: g.key("enter")
            except page.Stop as e: return str(e)
        got = seen(lambda: STOPS.append(tried()), 0)[0]; check("he holds shift in this browser itself: nothing is pressed, and it says so", not got and "holding" in str(STOPS[-1]) and time.time() - began < 4, (got, STOPS))
        threading.Timer(.4, lambda: holds([], [])).start(); got = seen(lambda: STOPS.append(tried()), 1)[0]; check("and when he lets go, it goes on", got == ["Enter"] and STOPS[-1] is None, (got, STOPS))
        # What he held was a shortcut of his own, and it took him somewhere else in that browser
        def meanwhile(does, do):
            """He holds ctrl from now on, does this in the middle of it, and lets go."""
            holds([17, 0xA2], []); threading.Timer(.25, does).start(); threading.Timer(.6, lambda: holds([], [])).start()
            try: do(); said = ""
            except page.Stop as e: said = f"{type(e).__name__}: {e}"
            finally: time.sleep(.5); holds([], [])
            return said
        b_ = page.field(hwnd).CurrentBoundingRectangle; bar = lambda: page.Page.tap(other, (b_.left + b_.right) // 2, (b_.top + b_.bottom) // 2)
        def back():
            g.read(); g.click(next(r for r in g.rows.values() if r.get("web") and r["role"] in ("Edit", "ComboBox"))); end = time.time() + 3
            while page.field(hwnd).CurrentHasKeyboardFocus and time.time() < end: time.sleep(.05)
            tab.js("LOG.length = 0; a.value = ''; a.focus(); 1"); time.sleep(.1); g.read()
        for what, does in (("another box", lambda: tab.js("c.focus(); 1")), ("the address field", bar)):
            for name, do in (("enter", lambda: g.key("enter")), ("ctrl+a", lambda: g.chord("ctrl+a")), ("letters", lambda: g.chars("Hello"))):
                back(); tab.js("N = 0; 1"); said = meanwhile(does, do); got = js("[LOG, a.value, N]"); check(f"he goes to {what} while {name} waits for him to let go: it is not pressed there", said.startswith("Moved") and got == [[], "", 0] and "Hello" not in (page.field(hwnd).GetCurrentPropertyValue(page.VALUE) or ""), (said, got))
        back(); said = meanwhile(lambda: None, lambda: g.key("enter")); got = js("[LOG, a.value]"); check("he only copied something and stays: it goes on", not said and got == [["Enter"], "\n"], (said, got))
        asked = []; back(); said = meanwhile(lambda: asked.append("he is gone"), lambda: g.chars("Hello", True, lambda: asked and (_ for _ in ()).throw(page.Stop("not there any more")))); got = js("a.value"); check("letters: whoever types them is asked again after the wait", "not there any more" in said and got == "", (said, got))
        many_ = "".join(chr(97 + n % 26) for n in range(60)); back(); count, real = [0], page.Page.held
        def later(self, *a, **k): count[0] += 1; count[0] == 2 and (holds([17, 0xA2], []), threading.Timer(.25, lambda: tab.js("c.focus(); 1")).start(), threading.Timer(.6, lambda: holds([], [])).start()); return real(self, *a, **k)
        page.Page.held = later
        try: got = "" ; g.chars(many_)
        except page.Stop as e: got = str(e)
        finally: page.Page.held = real; holds([], [])
        now = js("a.value"); check("he goes away in the middle of a text: he hears that the beginning of it is there", "Only the beginning" in got and now == many_[:1 if fox else 20], (got, now))
        # An address: it is right that the cursor is in the address field then
        back(); said = meanwhile(lambda: None, lambda: g.visit(at + "?two")); check("he holds ctrl while an address is opened, and stays: it opens", not said and js("location.search") == "?two", (said, js("location.href")))
        time.sleep(.3); g.read(); new = lambda: urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{lc.PORT}/json/new?{at}other", method="PUT"), timeout=5).read()
        said = meanwhile(new, lambda: g.key("enter")); other_ = lc.Tab(next(x for x in lc.pages() if x["url"].endswith("/other"))["webSocketDebuggerUrl"]); got = [[x for x in js("LOG") if x == "Enter"], json.loads(other_.js("JSON.stringify(LOG)"))]
        check("he goes to another tab while enter waits for him to let go: it is pressed in neither", said.startswith("Moved") and got == [[], []], (said, got))
        other_.close(); urllib.request.urlopen(f"http://127.0.0.1:{lc.PORT}/json/close/" + next(x["id"] for x in lc.pages() if x["url"].endswith("/other")), timeout=5).read(); time.sleep(.5); g.read(); back()
    finally: u.GetForegroundWindow = front
    # A browser that does not answer: he is told, and nothing is done halfway
    holds([], []); whole = psutil.Process(p.pid); tab.js("LOG.length = 0; a.value = ''; a.focus(); 1"); whole.suspend()
    try:
        for name, do in (("letters", lambda: g.chars("Hello")), ("a key", lambda: g.key("enter")), ("a shortcut", lambda: g.chord("ctrl+a"))):
            try: do(); got = "no word about it"
            except page.Stop as e: got = str(e)
            check(f"the browser does not answer: {name} ends with a word about it", "does not answer" in got, got)
    finally: whole.resume()
    time.sleep(1); got = js("[LOG, a.value]"); check("and later nothing of it turns up by itself", got == [[], ""], got)
    def told(do):
        try: do(); return "no word about it"
        except page.Stop as e: return f"{type(e).__name__}: {e}"
    # It is only busy for a moment, and longer than a key is waited for: what it did not take in that time is dropped, so that is said as well
    for name, what, do, want in (("a key", 0x100, lambda: g.key("enter"), [[], ""]), ("the letter of a key", 0x102, lambda: g.key("enter"), [["Enter"], ""]), ("a shortcut", 0x100, lambda: g.chord("ctrl+a"), [[], ""])):
        if fox and what == 0x102: continue
        tab.js("LOG.length = 0; a.value = ''; a.focus(); 1"); send = u.SendMessageTimeoutW
        def slow(h_, m, *more):
            if m == what: whole.suspend(); threading.Timer(.85, whole.resume).start()
            return send(h_, m, *more)
        u.SendMessageTimeoutW = slow
        try: got = told(do)
        finally: u.SendMessageTimeoutW = send
        time.sleep(.6); now = js("[LOG, a.value]"); check(f"it is busy for a moment, just as {name} comes: he hears that it perhaps did not arrive", "perhaps that key did not arrive" in got and now == want, (got, now))
    # It stops answering right after a letter, or in the middle of a key: no letter or key-up of it comes later without the key
    for name, do in (("enter", lambda: g.key("enter")), ("space", lambda: g.key("space")), ("ctrl+a", lambda: g.chord("ctrl+a")), ("a letter", lambda: g.chars("b"))):
        tab.js("LOG.length = UPS = LETTERS = 0; a.value = ''; a.focus(); 1"); g.chars("A"); whole.suspend()
        try: got = told(do)
        finally: whole.resume()
        time.sleep(.5); now = js("[LOG, UPS, LETTERS, a.value]"); check(f"it hangs right after a letter: {name} ends with a word about it, and nothing of it comes later", "does not answer" in got and now == [[], 0, 1, "A"], (got, now))
    send = u.SendMessageTimeoutW
    def hangs_at(what): return lambda h_, m, *more: (m == what and whole.suspend(), send(h_, m, *more))[1]
    for name, what, want in (("before the key", 0x100, [[], 0, 0, ""]), ("before its letter", 0x102, [["Enter"], 1, 0, ""])):
        if fox and what == 0x102: continue
        tab.js("LOG.length = UPS = LETTERS = 0; a.value = ''; a.focus(); 1"); u.SendMessageTimeoutW = hangs_at(what)
        try: got = told(lambda: g.key("enter"))
        finally: u.SendMessageTimeoutW = send; whole.resume()
        time.sleep(.5); now = js("[LOG, UPS, LETTERS, a.value]"); check(f"it hangs {name}: a word about it, and no key stays down", "stopped answering" in got and now == want, (got, now))
    check("whoever expects trouble with a list or a sheet hears of it too", issubclass(page.Deaf, pc.Trouble) and got.startswith("Deaf"), got)
    # Two parts of the app at one window: a click of the one is still in the queue when the other one types on
    other.read(); spot = other.point(next(r for r in other.rows.values() if r.get("web") and r["role"] in ("Edit", "ComboBox") and r["at"][3] - r["at"][1] < 60)); pen = strokes.Pen(hwnd, lambda *a: None); lost = []
    for who, do in (("click", lambda: other.tap(*spot, pause=0)), ("pen", lambda: pen.send([(0x201, 1, pen.spot(*spot)), (0x202, 0, pen.spot(*spot))]))):
        for n in range(12):
            tab.js("a.value = b.value = ''; a.focus(); 1"); g.chars("A", True); do(); g.chars("B", True); time.sleep(.12); got = js("[a.value, b.value]"); got == ["A", "B"] or lost.append((who, got))
    check("a click by another part of the app is not overtaken by the next letter", not lost, lost)
    # A shortcut from another part of the app, while this one types. After ctrl+shift+end at the end of a box Firefox takes no letter there until the cursor has moved, also from a real keyboard
    for n in range(3):
        text = "".join(chr(97 + x % 26) for x in range(300)); ends = threading.Event(); beside = threading.Thread(target=lambda: [(g.chord("ctrl+end" if fox else "ctrl+shift+end"), pen.key("end", ("ctrl",))) for _ in iter(ends.is_set, True)])
        beside.start(); got = seen(lambda: (other.chars(text, True), ends.set(), beside.join()), 0, 300)[1]; got == text or lost.append((n, len(got)))
    check("shortcuts of another part of the app at the same time: no letter is lost", not lost, lost)
    me, them, now = page.c.windll.kernel32.GetCurrentThreadId(), u.GetWindowThreadProcessId(hwnd, None), (page.c.c_ubyte * 256)()
    u.AttachThreadInput(me, them, True); u.GetKeyboardState(now); now[17] = now[0xA2] = 0x80; u.SetKeyboardState(now); u.AttachThreadInput(me, them, False)
    got = seen(lambda: g.chars("Hello"), 0)[1]; check("a ctrl hangs in the browser: the letters arrive", got == "Hello", got)
    # He says stop while a long text is being typed
    count = [0]; g.quit = lambda: count.__setitem__(0, count[0] + 1) or count[0] > 4
    try: got = told(lambda: seen(lambda: g.chars("x" * 2000), 0))
    finally: del g.quit
    time.sleep(.2); check("stop in the middle of a long text ends it there", "said stop" in got and 0 < js("a.value.length") < 200, (got, js("a.value.length")))
    # The window closes
    g.chars("A"); got = told(lambda: g.chord("ctrl+w")); check("the key closes the window: no error", got == "no word about it", got)
    lc.stop(); time.sleep(1)
    for name, do in (("a key", lambda: g.key("escape")), ("a shortcut", lambda: g.chord("ctrl+a"))): got = told(do); check(f"the window is gone: {name} for it does not count as pressed", "is closed" in got, got)
finally:
    u.GetAsyncKeyState, u.GetKeyboardState, u.PostMessageW = async_, state, post
    lc.stop(); web.shutdown(); h.close()
print(f"\n{good} good, {bad} bad", flush=True)
os._exit(int(bool(bad)))
