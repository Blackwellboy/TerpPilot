"""What is his own stays his own: a window that comes up in the very moment he clicks or types gets none of his words. Real windows on the hidden desktop, no model, no sound.

    TERPPILOT_LAB=yourown python lab/aside.py lab/yourown_test.py popups [runs]        a window with a box comes up 50, 200, 700 and 1400 ms after he pressed

Nobody presses a real key or button there: which one is down and where the mouse is comes from the test, everything behind that is the real thing.
"""
import ctypes as c, functools, http.server, json, os, subprocess, sys, threading, time
from pathlib import Path
HERE = Path(__file__).resolve(); sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(HERE.parent / "src")]; sys.stdout.reconfigure(encoding="utf-8")


def popup():
    """The other program. A line in: {"show": ms, "over": window, "of": owner} puts up a window with a box that has the cursor, {"hide": 1} takes it away. A line out: what the box has in it."""
    import win32con as k, win32gui as g
    from queue import Empty, Queue
    orders = Queue(); threading.Thread(target=lambda: [orders.put(json.loads(x)) for x in sys.stdin], daemon=True).start(); made = {}
    def window(name, x, y, of=0):
        w = g.WNDCLASS(); w.lpszClassName, w.lpfnWndProc = f"Popup{len(made)}", {k.WM_CLOSE: lambda *a: 0}; g.RegisterClass(w)
        h = g.CreateWindowEx(k.WS_EX_TOPMOST, w.lpszClassName, name, k.WS_OVERLAPPEDWINDOW, x, y, 420, 260, of, 0, 0, None); made[h] = g.CreateWindow("EDIT", "", k.WS_CHILD | k.WS_VISIBLE | k.ES_MULTILINE, 10, 10, 380, 180, h, 0, 0, None); return h
    chat, due, was, out = window("Chat", 240, 240), [], 0, lambda **m: print(json.dumps(m), flush=True); out(chat=chat); now, of = chat, 0
    while True:
        g.PumpWaitingMessages()
        try:
            o = orders.get(timeout=.004)
            if "show" in o: due.append((time.perf_counter() + o["show"] / 1000, o))
            if "hide" in o: got = [g.SendMessage(made[now], k.WM_GETTEXTLENGTH, 0, 0)]; g.ShowWindow(now, k.SW_HIDE); g.SetWindowText(made[now], ""); of and (g.SetFocus(was), g.DestroyWindow(now)); now, of = chat, 0; out(letters=got[0])
        except Empty: pass
        if due and time.perf_counter() >= due[0][0]:
            o = due.pop(0)[1]; now = chat if not o.get("of") else window("Password needed", 260, 260, o["of"]); of, was = o.get("of"), g.GetFocus(); g.ShowWindow(now, k.SW_SHOW); g.SetFocus(made[now]); out(up=now)


if "--popup" in sys.argv: popup()
import desk as windows, dictate, lab_chrome as lc, native, soak_test as soak
from soak_test import ask, check, failed, how, until
try: import went
except ImportError: went = None         # as it was before
import app, parts
SAID = "Dear Anna, the diagnosis is not good.", "Please tell nobody before Friday.", "I will call you on Sunday.", "It stays between us."


FRONT = [0]                     # a desktop nobody looks at has no window in front, so the test says which one it is; everything else about the windows is real
native.u.GetForegroundWindow = lambda: FRONT[0]


class Popup:
    def __init__(self):
        self.p = soak.real([sys.executable, str(HERE), "--popup"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, creationflags=0x08000000); self.got = []; threading.Thread(target=self.read, daemon=True).start()
        self.chat = until(lambda: self.got and self.got[0]["chat"])
    def read(self):
        for x in self.p.stdout: m = json.loads(x); FRONT[0] = m.get("up", FRONT[0]); self.got.append(m)
    def tell(self, **o): self.p.stdin.write(json.dumps(o) + "\n"); self.p.stdin.flush()
    def up(self): return until(lambda: any("up" in m for m in self.got), 4) and self.got[-1]
    def hide(self): self.got.clear(); self.tell(hide=1); return until(lambda: self.got and self.got[-1].get("letters", None) is not None and self.got[-1], 4)["letters"]


class Hand:
    """His hand: what is down and where the mouse is."""
    def __init__(self): self.keys, self.at = set(), (5, 5)
    def down(self): got, self.keys = self.keys, set(); return got
    def click(self, hwnd): r = native.w.RECT(); native.u.GetWindowRect(native.w.HWND(hwnd), c.byref(r)); self.at = r.left + 60, r.bottom - 20; self.keys = {1}
    def on(self):
        if went: went.pressed, went.pointer = self.down, lambda: native.w.POINT(*self.at)
        else: dictate.touched = lambda s: bool(self.down())


def front(hwnd): FRONT[0] = hwnd


def world(steps=()):
    """The app itself with its session, its queue, its planner and the real driver. Only the brain is a stand-in."""
    was = soak.subprocess.Popen; soak.subprocess.Popen = lambda cmd, *a, **k: soak.real(cmd, *a, **k) if isinstance(cmd, list) and str(cmd[0]) == str(soak.hands.DRIVER) else was(cmd, *a, **k)
    how(steps=list(steps)); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["system"]; soak.seen.clear(); return app.Session(soak.push, None, soak.OUT / "data/calls")


def popups(runs=1):
    hand, other = Hand(), Popup(); hand.on(); s = world(); pad = windows.Desk("pad", "pad.ps1"); h = s.hands
    one = next(x for x in h.call("list_windows")["data"]["windows"] if x["pid"] == pad.pid and x["title"])["window_id"]; note = pad.state()["handles"][0]
    web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None)), directory=str(HERE.parent))); threading.Thread(target=web.serve_forever, daemon=True).start()
    p, two = lc.start(h, f"http://127.0.0.1:{web.server_port}/write.html"); time.sleep(1.5); tab = lc.Tab(next(x for x in lc.pages() if "write.html" in x["url"])["webSocketDebuggerUrl"])
    def said(): t = c.create_unicode_buffer(900); native.u.SendMessageW(native.w.HWND(note), 0xD, 900, t); return t.value.strip()
    letter = lambda: tab.js("(e=>e.value??e.innerText)(document.getElementById('body'))").strip()
    def fresh(hwnd): native.u.SendMessageW(native.w.HWND(note), 0xC, 0, ""); front(hwnd); tab.js("(e=>{e.focus();e.value!==undefined?e.value='':e.innerText=''})(document.getElementById('body'))"); hand.keys.clear(); ok = until(lambda: s.desktop.front == hwnd, 5); time.sleep(.5); return ok
    whole = " ".join(SAID)
    for name, hwnd, mine in (("a normal window", one, said), ("a page", two, letter)):
        for kind, press in dict(clicks="chat", types="chat", asks="password").items():
            bad = []
            for ms in (50, 200, 700, 1400) * runs:
                ready = fresh(hwnd); s.dictate(); d = s.dictation; other.got.clear(); d.add(SAID[0]); time.sleep(.1)
                hand.click(hwnd) if kind != "types" else hand.keys.update({13, 65}); other.tell(show=ms, **(dict(of=hwnd) if press == "password" else {})); at = time.perf_counter()
                for text in SAID[1:]: time.sleep(.45); d.add(text)
                up = other.up(); time.sleep(max(0, at + ms / 1000 + 1.7 - time.perf_counter())); away = d.wrong; there = FRONT[0] == up["up"]
                letters = other.hide(); front(hwnd); until(lambda: mine() == whole, 3); d.add("Done.")
                if not (ready and there and not letters and mine() == whole): bad.append((ms, letters, mine(), away, ready, up, there))
            check(f"{name}, he {kind} and {'a question for a password' if press == 'password' else 'a chat'} comes up 50, 200, 700 and 1400 ms later: not one letter there, all of it in his box", not bad, bad[:2])
    # an order, spoken or typed, that is still under way when a window comes up
    for ms in (50, 200, 700, 1400):
        fresh(one); how(steps=[dict(do="type", text="milk and eggs"), dict(do="done", say="ok")]); other.got.clear(); hand.click(one); other.tell(show=ms); time.sleep(ms / 1000 + .25); r = ask(s, "write down milk and eggs"); until(lambda: said(), 2); got = said(); n = other.hide()
        check(f"an order right after a window came up ({ms} ms after his click): done where he was", got == "milk and eggs" and n == 0, (got, n, r))
    fresh(one); other.got.clear(); other.tell(show=0); other.up(); time.sleep(2.2); r = ask(s, "write down milk and eggs"); n = other.hide(); check("a window that has been there for a while: an order is about that one", n == len("milk and eggs") and said() == "", (n, said(), r))
    # where he goes himself still counts
    def goes(name, do, letters=True):
        fresh(one); other.got.clear(); s.dictate(); d = s.dictation; d.add(SAID[0]); other.tell(show=0); up = other.up()["up"]; time.sleep(.9); do(up); time.sleep(.3); d.add(SAID[1]); time.sleep(.2); d.add("Done."); n = other.hide(); check(name, bool(n) == letters and said() == SAID[0], (n, said()))
    goes("he clicks into the window that came up: it goes on there", hand.click)
    goes("he only presses a key in it: that is no choice", lambda up: hand.keys.update({9}), False)
    def back(how_):
        fresh(two); fresh(one); s.dictate(); d = s.dictation; d.add(SAID[0]); how_(); front(two); time.sleep(.4); d.add(SAID[1]); until(lambda: letter() == SAID[1], 2); d.add("Done."); return said(), letter()
    got = back(lambda: hand.keys.update({9, 18})); check("alt+tab to a window that was open: it goes on there", got == SAID[:2], got)
    got = back(lambda: hand.click(two)); check("a click on another window: it goes on there", got == SAID[:2], got)
    got = back(lambda: None); check("another window comes up and nothing was pressed: nothing there", got == (SAID[0], ""), got)
    fresh(one); s.dictate(); d = s.dictation; d.add(SAID[0]); other.got.clear(); other.tell(show=0); up = other.up()["up"]; time.sleep(.9); hand.click(up); time.sleep(.2); n = other.hide(); front(one); time.sleep(.3); d.add(SAID[1]); until(lambda: said() == " ".join(SAID[:2]), 2); d.add("Done.")
    check("he clicks a window away: he is back where he was, without another click", (n, said()) == (0, " ".join(SAID[:2])), (n, said()))
    tab.close(); lc.stop(); pad.close(); other.p.kill(); web.shutdown(); return s


def reached(back):
    """Where in this program the word still is: everything that can be got at from its objects and its running threads, not what was let go of and lies about."""
    import gc
    gc.collect(); word, start, seen_, found = back[::-1], [], {}, []
    for f in sys._current_frames().values():
        while f:
            if f.f_code is not reached.__code__: start += [(v, f"{f.f_code.co_name}:{f.f_lineno} {k}") for k, v in list(f.f_locals.items())]
            f = f.f_back
    todo = [*((x, None) for x in gc.get_objects() if x is not start and x is not seen_ and x is not found), *start]; mine = {id(x) for x in (start, seen_, found, todo, word, back)}
    while todo:
        x, by = todo.pop()
        if id(x) in seen_ or id(x) in mine: continue
        seen_[id(x)] = by
        if isinstance(x, (str, bytes)):
            if (word if isinstance(x, str) else word.encode()) in x: found.append(x)
        elif not isinstance(x, (int, float, type(None))): todo.extend((y, x) for y in gc.get_referents(x))
    out = []
    for x in found[:40]:
        way, y = [], x
        while len(way) < 7 and (up := seen_.get(id(y), gc)) is not gc:
            if up is None: up = next((r for r in gc.get_referrers(y) if type(r).__name__ not in ("frame", "cell", "list_iterator", "tuple") and r is not seen_ and r is not found), None)
            if up is None or isinstance(up, str): way.append(str(up)); break
            name = next((str(k)[:20] for k, v in up.items() if v is y), "") if isinstance(up, dict) else ""; way.append(f"{type(up).__name__}{'.' + name if name else ''}"); y = up
        out.append(str(x)[:60].replace(word, "<w>") + " <- " + " <- ".join(way))
    return len(found), out


PARTS = dict(popups=popups)
if __name__ == "__main__":
    for part in [x for x in sys.argv[1:] if x in PARTS]:
        print("==", part, flush=True); s = None
        try: s = PARTS[part](*[int(x) if x.isdigit() else x for x in sys.argv[2:] if x not in PARTS])
        except Exception as e: import traceback; traceback.print_exc(); check(f"{part} ran", False, repr(e))
        s and s.close()
    check("no thread died", not soak.died, soak.died)
    for p in soak.psutil.Process().children(recursive=True):
        try: p.kill()
        except soak.psutil.Error: pass
    print("FAILED: " + ", ".join(failed) if failed else "yourown: all good", flush=True); os._exit(bool(failed))
