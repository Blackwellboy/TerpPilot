"""Drawing on the real excalidraw.com when the page is slow, when it takes nothing, and when he says stop: a whole drawing, on the board or over the screen, a report that is right, and nothing left behind.

    python lab/aside.py lab/board_test.py          in the separate test Chrome, on a window station of its own. The model that thinks up the diagram is a script
"""
from here import LAB, ROOT, SCRATCH
import json, os, sys, threading, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]
from types import SimpleNamespace as Fake
import strokes_test as st
import diagram_test as dt
from strokes_test import check, shot, truth
OUT = Path(SCRATCH + "/board"); OUT.mkdir(parents=True, exist_ok=True)
# The page's one thread is busy for a while, three times: keys wait in line, and what comes late comes all at once
SLOW = "(%s).forEach(([at,ms])=>setTimeout(()=>{const t=performance.now();while(performance.now()-t<ms);},at));1"
DEAF = "window.deaf=e=>{e.stopImmediatePropagation();e.preventDefault()};addEventListener('paste',deaf,true);1"
HEARS = "removeEventListener('paste',deaf,true);1"


class Others:
    """All tests that make a window station of their own get the same one, and with it one clipboard. What another test wrote there in the middle of a round says nothing about the drawing."""
    def __init__(self, hwnd):
        import ctypes as c, strokes
        from native import u
        self.wrote, self.ours, pid, u.GetClipboardOwner.restype = 0, set(), lambda h: (lambda z: (u.GetWindowThreadProcessId(h, c.byref(z)), z.value)[1])(c.c_ulong()), c.c_void_p
        fill, now, mine = strokes.Clip.fill, u.GetClipboardSequenceNumber, pid(hwnd)
        def filled(clip, things):
            self.busy = True; a = now()
            try: fill(clip, things)
            finally: self.ours.update(range(a, now() + 9)); self.busy = False         # closing it counts up to eight more
        def watch():
            was = now()
            while True:
                time.sleep(.001); n = now()
                if n != was:
                    busy, owner = self.busy, u.GetClipboardOwner(); same = now() == n; time.sleep(.004)
                    if same and not busy and n not in self.ours and (not owner or pid(owner) != mine): self.wrote += 1
                    was = n
        self.busy, strokes.Clip.fill = False, filled; threading.Thread(target=watch, daemon=True).start()


def eyes(tab, g):
    """The station draws nothing: the board's picture comes from the page, put where the window has it."""
    import base64, ctypes as c, io, numpy as np
    from ctypes import wintypes as w
    from PIL import Image
    from native import u
    def look(hwnd):
        im = np.array(Image.open(io.BytesIO(base64.b64decode(tab.call("Page.captureScreenshot", format="png")["result"]["data"]))).convert("RGB"))[:, :, ::-1]
        b, R = g.doc.CurrentBoundingRectangle, w.RECT(); u.GetWindowRect(hwnd, c.byref(R)); y, x = b.top - R.top, b.left - R.left
        full = np.zeros((R.bottom - R.top, R.right - R.left, 3), np.uint8); full[y:y + im.shape[0], x:x + im.shape[1]] = im[:full.shape[0] - y, :full.shape[1] - x]; return full, (R.left, R.top)
    return look


def main():
    import random, strokes, lab_chrome as lc, pilot, draw as drawing
    mind = dt.Mind(); mind.pace = .01
    repairs = []; me = pilot.TerpPilot(None, None, lambda *a: False, lambda kind, **f: f.get("why") and repairs.append(f["why"]))
    class Host(st.Host):
        """With the real draw.py, up to the point where the page over the screen would draw. What is there: H.draw.made."""
        terppilot, draw = me, None
        def push(self, t, **d):
            st.Host.push(self, t, **d)
            if t == "draw" and d.get("op") == "add":
                self.draw.clicked(dict(t="draw done", screen=d["screen"], seq=d["seq"], n=sum(len(g["parts"]) for g in d["groups"])))
        def screens(self): return [dict(id=0, x=0, y=0, w=1920, h=1080, scale=1, main=True)]
        def shell(self, *a, **k): pass
        def quick(self, text, window): pass
    H = Host(); H.draw = drawing.Draw.__new__(drawing.Draw); H.brain = lambda kind="fast": mind; H.shown = 0; H.draw.__init__(H); me.host = H; H.owner = lambda do: dict(draw=H.draw, sketch=S, drag=S).get(do)
    g, tab = st.lab("https://excalidraw.com/"); his, said, skipped = [], [], 0
    ids = lambda: {q["id"]: (q["x"], q["y"]) for q in truth(tab)}
    say = lambda *a: said.append(a)
    undone = lambda was, now: all(now.get(i) == v for i, v in was.items())

    def clear():
        """Only his box on the board: the last round, or the last run, can have left something."""
        if len(ids()) != len(his):
            put = tab.call("Page.addScriptToEvaluateOnNewDocument", source=f"localStorage.setItem('excalidraw', {json.dumps(json.dumps(his))})")["result"]["identifier"]
            tab.call("Page.reload"); time.sleep(3); tab.call("Page.removeScriptToEvaluateOnNewDocument", identifier=put); g.read()

    def rounds(most):
        """Each on a clean board, and again when another test wrote on the shared clipboard meanwhile."""
        nonlocal skipped
        for n in range(most):
            while True:
                S.halt = False; clear(); me.past.begin(); me.steps, me.report, me.served, me.even = [], "", 0, me.past.count; H.notes.clear(); H.draw.clear(); said.clear(); others.wrote = 0
                yield n, ids()
                if not others.wrote or skipped > 14: break
                skipped += 1; print("   (again: another test wrote on the clipboard)", flush=True)
            for a in said: check(*a)

    def draw(**step):
        """Gives how long it took, and what was said if it broke off."""
        t = time.perf_counter()
        try: S.serve(dict(do="sketch", **step), g); return time.perf_counter() - t, ""
        except Exception as e: return time.perf_counter() - t, str(e)

    def back():
        S.halt = False
        try: [d.back() for d in me.past.jobs()[0]]
        except Exception as e: return repr(e)
    try:
        clear(); strokes.picture = eyes(tab, g)
        S = strokes.Strokes(H); r = random.Random(4); times = []; others = Others(g.at["window_id"])
        x = strokes.Excalidraw(g, S.pen(g)); a = x.area; x.tool("r"); x.pen.stroke([(a[0] + 60, a[1] + 60), (a[0] + 200, a[1] + 160)], 120); x.pen.key("escape"); his = truth(tab)
        check("a box of his own is there", len(his) == 1, str(ids()))

        for n, was in rounds(int(os.environ.get("ROUNDS", 6))):                 # three slow moments in every drawing
            mind.name = ("startup", "swap", "morning")[n % 3]
            tab.js(SLOW % json.dumps([[r.randint(1500, 7000), r.randint(400, 1500)] for _ in range(3)]))
            took, why = draw(diagram=mind.name); time.sleep(max(0, 9 - took)); now = ids(); new = set(now) - set(was); times.append(round(took, 1)); shot(tab, OUT / f"slow{n}.png")
            say(f"slow {n}: a whole drawing in under 20 s, and one of them", not why and (len(H.draw.made) > 9 or len(new) > 60) and took < 20 and bool(H.draw.made) != bool(new) and undone(was, now), f"{took:.1f} s, {len(new)} things | {S.drew} | {me.report} {why} {[str(q.get('text', ''))[:90] for q in H.notes]}")
            if new: why = back(); say("   and undo that takes all of it away, and his box stays", ids() == was, f"{len(new)} to {len(ids()) - len(was)} {why or ''}")

        for n, was in rounds(1):                                                # the board takes nothing any more
            mind.name = "swap"; tab.js(DEAF); took, why = draw(diagram="swap")
            say("a board that takes nothing: the same diagram over the screen, and he hears where it is", "Liquidity pool" in " ".join(m["words"] for m in H.draw.made) and len(H.draw.made) > 9 and "on your screen instead" in me.report and "over the screen" in S.told(dict(do="sketch")) and ids() == was, f"{took:.1f} s, {len(H.draw.made)} things | {me.report} | {S.drew} {why}")
            do = [d.do for d in (me.past.jobs() or [[]])[0]]; why = back(); say("   and undo that takes that one away", do == ["draw"] and not H.draw.made, f"{do} {why or ''}")
            me.report = ""; took, why = draw(scene=[st.FLOW], way="paste"); say("the same for plain shapes", "Database" in " ".join(m["words"] for m in H.draw.made) and "on your screen instead" in me.report and ids() == was, f"{me.report} | {[m['words'] for m in H.draw.made]} | {len(ids()) - len(was)} more {why}"); tab.js(HEARS)

        for n, was in rounds(int(os.environ.get("STOPS", 8))):                  # stop, at any moment
            mind.name, mind.pace, after = "swap", .001, 1.3 + .35 * n
            alarm = threading.Timer(after, S.stop); alarm.start(); took, why = draw(diagram="swap"); alarm.cancel(); time.sleep(1.5); now = ids(); left = len(now) - len(was); told = me.midway()
            say(f"stop after {after:.1f} s: nothing stays, or he can take it back", undone(was, now) and told == ((True, True) if left else (False, False)), f"{left} left | {why} | {told}")
            if left: why = back(); say("   and undo that does", ids() == was, f"{len(ids()) - len(was)} left {why or ''}")

        for n, was in rounds(1):
            alarm = threading.Timer(1.1, S.stop); alarm.start(); took, why = draw(scene=[st.FLOW]); alarm.cancel(); left = len(ids()) - len(was)
            say("plain shapes, stopped halfway: it knows that part of it is there", why == "you said stop" and left > 0 and me.midway() == (True, True), f"{left} things, {me.midway()}, {S.drew} | {why}")
            why = back(); say("   and undo that takes them away and leaves his", ids() == was, f"{len(ids()) - len(was)} left {why or ''}")
        # the whole way: the planner, with a brain that says "done" before it can know what became of it
        for n, was in rounds(1):
            mind.name, mind.pace = "swap", .001; me.brain = Fake(lines=0, drop=lambda: False, ask=lambda prompt, on_text=None, picture=None: [on_text(t) for t in ('{"do":"sketch","diagram":"how a swap works"}\n', '{"do":"done","say":"It is on your board."}\n')] and "")
            front = Fake(current=lambda: g, rolling=lambda: False, allowed=lambda p: False, describe=lambda w=None: "", windows=lambda: [], numbers={}, front=None, seen={})
            alarm = threading.Timer(2.6, lambda: (setattr(me, "halted", True), S.stop())); alarm.start(); one = me.run("put a picture of how a swap works on it", g, 8, front); half = me.midway(); alarm.cancel(); time.sleep(1); left = len(ids()) - len(was)
            say("the whole way, stopped: what he hears fits what is there", one["status"] == "stopped" and half == ((True, True) if left else (False, False)), f"{left} left, {half}, {one['status']}: {one['say']}")
            left and back(); S.halt = me.halted = False; tab.js(DEAF); two = me.run("put a picture of how a swap works on it", g, 8, front); tab.js(HEARS)
            say("the whole way, on a board that takes nothing: not what the brain says, but where it is", two["status"] == "done" and "on your screen instead" in two["say"] and len(H.draw.made) > 9 and ids() == was, f"{two['status']}: {two['say']} {repairs}")
        print("INFO seconds with three slow moments:", times, "| rounds that did not count, because another test wrote on the shared clipboard:", skipped)
    finally: lc.stop()


if __name__ == "__main__":
    if sys.argv[1:2] == ["station"]:
        sys.stdout = sys.stderr = open(sys.argv[2], "w", encoding="utf-8", buffering=1)
        try: main()
        except BaseException: __import__("traceback").print_exc(); st.bad.append("it broke")
        os._exit(bool(st.bad))
    st.OUT = OUT; sys.exit(st.apart(file=__file__, most=460))
