"""Windows may refuse to bring a window to the front. Then it is lifted over the others, and when that does not help either, it is not called done.
    TERPPILOT_LAB=front python lab/aside.py lab/front_test.py"""
import subprocess, sys, time
from pathlib import Path
TOP = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(TOP / "src"), str(TOP), str(TOP / "lab")]
import desktop, native
from pilot import Stop
MAKE = "import tkinter as t,sys;r=t.Tk();r.title(sys.argv[1]);r.geometry('500x300+100+100');r.mainloop()"
failed = []


def check(name, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if more != "" else ""), flush=True); ok or failed.append(name)


class Refuses:
    """The driver on a day when Windows says no."""
    def call(self, tool, **at): return dict(ok=False, text="foreground activation failed", data={})


def main():
    ps = [subprocess.Popen([sys.executable, "-c", MAKE, f"front test {n}"]) for n in "AB"]
    try:
        hs, end = {}, time.time() + 10
        while len(hs) < 2 and time.time() < end:
            hs = {n: h for n in "AB" if (h := native.u.FindWindowW(None, f"front test {n}")) and native.u.IsWindowVisible(h)}; time.sleep(.05)
        time.sleep(.5); D = desktop.Desktop(Refuses(), only=set()); D.watching, D.at = False, lambda x: x["window_id"]; row = lambda n: dict(pid=1, window_id=hs[n], app_name="Practice")
        native.uncover(hs["A"]); check("two windows over each other: the one behind is known to be covered", native.covered(hs["B"]) and not native.covered(hs["A"]))
        t = time.perf_counter(); got = D.front_of(row("B")); check("refused, so it is lifted, and he sees it", got == hs["B"] and not native.covered(hs["B"]) and native.covered(hs["A"]), f"{1000 * (time.perf_counter() - t):.0f} ms")
        D.allowed, keeps, seen = lambda pid: True, [hs["A"], False], D.went; D.went = type("Went", (), dict(look=lambda self: tuple(keeps)))()        # what is in front, and whether he went there with his own hand is for others to test
        try:
            D.front_of(row("B")); D.look(); check("the other one still has the keyboard: 'this window' is the one he asked for", D.front == hs["B"], (D.front, hs))
            native.uncover(hs["A"]); keeps[1] = True; D.look(); check("he clicks the other one: now that is it", D.front == hs["A"]); D.front_of(row("B")); keeps[0] = native.u.GetDesktopWindow(); D.look(); check("he goes somewhere else: that is it", D.front == keeps[0])
        finally: D.went = seen
        native.uncover(hs["B"])
        check("and it does not stay on top of everything", not native.u.GetWindowLongW(hs["B"], -20) & 8)
        native.u.ShowWindow(hs["A"], 6); time.sleep(.3); D.front_of(row("A")); check("one that was minimised comes back", not native.u.IsIconic(hs["A"]) and not native.covered(hs["A"]))
        real, native.uncover = native.uncover, lambda h: False
        try: D.front_of(row("B")); why = ""
        except Stop as e: why = str(e)
        finally: native.uncover = real
        check("nothing helped: that is said, and not that it is done", "Windows kept another window in front of Practice" in why and D.front == hs["A"], why)
    finally:
        for p in ps: p.kill()
    print("all good" if not failed else f"{len(failed)} failed: {failed}"); sys.exit(bool(failed))


if __name__ == "__main__":
    main()
