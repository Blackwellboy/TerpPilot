"""The list of windows: the driver is asked again only when Windows says that something changed, and a window that comes up is noticed at once. No window, no driver.

    python lab/winlist_test.py [times]        times: how long "open the calculator" takes in this pretended Windows, with a driver that needs 100 ms for its list
"""
from here import ROOT
import statistics, sys, time
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import desktop, native
failed = []


def check(name, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if more != "" else ""), flush=True); ok or failed.append(name)


class Winlist:
    """A Windows with some windows in it, and a driver that lists them slowly."""
    def __init__(self, took=0.0):
        self.rows, self.asked, self.took, self.due, self.shapes, self.fronted, self.ticks, self.late, self.new = {1: "Notes", 2: "Letters"}, 0, took, [], {}, [], False, 0, {}
    def come(self):
        for x in [x for x in self.due if x[0] <= time.perf_counter()]: self.due.remove(x); self.rows[x[1]] = x[2]; self.new[x[1]] = time.perf_counter()
        if self.ticks: self.rows[2] = f"{time.perf_counter():.3f} s"
    def titles(self): self.come(); return [(h, 10 + h, t) for h, t in self.rows.items()]
    def shape(self, h): return self.shapes.get(h, (0, 0, 800, 600, False, 0))
    def call(self, tool, **how):
        if tool == "list_apps": return dict(ok=True, data=dict(apps=[dict(name="Calculator", launch_path="calc")]))
        if tool == "bring_to_front": self.fronted.append((how["window_id"], time.perf_counter())); return dict(ok=True)
        self.asked += 1; got = [x for x in self.titles() if time.perf_counter() - self.new.get(x[0], -9) >= self.late]; time.sleep(self.took)
        return dict(ok=True, data=dict(windows=[dict(window_id=h, pid=p, title=t, app_name="explorer.exe" if t == "Downloads" else t + ".exe", minimized=self.shape(h)[4], is_on_screen=not self.shape(h)[4] and not self.shape(h)[5],
                                                     bounds=dict(width=self.shape(h)[2] - self.shape(h)[0]), z_index=100 - h) for h, p, t in got]))


def made(w):
    d = object.__new__(desktop.Desktop); desktop.Desktop.watch = lambda self: None; d.__init__(w, only=set(range(100))); d.front = 1
    d.at = lambda x: x["title"]; native.titles, native.shape = w.titles, w.shape; return d


def opens(took, starts, what=("open", "calculator"), ticks=False, late=0):
    """From the request until its window is in front, less what the app itself needs to come up. ticks: a title elsewhere counts all the time. late: seconds until the driver knows of a new window."""
    w = Winlist(took); w.ticks, w.late = ticks, late; d = made(w); d.apps = {"calculator": dict(name="Calculator", launch_path="calc")}; d.current(); at = []
    d.start = lambda path: (at.append(time.perf_counter() + starts), w.due.append((at[0], 9, "Calculator" if path == "calc" else "Downloads")))
    begun = time.perf_counter(); got = getattr(d, what[0])(what[1])
    return got, w.fronted[-1][1] - begun - starts, w.asked


def main():
    if sys.argv[1:] == ["times"]:
        for what in (("open", "calculator"), ("folder", "downloads")):
            ms = [1000 * opens(.1, .3 + n * .013, what)[1] for n in range(16)]; print(f"{what[0]} {what[1]}: {statistics.median(ms):.0f} ms on top of what the app itself needs, {min(ms):.0f} to {max(ms):.0f}")
        return
    w = Winlist(); d = made(w)
    d.windows(); d.windows(); d.current(); d.has("notes"); d.running("letters"); check("nothing changed: the driver is asked once", w.asked == 1, w.asked)
    w.rows[3] = "Paint"; check("a new window is in the list at once", any(x["title"] == "Paint" for x in d.windows()) and w.asked == 2, w.asked)
    w.rows[2] = "Letters to Ada"; check("so is a new title", any(x["title"] == "Letters to Ada" for x in d.windows()))
    w.shapes[1] = (0, 0, 800, 600, True, 0); check("he made the one in front small: it is not the current one", d.windows()[0]["minimized"] and d.current() is None)
    w.shapes.clear(); d.front = 2; check("he went to another one: that is the current one", d.current() == "Letters to Ada")
    del w.rows[3]; check("a closed one is gone", len(d.windows()) == 2)
    n = w.asked; d.windows(0); check("whoever wants it fresh gets it fresh", w.asked == n + 1)
    w.shape = lambda h: (0, 0, 8, 8, False, 0); d.windows(); w.shape = Winlist.shape.__get__(w); check("too small to be a window, then grown", len(d.windows()) == 2)
    d.only = {11}; check("what may not be seen is left out, also of a list that is known", [x["window_id"] for x in d.windows()] == [1])
    got, late, asked = opens(0, .2); check("an app that starts is brought up when its window comes", got == "Calculator" and late < .1, f"{1000 * late:.0f} ms, asked {asked} times"); check("and the driver is not asked over and over meanwhile", asked < 6, asked)
    got, late, asked = opens(0, .2, ("folder", "downloads")); check("so is a folder", got == "Downloads" and late < .1, f"{1000 * late:.0f} ms")
    got, late, asked = opens(0, .5, ticks=True); check("a title elsewhere that counts does not keep the driver busy", got == "Calculator" and late < .1 and asked < 14, f"{1000 * late:.0f} ms, asked {asked} times")
    got, late, asked = opens(0, .2, late=.1); check("a driver that hears of a window later than Windows says it", got == "Calculator" and late < .4, f"{1000 * late:.0f} ms, asked {asked} times")
    for what, hidden, title in (("a hidden window that blinks", True, lambda t: ("New message", "Chat")[int(40 * t) % 2]), ("an app that counts while it loads", False, lambda t: f"Loading {t:.3f}%")):
        w = Winlist(); d = made(w); d.apps = {"calculator": dict(name="Calculator", launch_path="calc")}; w.shapes[5] = (0, 0, 800, 600, False, 2 * hidden); at = []
        if hidden: w.rows[5] = "Chat"
        def titles(w=w, title=title, hidden=hidden, at=at):
            if hidden or at: w.rows[5] = title(time.perf_counter())
            return Winlist.titles(w)
        native.titles = titles; d.start = lambda path: (at.append(time.perf_counter() + .5), w.due.append((at[0], 9, "Calculator")))
        got = d.open("calculator"); late = w.fronted[-1][1] - at[0]; check(f"{what} does not keep the driver busy either", got == "Calculator" and late < .1 and w.asked < 14, f"{1000 * late:.0f} ms, asked {w.asked} times")
    w = Winlist(); d = made(w); d.apps = {"calculator": dict(name="Calculator", launch_path="calc")}; call, was = w.call, native.uncover
    d.start = lambda path: [w.due.append((time.perf_counter() + s, h, t)) for s, h, t in ((.05, 8, "Calculator starts"), (.3, 9, "Calculator"))]
    def gone(tool, **how):
        if tool == "bring_to_front" and how["window_id"] == 8: stays or w.rows.pop(8, None); return dict(ok=False)
        return call(tool, **how)
    w.call, native.uncover, stays = gone, lambda h: False, False
    check("a first picture that is gone before it is in front: its window is waited for", d.open("calculator") == "Calculator" and w.fronted[-1][0] == 9)
    w = Winlist(); d = made(w); d.apps = {"calculator": dict(name="Calculator", launch_path="calc")}; call, w.call, stays = w.call, gone, True
    d.start = lambda path: w.due.append((time.perf_counter() + .05, 8, "Calculator"))
    try: d.open("calculator"); check("a window that Windows keeps behind is not called opened", False)
    except desktop.Stop as e: check("a window that Windows keeps behind is not called opened", "in front" in str(e))
    native.uncover = was
    print("all good" if not failed else f"{len(failed)} failed: {failed}"); sys.exit(bool(failed))


if __name__ == "__main__":
    main()
