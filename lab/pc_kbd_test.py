"""Keyboards that are not American: a German, Polish, Russian or Hebrew one, two on one PC, Caps Lock on.

    python lab/pc_kbd_test.py          what Windows says of these keyboards is told by stand-ins. No key is pressed or taken, and nothing on this PC changes
"""
from here import LAB, ROOT
import ctypes, json, queue, sys, threading
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import app, chords, knobs, native, page, strokes
u, all_ = native.u, ctypes.windll.user32            # app.py takes its keys through the second
good = bad = 0
US, GERMAN, RUSSIAN, HEBREW, POLISH, CZECH, WAITS = 0x4090409, 0x4070407, 0x4190419, 0x40D040D, 0x4150415, 0x4050405, 0x7770777
INTL, LATVIAN, POLISH_US, KHMER, ARABIC = 0xFFFFFFFFF0010409, 0x4260426, 0x4150409, 0x4530453, 0x4010401
# Which key writes a character there: its number, + 0x100 with shift, + 0x600 with AltGr. As Windows' own VkKeyScanEx tells it
KEYS = {US: {",": 0xBC, ".": 0xBE, "/": 0xBF, "[": 0xDB, "#": 0x133, "@": 0x132}, GERMAN: {",": 0xBC, ".": 0xBE, "/": 0x137, "#": 0xBF, "[": 0x638, "@": 0x651, "\u00fc": 0xBA},
        RUSSIAN: {",": 0x1BF, ".": 0xBF, "/": 0x1DC, "\u0432": 0x44, "\u0431": 0xBC}, HEBREW: {",": 0xDE, ".": 0xBF, "/": 0x51}, ARABIC: {"{": 0x143, "~": 0x15A}}
LATIN = {US, GERMAN}
ALTGR = {POLISH: {"L": "\u0142"}, CZECH: {"L": "\u0141", "K": "\u0142", "J": "j", "H": "h"}, WAITS: {"K": -1},
         INTL: {"L": "\u00f8"}, LATVIAN: {"L": "\u013c", "K": "\u0137"}, POLISH_US: {"L": "\u0142"}, KHMER: {"L": "\u17b0", "K": "\u17ad", "J": "\u17ae"}}       # what ctrl+alt and the key write


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


@contextmanager
def instead(what, **fakes):
    was = {k: getattr(what, k) for k in fakes}
    try:
        for k, f in fakes.items(): setattr(what, k, f)
        yield
    finally:
        for k, f in was.items(): setattr(what, k, f)


def of(ch, keyboard): return KEYS[keyboard].get(ch, ord(ch.upper()) if ch.isascii() and ch.isalnum() and (keyboard in LATIN or ch.isdigit()) else -1)


def pressed(keys, there, here=US):
    """What a program is sent whose window has this keyboard, while TerpPilot itself has another."""
    sent = []; nothing = lambda *a: None
    with instead(u, VkKeyScanW=lambda ch: of(ch, here), VkKeyScanExW=lambda ch, k: of(ch, k), GetKeyboardLayout=lambda thread: there if thread == 77 else here, GetWindowThreadProcessId=lambda h, p: 77, IsWindow=lambda h: 1, IsWindowEnabled=lambda h: 1), \
         instead(chords, awake=lambda h: True, focus=nothing, only=nothing, says=nothing, meant=nothing, looks=lambda h: len(sent), strike=lambda h, held, code: sent.append((sorted(held), code))), \
         instead(chords.gaming, closed=nothing), instead(knobs, java=nothing):
        try: chords.press(Fake(at=dict(window_id=5)), keys)
        except ValueError as e: return str(e)
    return sent[0] if sent else None


def shortcuts():
    for keys, there, want, why in (("ctrl+/", GERMAN, (["ctrl", "shift"], 0x37), "the window's own keyboard counts: / is shift+7 on a German one"), ("ctrl+#", GERMAN, (["ctrl"], 0xBF), "and # is a key of its own"),
                                   ("ctrl+,", RUSSIAN, (["ctrl"], 0xBC), "Russian: ctrl+, is the key that programs call the comma, not shift and the slash"), ("ctrl+/", RUSSIAN, (["ctrl"], 0xBF), "Russian: ctrl+/"),
                                   ("ctrl+/", HEBREW, (["ctrl"], 0xBF), "Hebrew: / is on the Q, and ctrl+q would close the program"), ("ctrl+[", RUSSIAN, (["ctrl"], 0xDB), "Russian: a key for [ that writes no [")):
        got = pressed(keys, there, US if there == GERMAN else there); check(why, got == want, got)
    for keys, there, want in (("ctrl+c", RUSSIAN, (["ctrl"], 67)), ("ctrl+z", GERMAN, (["ctrl"], 90)), ("ctrl+1", HEBREW, (["ctrl"], 49)), ("ctrl+plus", RUSSIAN, (["ctrl"], 0xBB)), ("ctrl+/", US, (["ctrl"], 0xBF))):
        got = pressed(keys, there); check(f"{keys} as before", got == want, got)
    got = pressed("ctrl+@", GERMAN); check("ctrl+@ is still no ctrl+q", "no key" in str(got), got)
    got = pressed("ctrl+\u0432", RUSSIAN, RUSSIAN); check("a Russian letter is not a way around what is asked about ctrl+d", isinstance(got, str) and "key d" in got, got)
    for keys in ("ctrl+{", "alt+~"):
        got = pressed(keys, ARABIC, ARABIC); check(f"nor an Arabic {keys} one around its letter", isinstance(got, str) and "is on the key" in got, got)
    with instead(u, GetKeyboardLayout=lambda t: 0 if t else US): got = chords.number({"ctrl"}, "/", 5); check("a window that does not say its keyboard: the one here", got[1] == 0xBF, got)
    got = chords.read("Ctrl+Skift+S"), chords.read("Ctrl+Vaihto+S"); check("shift in Swedish, Danish, Norwegian and Finnish menus", got == ((frozenset({"ctrl", "shift"}), "s"),) * 2, got)
    check("and in the name of a button", knobs.bare(knobs.flat("Spara som Ctrl+Skift+S")) == "spara som", knobs.bare(knobs.flat("Spara som Ctrl+Skift+S")))


def anywhere():
    """Which key starts a call. Nothing is really taken: Windows is only pretended to."""
    def name(*have, taken=""):
        def layouts(n, out):
            for i, k in enumerate(have): out[i] = k
            return len(have)
        def writes(code, scan, down, out, size, flags, k):
            it = ALTGR.get(getattr(k, "value", k), {}).get(chr(code), 0) if down[17] and down[18] else 0
            if isinstance(it, str): out[0] = it
            return 1 if isinstance(it, str) else it
        with instead(all_, GetKeyboardLayoutList=layouts, ToUnicodeEx=writes, MapVirtualKeyExW=lambda *a: 38, RegisterHotKey=lambda h, i, how, code: chr(code) not in taken, PeekMessageW=lambda *a: 0, GetMessageW=lambda *a: 0):
            return [app.hotkey(lambda: None, *keys)[-1:] for keys in (("L", "J"), ("K", "H"))]
    for have, want, why in (((US,), ["L", "K"], "American: as in the guide"), ((POLISH,), ["J", "K"], "Polish: AltGr+L stays the letter it is"), ((US, POLISH), ["J", "K"], "also when Polish is the second keyboard"),
                            ((WAITS,), ["L", "H"], "an accent stays available"), ((CZECH,), ["", ""], "all four write characters, even if also used in another language"),
                            ((INTL,), ["J", "K"], "US-International: keep \u00f8"), ((LATVIAN,), ["J", "H"], "Latvian: \u013c and \u0137 are its own"), ((POLISH_US,), ["J", "K"], "a Polish keyboard under English"),
                            ((KHMER,), ["", "H"], "Khmer: neither call key is safe"), ((), ["", ""], "no layout information: no global letters")):
        got = name(*have); check(why, got == want, got)
    got = name(POLISH, taken="J"); check("no safe call key free: AltGr+L still belongs to the keyboard", got == ["", "K"], got)


def chosen():
    """Exercise the three real shortcut loops with in-memory queues and settings."""
    messages, threads, used, tried, notes = {}, [], {}, [], []
    saved = dict(callkey="", typekey="", hold="Ctrl+Alt+D", answer="usual", press="F9", hand=True, phone=False, record=False)
    layout, taken = {}, set()
    def layouts(n, out):
        out[0], out[1] = US, POLISH
        return 2
    def writes(code, scan, down, out, size, flags, board):
        assert flags == 4 and down[17] and down[18] and down[0xA5]
        if board.value != POLISH or chr(code) not in layout or (chr(code) == "X" and not down[16]):
            return 0
        out[0] = layout[chr(code)]
        return 1
    def register(hwnd, number, mods, code):
        letter = chr(code)
        tried.append(letter)
        if letter in taken or letter in used.values(): return 0
        used[threading.get_native_id(), number] = letter
        return 1
    def peek(*a):
        threads.append(threading.current_thread())
        messages[threading.get_native_id()] = queue.Queue()
    def read(m, *a):
        m._obj.message, m._obj.wParam = messages[threading.get_native_id()].get(timeout=5)
        return bool(m._obj.message)
    def stop():
        for q in messages.values(): q.put((0, 0))
        for thread in threads: thread.join(1)
        assert not any(t.is_alive() for t in threads)
        messages.clear(); threads.clear(); used.clear(); tried.clear(); notes.clear()
    def start():
        stop()
        s = app.Server.__new__(app.Server)
        s.settings, s.data, s.held, s.session = saved.copy(), Path("memory-only"), False, None
        s.keys, s.rekey, s.nextkeys = {}, {}, {}
        s.keys_lock = threading.Lock()
        s.push = lambda **m: notes.append(m)
        s.shortcuts(lambda what: None); s.start_hold()
        return s
    win = Fake(GetKeyboardLayoutList=layouts, MapVirtualKeyExW=lambda *a: 38, ToUnicodeEx=writes,
               RegisterHotKey=register, UnregisterHotKey=lambda h, number: used.pop((threading.get_native_id(), number)),
               PeekMessageW=peek, GetMessageW=read, PostThreadMessageW=lambda tid, msg, ticket, _: messages[tid].put((msg, ticket)) or 1)
    with instead(ctypes.windll, user32=win), instead(native, u=win, k=Fake(GetCurrentThreadId=threading.get_native_id)), \
         instead(app.pc, keep=lambda path, text: saved.update(json.loads(text))), instead(app.gaming, wants={}, live={}), instead(app.access, beside=Fake()):
        try:
            s = start()
            s.set(callkey="Q", typekey="E", hold="Ctrl+Alt+A")
            choices = saved.copy()
            check("three explicit choices on a clear layout", set(used.values()) == set("QEA") and not s.current_settings()["keyissues"], used)
            taken.update("QEA")
            s = start()
            before = used.copy()
            s.set(callkey="Q", typekey="E", hold="Ctrl+Alt+A")
            check("failed retries keep every working fallback and saved choice", used == before and set(used.values()) == set("LKD") and saved == choices, used)
            taken.clear()
            post = win.PostThreadMessageW
            for setting in ("callkey", "typekey", "hold"):
                def overlap(*message):
                    # A second post fails while the successful retry is waiting
                    # for its message. It must not steal the retry's place.
                    with instead(win, PostThreadMessageW=lambda *a: 0):
                        if setting == "hold": s.holds.change("Ctrl+Alt+Y")
                        else: s.rekey[setting]("Y")
                    return post(*message)
                with instead(win, PostThreadMessageW=overlap):
                    s.set(**{setting: choices[setting]})
                check(f"the {setting} retry owns its message", "Y" not in tried and choices[setting][-1] in used.values() and setting not in s.current_settings()["keyissues"], (tried, used))
            check("saved keys work again without restarting", saved == choices and set(used.values()) == set("QEA"), saved)
            layout.update(Q="@", E="\u20ac", A="\u0105", L="\u0142", K="\u0137", D="\u0111", X="\u0179")
            s = start()
            shown = s.current_settings()
            check("on restart the second layout protects custom keys and defaults before registration", tried == ["J", "H", "G"] and set(used.values()) == set("JHG"), tried)
            check("the panel gets active keys and explanations", s.keys == dict(name="Ctrl + Alt + J", write="Ctrl + Alt + H") and shown["activehold"] == "Ctrl+Alt+G" and
                  set(shown["keyissues"]) == {"callkey", "typekey", "hold"} and all("AltGr" in why for why in shown["keyissues"].values()), shown)
            before = used.copy()
            s.set(callkey="L", typekey="K", hold="Alt+Ctrl+D")
            s.set(hold="Ctrl+Alt+Shift+X")
            check("conflicting choices are explained and never attempted", tried == ["J", "H", "G"] and sum("AltGr" in m.get("text", "") for m in notes) == 4, tried)
            s.session = Fake(state="live")
            s.set(callkey="T")
            layout["T"] = "\u0163"
            s.session = None; s.change_keys()
            check("a deferred change checks the layouts again", "T" not in tried and used == before and saved == choices, tried)
            taken.add("B")
            s.set(hold="Ctrl+Alt+B"); s.set(record=False)
            check("a refused replacement or unrelated save loses neither current nor preferred shortcuts", used == before and saved == dict(choices, record=False), (used, saved))
            taken.update("JHG")
            s = start()
            shown = s.current_settings()
            check("no safe fallback free is explicit for all three", not used and tried == ["J", "H", "G"] and s.keys == dict(name="", write="") and
                  shown["activehold"] == "" and all("No shortcut" in shown["keyissues"][k] for k in ("callkey", "typekey", "hold")), shown)
            layout.clear()
            s = start()
            check("the original choices return when safe again", set(used.values()) == set("QEA") and not s.current_settings()["keyissues"], used)
            s.settings["answer"] = "key"; s.set(hold="F9")
            check("an enabled approval key stays free", s.holds.name == "Ctrl+Alt+A" and saved["hold"] == s.holds.name)
            s.settings["answer"] = "usual"; s.set(hold="F9")
            check("a function key still works for dictation", s.holds.name == saved["hold"] == "F9")
            saved.update(callkey="K", typekey="U", hold="Ctrl+Alt+D")
            taken.clear()
            taken.update("KU")
            def release_after_attempt(hwnd, number, mods, code):
                ok = register(hwnd, number, mods, code)
                if chr(code) == "K": taken.discard("K")
                return ok
            with instead(win, RegisterHotKey=release_after_attempt):
                s = start()
            check("the typing fallback leaves a just-freed saved call key alone",
                  s.keys == dict(name="Ctrl + Alt + L", write="Ctrl + Alt + H") and tried.count("K") == 1, tried)
            s.set(callkey="K")
            check("the saved call key works on retry", s.keys == dict(name="Ctrl + Alt + K", write="Ctrl + Alt + H") and set(used.values()) == set("KHD"), used)
        finally:
            stop()


def delayed():
    calls, tickets = [], []
    changes = app.dictate.KeyChanges()
    def post(thread, message, ticket, _):
        tickets.append(ticket)
        if len(tickets) > 1:
            # A held key delayed the first message. Deliver it, the new one,
            # and a duplicate before the second caller checks the result.
            for t in (*tickets, ticket): changes.apply(t, lambda key: calls.append(key) or True)
        return 1
    win = Fake(PostThreadMessageW=post)
    check("a change that timed out was rejected", not changes.send(win, 1, "A", 0))
    check("late or duplicate messages cannot change another key", changes.send(win, 1, "B", 0) and calls == ["B"], calls)


def pages():
    p = page.Page.__new__(page.Page); p.at, p.stir, sent, states, typed = dict(window_id=5), lambda: None, [], [], []; p.chars = lambda text, *more: typed.append(text)
    def state(out): out[0x14] = 1; return 1
    with instead(u, AttachThreadInput=lambda *a: 1, GetKeyboardState=state, SetKeyboardState=lambda s: states.append(bytes(s)), GetWindowThreadProcessId=lambda h, x: 77, SendMessageTimeoutW=lambda h, m, a, *more: m and sent.append((m, a)) or 1):
        p.writes_in = lambda: False
        p.key("j"); check("Caps Lock is on: the page sees a small j", states[0][0x14] == 0 and sent[0] == (0x100, 74), (states[0][0x14], sent)); check("and Caps Lock is on afterwards", states[-1][0x14] == 1)
        sent.clear(); p.key("\u00fc"); check("\u00fc on a page is that letter, and not the key with its number", not sent and typed == ["\u00fc"], (sent, typed))
        sent.clear()
        try: p.chord("ctrl+\u00fc"); check("nor with ctrl", False, sent)
        except page.Stop: check("nor with ctrl", not sent, sent)


def board():
    """Excalidraw goes by the place of the key (event.code), which a browser takes from the scan code in the message."""
    pen, sent = strokes.Pen.__new__(strokes.Pen), []; pen.send = lambda messages, hold=(): sent.append((messages[0][1], messages[0][2] >> 16 & 0xFF))
    with instead(u, MapVirtualKeyW=lambda code, how: {0xBB: 27, 0xBD: 53, 0xDB: 12, 0x30: 11}[code]):           # as a German keyboard has them
        for key in ("plus", "minus", "back", "0"): pen.key(key, ("ctrl",))
    check("bigger, smaller and to the back on a German keyboard", sent[:3] == [(0xBB, 13), (0xBD, 12), (0xDB, 26)], sent); check("any other key is where it is", sent[3] == (0x30, 11), sent)


shortcuts(); anywhere(); chosen(); delayed(); pages(); board()
print(f"{good}/{good + bad}"); sys.exit(bad > 0)
