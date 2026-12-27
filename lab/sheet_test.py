"""Whole diagrams over the screen: the real overlay page in a Chrome without a window, a model that answers from a file. Nothing touches his screen.
    python lab/sheet_test.py [names]"""
from here import LAB, ROOT, SCRATCH
import json, queue, sys, threading, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]
import draw, draw_test as d, pilot, sheet
SCRIPTS, OUT, bad = Path(__file__).parent / "diagrams", Path(SCRATCH + "/sheets"), []
real = d.UI.read_text
d.UI, d.SHOTS = type("Page", (), dict(read_text=lambda s, e: sheet.fonts(real(e))))(), OUT


def check(name, ok, more=""):
    print(("PASS " if ok else "FAIL ") + name, more); ok or bad.append(name)


class Mind:
    name, pace, asked, dead = "startup", .012, [], False
    def ask(self, text, on_text=None, picture=None):
        self.asked.append(text); self.dead = False; time.sleep(.6)
        for row in (SCRIPTS / f"{self.name}.txt").read_text("utf-8").splitlines(True):
            time.sleep(self.pace * len(row) / 4)
            if self.dead: raise RuntimeError("gone")
            on_text(row)
    def drop(self): self.dead = True
    def warm(self): pass


class Host:
    shown, mind = 0, Mind()
    def __init__(self, w, h, scale): self.at, self.sent, self.notes, self.told = dict(id=0, x=0, y=0, w=w, h=h, scale=scale, main=True), queue.Queue(), [], []
    def screens(self): return [self.at]
    def push(self, **m): self.sent.put((time.perf_counter(), m)) if m["t"] == "draw" else self.told.append(m)
    def shell(self, *a, **k): pass
    def brain(self, kind): return self.mind
    def log(self, kind, **f): self.notes.append((kind, f))


def lesson():
    """Its board is trimmed when it has been told to the end, and left alone when it was stopped or cleared on the way."""
    host = Host(1920, 1080, 1.0); D = draw.Draw(host)
    for how in ("told", "stopped", "cleared"):
        L = draw.Lesson(D, "tides", None, host.at, title="Why tides happen"); L.plate(); x, y, wd, hd = L.board; L.beats, L.ended = [], True
        D.put([dict(id="m", k="text", parts=L.ink.text(x + 200, y + 300, ["The moon pulls"], 40, at="start", t=60))], host.at, batch=L.batch)
        dict(told=int, stopped=L.stop, cleared=D.clear)[how](); L.play(); b = [m["parts"][0] for m in D.made if m["k"] == "board"]
        ink = sheet.scene.box_of_all([p for m in D.made if m["k"] != "board" for p in m["parts"]]) if b else ()
        check(f"a lesson {how}: its board", dict(told=len(b) == 1 and b[0]["w"] * b[0]["h"] < .8 * wd * hd and b[0]["x"] < ink[0] and b[0]["y"] < ink[1] and ink[2] < b[0]["x"] + b[0]["w"] and ink[3] < b[0]["y"] + b[0]["h"] if b else 0, stopped=len(b) == 1 and abs(b[0]["h"] - hd) < 1, cleared=not b)[how], (L.board, b)); D.clear()


def main(names):
    lesson()
    for size, (w, h, scale) in dict(his=(2560, 1440, 1.0), wide=(3440, 1440, 1.0), laptop=(1920, 1080, 1.25)).items():
        g = d.Glass("light" if size != "wide" else "dark", w, h, scale); host = Host(w, h, scale); D = draw.Draw(host); up = lambda: g.page.evaluate("document.querySelector('#ov').contentWindow.eval('groups.size')")
        g.page.wait_for_timeout(1000)           # the browser that has just started takes the processor, and the first board would be measured late
        def run(step, during=None, replacement=None):
            """The request in its own thread, the page in this one, as in the app."""
            got, t0 = {}, time.perf_counter()
            def go(what=step, result=got):
                try: result["out"] = D.serve(what, None)
                except BaseException as e: result["err"] = e
                result["ms"] = round(1000 * (time.perf_counter() - t0))
            t = threading.Thread(target=go); t.start(); first = {}
            other = None
            # The first pen stops when replaced. The second still needs the page to receive its drawing and answer.
            while t.is_alive() or (other and other.is_alive()) or not host.sent.empty():
                try: at, m = host.sent.get(timeout=.02)
                except queue.Empty: m = None
                if m:
                    # Give the actual overlay's acknowledgements back to the pen, as the shell does.
                    replies = g.page.evaluate("""m => {
                        const overlay = document.querySelector('#ov').contentWindow, out = [];
                        overlay.eval('s => socket = s')({readyState: 1, send: text => out.push(JSON.parse(text))});
                        overlay.eval('take')(m);
                        return out;
                    }""", json.loads(json.dumps(m)))
                    for reply in replies: D.clicked(reply)
                    for x in m.get("groups", []): first.setdefault("board" if any(p.get("kind") == "board" for p in x["parts"]) else "words", round(1000 * (at - t0)))
                if during and during(time.perf_counter() - t0):
                    during = None
                    if replacement:
                        got["replacement"] = {}
                        other = threading.Thread(target=go, args=(replacement, got["replacement"]))
                        other.start()
            time.sleep(.4); return got, first
        for n in names if size == "his" else names[:2]:
            Mind.name = n; got, first = run(dict(do="draw", diagram=n)); time.sleep(.5); g.shot(f"{size}-{n}")
            heads = [x.split(" ", 1)[1] for x in (SCRIPTS / f"{n}.txt").read_text("utf-8").splitlines() if x.startswith(("title ", "sub "))]; stands = " ".join(m["words"] for m in D.made); check(f"{size} {n}: the headline is there, and the line under it", all(w in stands for h in heads for w in h.split()), (heads, stands[:200]))
            x0, y0, x1, y1 = sheet.scene.box_of_all([p for m in D.made if m["k"] == "diagram" for p in m["parts"]]); b = next(m for m in D.made if m["k"] == "board")["parts"][0]
            seen = g.page.evaluate("document.querySelector('#ov').contentWindow.eval(\"['y','height'].map(k=>+root.querySelector('[data-plate=board]').lastChild.getAttribute(k))\")"); told = [m["on"] for m in host.told if m["t"] == "drawn"]; host.told.clear()
            check(f"{size} {n}: the board ends where the drawing does, on the page as well", b["y"] + b["h"] - y1 <= max(48 * scale, .1 * b["h"]) and abs(sum(seen) - b["y"] - b["h"]) <= 2 and abs(seen[0] - b["y"]) <= 2, (seen, [round(b[k]) for k in "yh"], round(y1)))
            check(f"{size} {n}: the bar hears of it when it is done, not before", told[-1:] == [True] and told.count(True) == 1, told)
            check(f"{size} {n}", "err" not in got and b["x"] < x0 and b["y"] < y0 and x1 < b["x"] + b["w"] and y1 < b["y"] + b["h"] and first["board"] < 80, f"{got} board {first.get('board')} ms, headline {first.get('words')} ms")
        if size == "his":
            seen = []; Mind.name = "startup"; got, _ = run(dict(do="draw", diagram="startup"), lambda t: t > 2.6 and (seen.extend([up(), D.sheet.over.is_set(), {m["name"]: m["id"] for m in D.made if m["name"].startswith("thing")}]) or True))
            check("things appear while it is still being written, and stay the same things", seen[0] > 4 and not seen[1] and seen[2] and all(any(m["id"] == i for m in D.made) for i in seen[2].values()), f"{seen[:2]}, {len(seen[2])} of them")
            Mind.name = "dns"; got, _ = run(dict(do="draw", change="make it about DNS")); check("a change takes its place", "err" not in got and "He wants it changed" in Mind.asked[-1] and "DNS" in D.script["script"].upper() and len({m["batch"] for m in D.made}) == 1 and up() == len(D.made), f"{got.get('ms')} ms, {up()} on the page, {len(D.made)} known"); g.shot("changed")
            check("he can name it", "your diagram" in D.around(), D.around()[:120])
            D.serve(dict(do="draw", clear=True), None); run(dict(do="draw", clear=True)); check("clear takes it all away", up() == 0 and not D.made, up())
            stop = lambda at: lambda t: t > at and (D.stop() or True)
            for name, pace, at in (("while it thinks", .012, 1.4), ("while it draws", .0005, 1.9)):
                Mind.pace = pace; Mind.name = "tax"; got, _ = run(dict(do="draw", diagram="tax"), stop(at)); time.sleep(.3)
                check(f"stop {name}", isinstance(got.get("err"), pilot.Stop) and got["ms"] < 1000 * at + 400 and up() == 0 and not D.made, f"{got} {up()} left")
            Mind.pace = .012; Mind.name = "startup"
            things = sheet.things; sheet.things = lambda *a: (D.stop(), things(*a))[1]          # the worst moment: just before they are laid down
            got, _ = run(dict(do="draw", diagram="startup")); sheet.things = things; check("a stop just before things are laid down", isinstance(got.get("err"), pilot.Stop) and up() == 0 and not D.made, f"{got} {up()} left")
            got, _ = run(dict(do="draw", diagram="startup"), lambda t: t > 2.4, dict(do="draw", diagram="another")); run(dict(do="draw", tone="lime"))
            check("a second one takes the place of one that is still growing", isinstance(got.get("err"), pilot.Stop) and "out" in got.get("replacement", {}) and len({m["batch"] for m in D.made}) == 1 and up() == len(D.made) > 4, f"{got} {up()} on the page, {len(D.made)} known"); D.clear(); run(dict(do="draw", clear=True))
            got, _ = run(dict(do="draw", diagram="startup"), lambda t: t > 2.4 and (D.erase() or True)); check("undone while it grows, it does not come back", isinstance(got.get("err"), pilot.Stop) and up() == 0 and not D.made, f"{got} {up()} left")
            Mind.pace = .002
        g.close()
    print("all good" if not bad else f"{len(bad)} wrong: {bad}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["startup", "llm", "ai", "engine"])
    import os; sys.stdout.flush(); os._exit(bool(bad))
