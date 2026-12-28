"""A long text is typed while it is still being written. A page in the separate test Chrome, on the hidden desktop.

    TERPPILOT_LAB=flow python lab/aside.py lab/flow_test.py              a pretend brain that writes at a fixed speed
    TERPPILOT_LAB=flow python lab/aside.py lab/flow_test.py claude       the real one: when is the first letter there, when the last? With `whole` as well: without it
"""
from here import LAB, ROOT, SCRATCH
import functools, http.server, json, re, sys, threading, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc
from hands import Hands; from desktop import Desktop; from pilot import DESK, SYSTEM, TerpPilot
import brain as brains
PORT, REAL = 47745, "claude" in sys.argv
LETTER = ('Hi Ada,\n\nthank you for the "standing mats" – they arrived this morning, all 12 of them, in good shape. Two things are still open:\n\n1. The invoice says 14 mats, but we ordered 12. Could you send a corrected one?\n'
          '2. The lamp for the front desk flickers. A new switch would do; there is no need to send a whole lamp.\n\nWe would like to have both settled by Friday, because the desk opens on Monday. Call me if that is too soon.\n\nBest,\nTerp')
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:700]}", flush=True)


class Writer:
    """Writes what it is given at the speed of a real model."""
    long, name, short, slow, asking, dropped = 10 ** 9, "writer", True, False, False, False

    def __init__(self, pace): self.pace, self.answers, self.at = pace, [], None
    def ask(self, text, on_text=None, picture=None):
        out, start = self.answers.pop(0), time.perf_counter()
        found = {label: n for n, label in re.findall(r'\[(\d+)\] edit "([^"]+)"', text)}
        "-v" in sys.argv and print("      sees", text[:900].replace("\n", " / "), flush=True)
        out = re.sub(r"<(Message|Old draft|Notes|To)>", lambda m: found.get(m[1], "0"), out)
        for i in range(0, len(out), 4):
            on_text(out[i:i + 4]); time.sleep(self.pace)
        self.over = time.time()
        return dict(text=out, final=out, first=0, total=round(1000 * (time.perf_counter() - start)))
    def gone(self): return False
    def drop(self): return False
    def close(self): pass


def main():
    quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None))
    threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", PORT), functools.partial(quiet, directory=str(Path(__file__).parent))).serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{PORT}/write.html"
    h = Hands("flowlab"); h.call("set_agent_cursor_enabled", enabled=False)
    pid, hwnd = lc.reuse(h, url)
    d = Desktop(h, only={pid}); d.front = hwnd; d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]
    tab = lambda: lc.Tab(next(p for p in lc.pages() if "write.html" in p["url"])["webSocketDebuggerUrl"])
    t = tab()
    def fresh(): t.js("location.reload()"); time.sleep(1.2)
    text = lambda id: t.js(f'(e=>e.value??e.innerText)(document.getElementById("{id}"))')
    brain = brains.make("brain", SYSTEM + DESK).warm('Warm up. Reply with {"do":"look"} only.') if REAL else Writer(.012)
    L = TerpPilot(h, brain, lambda what, chosen: False, lambda k, **f: "-v" in sys.argv and print("     ", k, str(f)[:300], flush=True))
    def run(goal, answer=None, after=None, before=""):
        fresh(); before and t.js(before)
        if answer: brain.answers = answer if isinstance(answer, list) else [answer]
        if after: threading.Timer(after[0], after[1]).start()
        start = time.time(); r = L.run(goal, d.current(), 8, d, []); r["began"] = start
        "-v" in sys.argv and print("     ", str(r)[:600], flush=True)
        return r
    flat = lambda s: " ".join((s or "").split())
    try:
        if REAL:
            if "whole" in sys.argv: L.pours = lambda *_: False         # as it was: all of it at once, when it is finished
            goals = ["In the message box, write an email to Ada of about 120 words: the mats arrived, the invoice is wrong, and the lamp needs a new switch."]
            for goal in goals * int(next((a for a in sys.argv if a.isdigit()), 3)):
                r = run(goal); T = t.js("T.body") or [[0, 0]]
                print(f"{r['status']} | first letters after {(T[0][0] / 1000 - r['began']):.2f} s, last after {(T[-1][0] / 1000 - r['began']):.2f} s, {T[-1][1]} letters, all done {r['total_ms'] / 1000:.2f} s | {r['say'][:100]}")
            return
        body, old, rich, to = "<Message>", "<Old draft>", "<Notes>", "<To>"      # their numbers, once the page is loaded
        J = lambda s: json.dumps(s, ensure_ascii=False)
        r = run("write", f'set {body} {J(LETTER)}\ndone changed {body}'); T = t.js("T.body")
        check("the whole letter is there, letter for letter", text("body") == LETTER, repr(text("body")))
        check("it began long before the text was finished", T[0][0] / 1000 < brain.over - .8, (T[0][0] / 1000 - r["began"], brain.over - r["began"]))
        print("      first letters after", round(T[0][0] / 1000 - r["began"], 2), "s, last after", round(T[-1][0] / 1000 - r["began"], 2), "s; the model wrote until", round(brain.over - r["began"], 2), "s;", r["status"], r["total_ms"], "ms")
        r = run("replace", f"set {old} {J(LETTER)}\ndone changed {old}"); check("an old draft is replaced", text("old") == LETTER, repr(text("old")))
        r = run("add", f'add {old} {J(LETTER)}\ndone changed {old}'); check("or kept, with the new text behind it", flat(text("old")) == flat("This was here before. It has two lines. Keep or replace it. " + LETTER), repr(text("old")))
        r = run("rich", f"set {rich} {J(LETTER)}\ndone changed {rich}"); check("a rich text box", flat(text("rich")) == flat(LETTER), repr(text("rich")))
        r = run("one line", f"set {to} {J(LETTER)}\ndone changed {to}"); check("a box with one line", flat(text("to")) == flat(LETTER), repr(text("to")))
        js = json.dumps(dict(do="set", id=0, value=LETTER, add=True), ensure_ascii=False).replace('"id": 0', '"id": ' + old)
        r = run("json add", js + "\n" + '{"do":"done","expect":[{"changed":%s}]}' % old); check("JSON that says only at its end that the draft stays", flat(text("old")).startswith("This was here before.") and flat(text("old")).endswith("Best, Terp"), repr(text("old")))
        js = json.dumps(dict(do="set", id=0, value=LETTER), ensure_ascii=False).replace('"id": 0', '"id": ' + body)
        r = run("json", js + "\n" + '{"do":"done","expect":[{"changed":%s}]}' % body); T = t.js("T.body"); check("JSON is typed along as well", text("body") == LETTER and T[0][0] / 1000 < brain.over - .8, (repr(text("body")), T[:1], brain.over))
        r = run("stop", f"set {body} {J(LETTER * 3)}\ndone changed {body}", (1.6, lambda: setattr(L, "halted", True))); n = len(text("body")); time.sleep(.6)
        check("stop ends it in the middle of the text", r["status"] == "stopped" and 0 < n < len(LETTER) * 2 and len(text("body")) - n < 12, (r["status"], n, len(text("body"))))
        def away(): other = tab(); other.js("document.getElementById('to').focus()"); other.close()
        r = run("he clicks elsewhere", f"set {body} {J(LETTER)}\ndone changed {body}", (1.2, away))
        check("he clicks into another box meanwhile: at most a few letters land there, and the text is whole", len(text("to")) <= 70 and text("body") == LETTER, (r["status"], repr(text("to")), repr(text("body"))[:300]))
        old_ = old; old = "See the list. " + " ".join(f"This is sentence {i} of a long note." for i in range(150)); fill = "rich.innerHTML='See <a href=x>the list</a>. '+" + J(old[14:])
        r = run("behind a long one", f"add {rich} {J(LETTER)}\ndone changed {rich}", None, fill); now = flat(text("rich")); check("behind a long text with a link in it: all of it is there once, and the link still is one", now == flat(old + " " + LETTER) and t.js("rich.querySelectorAll('a').length") == 1, (r["status"], r["say"], len(old), len(now), now[-700:]))
        r = run("he clicks elsewhere", f"add {old_} {J(LETTER)}\ndone changed {old_}", (1.2, away)); check("the same for a box that holds only text", flat(text("old")) == flat("This was here before. It has two lines. Keep or replace it. " + LETTER) and len(text("to")) <= 70, (r["status"], r["say"], repr(text("to")), repr(text("old"))[:600]))
        def inside(): other = tab(); other.js("getSelection().setPosition(rich.firstChild,2)"); other.close()
        r = run("he moves the cursor", [f"add {rich} {J(LETTER)}\ndone changed {rich}", 'fail "It did not work."'], (1.2, inside), fill); now = flat(text("rich")); check("he goes on writing further up in the same box: a letter in two pieces is not called done", now != flat(old + " " + LETTER) and r["status"] == "fail", (r["status"], r["say"], now[:200]))
        slow = lambda ms: fill + f";rich.addEventListener('beforeinput',()=>{{const t=performance.now();while(performance.now()-t<{ms});}})"
        r = run("slow page and he clicks elsewhere", [f"add {rich} {J(LETTER)}\ndone changed {rich}", 'fail "It did not work."'], (1.2, away), slow(14)); now = flat(text("rich"))
        check("he clicks into another box of a slow page: nothing is there twice", now.startswith(old) and flat(LETTER).startswith(now[len(old):].strip()) and (r["status"] != "done" or now == flat(old + " " + LETTER)), (r["status"], r["say"], len(old), len(now), now[-900:]))
        for ms in (8, 14, 25):
            r = run("slow page", [f"add {rich} {J(LETTER)}\ndone changed {rich}", 'fail "It did not work."'], None, slow(ms)); now = flat(text("rich"))
            check(f"a page that takes {ms} ms for every letter: none of them is there twice", now == flat(old + " " + LETTER) and t.js("rich.querySelectorAll('a').length") == 1, (r["status"], r["say"], len(old), len(now), now[-900:]))
        r = run("he clicks elsewhere", f"add {rich} {J(LETTER)}\ndone changed {rich}", (1.2, away), fill); now = flat(text("rich"))
        check("the same while he clicks into another box: nothing of the long text is lost", now == flat(old + " " + LETTER) and t.js("rich.querySelectorAll('a').length") == 1 and len(text("to")) <= 70, (r["status"], r["say"], len(old), len(now), repr(text("to")), now[-900:]))
        print(f"{good}/{good + bad}")
    finally:
        L.brain.close(); d.watching = False; t.close(); h.close(); lc.stop()


main()
