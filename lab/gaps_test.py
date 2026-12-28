"""How long is it from his last word until something is done, beyond the pause he is given on purpose? The real turn-taking and the real planner loop; ears, brain and hands are stand-ins.

    python lab/gaps_test.py            no sound, no window, no model. With "show" every single run
"""
import statistics, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import app, pilot, words
from turns_test import session

QUIET = .256                                    # seconds of quiet after which the ears call a phrase over
SAYS = {"a short command": "next tab", "a whole order": "Add an order for Ada Lovelace, two brass gears.", "a wish": "I want five of those.", "in the middle": "Can you open the"}


def gap(text, thinks, reads=.1):
    """Seconds from the end of his words until the first step runs. reads: what the speech model needs, thinks: the brain, until its first step is written."""
    s, acted = session(), []; s.push, s.log, s.near, s.voice = lambda **k: None, lambda *a, **k: None, .08, Fake(hush=lambda: False, say=lambda t: None, know=lambda t: None, go_on=lambda: None, kind="local")
    s.ears = Fake(level=.08, peak=.08, talking=True, since=time.perf_counter(), sure=None)
    class Brain:
        long, name, slow, asking, dropped = 10 ** 9, "b", False, False, False
        def ask(self, prompt, on_text=None, picture=None): time.sleep(thinks); on_text('{"do":"click","id":1}\n'); on_text('{"do":"answer","say":"ok"}\n'); return dict(final="", text="")
        def drop(self): return True
        def gone(self): return False
    window = Fake(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="", app="x.exe"); done = lambda *a, **k: acted.append(time.perf_counter())
    l = s.terppilot = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), Brain(), lambda *a: False); l.pointed, l.act = lambda g: "", done
    l.reflex = lambda goal, *a, **k: (done(), dict(status="done", say="", steps=[], quick=True))[1] if goal == SAYS["a short command"] else None
    def work():
        _, goal, _, upto = s.jobs.get(); head = upto if isinstance(upto, app.Head) else None
        l.run(goal, window, 8, Fake(describe=lambda w: "", current=lambda: None), [], **(dict(head=lambda known: s.all_said(head, known, Fake(start=lambda: None)), late=lambda: s.went_on(head)) if head else {}))
    threading.Thread(target=work, daemon=True).start()
    ended = time.perf_counter(); time.sleep(QUIET + reads); s.turn_here(text, ended - 1, ended); s.ears.talking = False
    while not acted and time.perf_counter() - ended < 6: time.sleep(.0005)
    s.state = "over"; return acted[0] - ended if acted else 9.0


def meant(text, thinks, reads=.1):
    """What it has to be: the pause he is given, or the brain's time if that is longer."""
    heard = QUIET + reads
    if text == SAYS["a short command"]: return heard + .05
    return max(min(heard + max(words.patience(text), words.settles(text)), max(heard + thinks, .25 + words.patience(text))), heard + thinks)


def main():
    """The best of seven decides: a busy PC makes some of them late, but a wait that is built in is there every time. What is too slow gets two more tries, and what
    a mere pause of 10 ms takes too long at the same time is the PC's own and not counted: there are about six places on the way where one thread waits for another."""
    bad, times = 0, 7
    for name, text in SAYS.items():
        for thinks in (.2, .7):
            for reads in (.1, .35):
                want = meant(text, thinks, reads)
                for _ in range(3):
                    box, busy = [None] * times, []
                    crew = [threading.Thread(target=lambda i=i: (time.sleep(.013 * i), box.__setitem__(i, gap(text, thinks, reads)))) for i in range(times)]; [t.start() for t in crew]
                    while any(t.is_alive() for t in crew): at = time.perf_counter(); time.sleep(.01); busy.append(1000 * (time.perf_counter() - at) - 10)
                    over = sorted(1000 * (x - want) for x in box); mid = statistics.median(over); ok = over[0] < 25 + 6 * statistics.median(busy)
                    if ok: break
                bad += not ok
                print(f"{'PASS' if ok else 'FAIL'} {name:16} brain {thinks:.1f} s, ears {reads:.2f} s: meant {1000 * want:5.0f} ms, over that {mid:4.0f} ms (from {over[0]:.0f} to {over[-1]:.0f})", *([[round(x) for x in over]] if "show" in sys.argv else []))
    print("all good" if not bad else f"{bad} too slow"); return bool(bad)


if __name__ == "__main__":
    import os; code = main(); sys.stdout.flush(); os._exit(code)
