"""Windows with thousands of lines: everything that can be seen is read, also what stands under the list, and a folder is not read twice.

    python lab/aside.py lab/long_test.py [folder with many files]
"""
import os, subprocess, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
import native, page
from hands import Hands; from desktop import Desktop; from pilot import TerpPilot, Window

good, H = [], Hands("longlab"); H.call("set_agent_cursor_enabled", enabled=False)
def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else str(seen)[:600], flush=True)
def timed(do):
    t = time.perf_counter(); r = do(); return 1000 * (time.perf_counter() - t), r
says = lambda W: sorted((r["role"], r.get("label") or "", str(r.get("value") or ""), bool(r.get("selected"))) for r in W.rows.values())


class Long:
    def __init__(self, kind, *more):
        self.p = subprocess.Popen(["pwsh", "-NoProfile", "-STA", "-File", str(ROOT / "lab/long_window.ps1"), "-Kind", kind, *more], creationflags=0x08000000)
        end, self.at = time.time() + 40, None
        while not self.at and time.time() < end:
            time.sleep(.2); self.at = next((x["window_id"] for x in H.call("list_windows")["data"]["windows"] if x["pid"] == self.p.pid and str(x["title"]).startswith("Long")), None)
        time.sleep(2.5)
    def window(self): return Window(H, self.p.pid, self.at)
    def close(self): self.p.kill(); self.p.wait(5)


def main():
    for kind, name in (("list", "Line {} of the list"), ("tree", "Branch {}")):
        it = Long(kind, "-N", "3000")
        try:
            W = it.window(); ms, _ = timed(W.read); names = [r.get("label") for r in W.rows.values()]
            check(f"{kind}: read in {ms:.0f} ms, {len(W.rows)} controls, with the button below it", "Open" in names, names[-5:])
            check("   not every line of it, only the first ones", name.format(100) in names and name.format(1500) not in names and len(names) < 400, len(names))
            a, l = page.client(), None
            l = a.ElementFromHandle(it.at).FindFirst(4, a.CreatePropertyCondition(page.KIND, 50008 if kind == "list" else 50023))
            far = l.FindFirst(4, a.CreatePropertyCondition(page.NAME, name.format(2000)))
            far.GetCurrentPattern(10017).QueryInterface(page.U.IUIAutomationScrollItemPattern).ScrollIntoView(); time.sleep(.4)
            W.read(); names = [r.get("label") for r in W.rows.values()]; check("   scrolled far down: what is showing there is read", name.format(2000) in names and "Open" in names, names[-20:])
            row = next(i for i, r in W.rows.items() if r.get("label") == name.format(2000)); L = TerpPilot(H, None, lambda *a: False)
            L.steps, L.served, L.typed, L.prior, L.first, L.began, L.waited = [], 0, None, {}, None, 0, 0
            L.act(dict(do="click", id=row), W); time.sleep(.3); W.read()
            check("   and can be picked", W.rows.get(row, {}).get("selected"), W.rows.get(row))
            check("   nothing is kept of a window that does not say when it changes", page.Window.keeps.of(it.at).last[1] is None)
        finally: it.close()

    it, calls = Long("grid", "-N", "4000"), []
    try:                        # Windows needs longer to describe this one than anybody waits
        at = native.w.RECT(); native.u.GetWindowRect(native.w.HWND(it.at), native.c.byref(at)); plain = lambda picture: int.from_bytes(picture[18:22], "little") < 1.2 * (at.right - at.left)         # on a small screen it is given an enlarged one as well
        eyes = type("Eyes", (), dict(words=lambda self, picture: [[("Row", 10, 60, 24, 12), ("0", 38, 60, 8, 12)]] if plain(picture) else []))()
        real = H.call; H.call = lambda tool, **a: (tool == "list_windows" or calls.append(a.get("include_accessibility_tree", True)), real(tool, **a))[1]
        ms, w = timed(Window(H, it.p.pid, it.at, None, eyes).look)
        check(f"a table that cannot be read: its picture instead, after {ms:.0f} ms", calls and not any(calls) and w.blind and [r["label"] for r in w.rows.values() if r["role"] == "Text"] == ["Row 0"] and "Long grid" in w.describe(), (calls, w.rows))
        calls.clear(); tell = Window.TELL; Window.TELL = tell | {native.kind(it.at)}         # a dialog can hold such a table as well
        d = Desktop(H, only={it.p.pid}); d.front, d.apps, d.eager, d.talking = it.at, {}, True, lambda: True; time.sleep(1.5); d.watching = False; Window.TELL = tell
        check("   and it is not read ahead", not calls, calls)
    finally: H.call = real; it.close()

    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="long", dir=os.environ.get("TEMP")))
    made = [] if any(folder.iterdir()) else [folder / f"file {i:04}.txt" for i in range(4000)]
    [f.write_text("x") for f in made]
    new = folder / "aaa just saved.txt"; new.unlink(missing_ok=True)
    it = Long("files", "-Folder", str(folder)); d = None
    try:
        W = it.window(); W.read(); time.sleep(1.4); full = sorted(timed(W.read)[0] for _ in range(5))[2]; was = says(W)
        for _ in range(3):                      # a window of the system's own may just be closing, and then it is read once more
            again, _ = timed(W.recent)
            if again < 40: break
        check(f"{len(list(folder.iterdir()))} files: {full:.0f} ms to read, {again:.1f} ms when nothing changed", again < 40 and says(W) == was, again)
        check("   nothing about a reading itself counts as a change", (W.read(), W.recent())[1].snapshot == page.Window.keeps.of(it.at).last[-1]["snapshot"])
        # the window itself takes a moment to notice; from then on the kept reading may not be used any more
        def shows(name, there=True):
            end = time.time() + 6
            while time.time() < end:
                if any(name in str(r.get("label")) for r in H.call("get_window_state", **W.at, include_screenshot=False, tree_format="elements", max_elements=5000)["data"]["elements"]) == there: break
                time.sleep(.1)
            else: return False
            a, b = says(it.window().recent()), says(it.window().read())
            return a == b and any(name in x[1] for x in a) == there
        time.sleep(1.3); W.read(); new.write_text("x"); check("   a new file is seen", shows("aaa just"))
        W.read(); new.rename(folder / "aaa renamed.txt"); check("   and a new name", shows("aaa renamed"))
        W.read(); (folder / "aaa renamed.txt").unlink(); check("   and that it is gone", shows("aaa renamed", False))
        W.read(); before = says(W); r = next(r for r in W.rows.values() if r["role"] == "ListItem"); H.call("click", **W.at, element_token=r["element_token"]); time.sleep(.8)
        a, b = says(it.window().recent()), says(it.window().read()); check("   and what is picked", a == b and b != before, set(a) ^ set(b))
        time.sleep(1.4); reads = []; real = Window.read; Window.read = lambda self: (reads.append(1), real(self))[1]
        d = Desktop(H, only={it.p.pid}); d.front, d.front_of, d.apps, talks, idle = it.at, lambda x: d.at(x), {}, [False], [False]; d.talking, d.idle, d.eager = lambda: talks[0], lambda: idle[0], True
        talks[0] = True; time.sleep(2); check("while a job is on, its numbers are left alone", not reads, len(reads)); talks[0] = False; time.sleep(1.5); idle[0] = True
        talks[0] = True; time.sleep(2.5); talks[0] = False; check("he begins to talk: read once", len(reads) == 1, len(reads))
        ms, _ = timed(d.current().recent); check(f"and ready when he is done: {ms:.0f} ms", len(reads) == 1 and ms < 40, (len(reads), ms))
    finally:
        if d: d.watching = False
        it.close(); [f.unlink(missing_ok=True) for f in made + [new, folder / "aaa renamed.txt"]]
        if made: folder.rmdir()
        H.close()
    print(f"{sum(good)}/{len(good)}", flush=True); os._exit(not all(good))


if __name__ == "__main__":
    main()
