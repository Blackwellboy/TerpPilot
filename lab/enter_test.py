"""One press of a key counts once. A browser makes the letter of a key by itself, from the key. TerpPilot sent it one as well, so enter sent a form twice. After heldkeys_test.py by giBiLatoR, who found it.

    python lab/aside.py lab/enter_test.py
"""
from here import LAB, ROOT, SCRATCH
import http.server, json, os, sys, threading, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc
import page
import strokes
from hands import Hands
PAGE = b"""<!doctype html><meta charset=utf-8><title>Keys</title><textarea id=a rows=5 cols=60></textarea><form id=f><input id=b value=x><button>Send</button></form><button id=c>Count</button>
<input type=checkbox id=k><details id=d><summary id=s>More</summary>text</details><input id=e><script>
window.N = 0; window.KEYS = []; window.LETTERS = 0; f.onsubmit = x => { N++; x.preventDefault() }; c.onclick = () => N++; k.onchange = () => N++; d.ontoggle = () => N++
addEventListener('keydown', x => { KEYS.push(x.key); if (x.key == 'Tab') x.preventDefault(); if (x.target == e && x.key == 'Enter') { N++; e.value = '' } }, true); addEventListener('keypress', () => LETTERS++, true); a.focus()</script>"""
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:500]}", flush=True)


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(PAGE)
    def log_message(self, *a): pass


web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site); threading.Thread(target=web.serve_forever, daemon=True).start()
at, h = f"http://127.0.0.1:{web.server_port}/", Hands("enter")
try:
    p, hwnd = lc.start(h, at); time.sleep(2); tab = lc.Tab(next(x for x in lc.pages() if at in x["url"])["webSocketDebuggerUrl"])
    g = page.Page(h, p.pid, hwnd); g.app = "chrome.exe"; g.read(); g.click(next(r for r in g.rows.values() if r.get("web") and r["role"] in ("Edit", "ComboBox"))); time.sleep(.4)
    js = lambda what: json.loads(tab.js(f"JSON.stringify({what})"))

    def after(do, on, wait=.4):
        tab.js(f"N = LETTERS = KEYS.length = 0; a.value = ''; {on}.focus(); 1"); do(); time.sleep(wait); return js("[N, KEYS, a.value]")
    for what, on, key, name in (("enter sends a form", "b", "enter", "Enter"), ("enter presses a button", "c", "enter", "Enter"), ("space presses a button", "c", "space", " "), ("space ticks a box", "k", "space", " "),
                                ("enter opens a part of the page", "s", "enter", "Enter"), ("enter sends a chat message that goes by the key", "e", "enter", "Enter")):
        for n in range(3): got = after(lambda: g.key(key), on); check(f"{what} once", got[:2] == [1, [name]], got)
    for key, name, want in (("enter", "Enter", "\n"), ("space", " ", " "), ("tab", "Tab", ""), ("escape", "Escape", ""), ("left", "ArrowLeft", "")):
        got = after(lambda: g.key(key), "a"); check(f"{key} in a text writes {want!r} and is one key", got == [0, [name], want], got)
    got = after(lambda: (g.chars("Dear Ada"), g.key("enter"), g.chars("Bye"), g.key("backspace")), "a", .8); check("letters, enter, letters and backspace arrive whole and in order", got[2] == "Dear Ada\nBy", got)
    got = after(lambda: [(g.chars("ab"), g.key("enter")) for _ in range(12)], "a", .8); check("twelve short lines, one behind the other", got[2] == "ab\n" * 12, got)
    got = after(lambda: (g.chars("Dear Ada"), g.chord("shift+enter"), g.chars("Bye")), "a", .8); check("shift+enter is one new line", got[2] == "Dear Ada\nBye", got)
    for code, scan, name, want in ((32, 0x39, "space", " "), (13, 0x1C, "enter", "\n")):       # held down, as strokes.py does it for games and videos
        def hold():
            pen = strokes.Pen(hwnd, lambda *a: None); pen.look()
            for n in range(5): pen.send([(0x100, code, scan << 16 | 1 | (n > 0) << 30), (0x102, code, scan << 16 | 1)]); time.sleep(.03)
            pen.send([(0x101, code, 0xC0000001 | scan << 16)])
        got = after(hold, "a"); check(f"{name} that is held down writes one for each time, and no more", got[2] == want * 5 and js("LETTERS") == 5, (got, js("LETTERS")))
finally:
    lc.stop(); web.shutdown(); h.close()
print(f"\n{good} good, {bad} bad", flush=True)
os._exit(int(bool(bad)))
