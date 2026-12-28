"""Cua Driver changes its commands now and then, ends in the middle of something, or takes long to read a window. Version 0.86 dropped four that TerpPilot used: the right click, the double click, shortcuts and hiding its own cursor. Here a stand-in answers as the old one and as the new one do. No window, no real driver.

    python lab/driver_test.py
"""
import json, subprocess, sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
OLD = {"click", "right_click", "double_click", "press_key", "hotkey", "set_agent_cursor_enabled", "list_windows"}
KINDS = dict(old=OLD, new=OLD - {"right_click", "double_click", "hotkey", "set_agent_cursor_enabled"} | {"set_agent_cursor"}, error=OLD - {"right_click", "hotkey"})
KINDS["busy"] = KINDS["old"]
for kind in ("half", "whole"): KINDS[kind] = OLD | {"get_window_state"}
KINDS["cut"] = KINDS["old"]


def stand(kind, book):
    """The other end of the pipe: writes down what was really done."""
    reads = 0
    for line in sys.stdin:
        m = json.loads(line)
        if kind == "hangs": continue
        if "id" not in m: continue
        r = dict(jsonrpc="2.0", id=m["id"])
        if m["method"] != "tools/call": r["result"] = dict(serverInfo=dict(name="cua-driver", version="0"))
        else:
            name, a = m["params"]["name"], m["params"]["arguments"]
            if a.get("key") == "end": sys.exit()
            if name not in KINDS[kind]:
                if kind == "error": r["error"] = dict(code=-32602, message=f"Unknown tool: {name}")
                else: r["result"] = dict(isError=True, content=[dict(type="text", text=f"Permission denied: tool '{name}' has no reviewed risk classification")])
            else:
                with open(book, "a", encoding="utf-8") as f: f.write(json.dumps([name, {k: v for k, v in a.items() if k != "session"}]) + "\n")
                r["result"] = dict(isError=True, content=[dict(type="text", text="background_unavailable")]) if kind == "busy" else dict(content=[dict(type="text", text="ok")])
                if name == "get_window_state":
                    reads += 1; r["result"]["structuredContent"] = dict(snapshot_id=f"s{reads:08x}")
                    if kind == "half": print(json.dumps(r)[:40], end="", flush=True); sys.exit()
        if kind == "cut" and m["method"] == "tools/call": print(json.dumps(r)[:-9], end="", flush=True); sys.exit()
        print(json.dumps(r), flush=True)


if sys.argv[1:2] == ["stand"]: stand(*sys.argv[2:4]); sys.exit()
import tempfile, threading, time, types
import hands
good = []


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen}")


real, book = subprocess.Popen, Path(tempfile.mkdtemp()) / "done.txt"; now = ["old"]
class Sub:
    PIPE, DEVNULL = subprocess.PIPE, subprocess.DEVNULL
    Popen = staticmethod(lambda args, **k: real([sys.executable, __file__, "stand", now[0], str(book)], **k))
hands.subprocess = Sub


def run(kind, *calls):
    """What reached the driver, and what came back."""
    book.write_text("", "utf-8"); now[0] = kind; h = hands.Hands("driver-test"); back = []
    try:
        for tool, a in calls: back.append(h.call(tool, **a))
    finally: h.close()
    return [json.loads(x) for x in book.read_text("utf-8").splitlines()], back


at = dict(pid=1, window_id=0)
all_ = [("set_agent_cursor_enabled", dict(enabled=False)), ("right_click", dict(at, element_token="s1:2")), ("double_click", dict(at, x=3, y=4)), ("hotkey", dict(at, keys=["ctrl", "shift", "t"], delivery_mode="foreground")), ("press_key", dict(at, key="return")), ("right_click", dict(at, element_token="s1:9"))]
did, back = run("old", *all_); check("a driver that has them gets them as before", did == [[t, a] for t, a in all_] and all(b["ok"] for b in back), did)
want = [["set_agent_cursor", dict(enabled=False)], ["click", dict(at, element_token="s1:2", button="right")], ["click", dict(at, x=3, y=4, count=2)], ["press_key", dict(at, key="t", modifiers=["ctrl", "shift"], delivery_mode="foreground")], ["press_key", dict(at, key="return")], ["click", dict(at, element_token="s1:9", button="right")]]
did, back = run("new", *all_); check("one that dropped them gets the same things said its own way, each once", did == want and all(b["ok"] for b in back), did)
did, back = run("error", *all_[1:4]); check("also when it says so with an error", did == [want[1], ["double_click", all_[2][1]], want[3]] and all(b["ok"] for b in back), did)
did, back = run("busy", all_[1], all_[3]); check("any other no is passed on, and nothing is done a second time", len(did) == 2 and not any(b["ok"] for b in back) and back[0]["text"] == "background_unavailable", (did, back))
def later():
    """The driver is renewed while TerpPilot runs: the old one ends, a new one takes its place."""
    book.write_text("", "utf-8"); now[0] = "old"; h = hands.Hands("driver-test")
    try:
        h.call("set_agent_cursor_enabled", enabled=False); now[0] = "new"; gone = h.call("press_key", **at, key="end"); time.sleep(.2); r = h.call("right_click", **at, element_token="s1:2")
        return [json.loads(x) for x in book.read_text("utf-8").splitlines()], gone, r
    finally: h.close()
did, gone, r = later(); check("renewed while TerpPilot runs: its cursor stays hidden and the right click works", did == [["set_agent_cursor_enabled", dict(enabled=False)], ["set_agent_cursor", dict(enabled=False)], want[1]] and not gone["ok"] and r["ok"], (did, gone, r))
def session(*steps):
    """Steps in one life of TerpPilot: a call, or a new kind of driver."""
    book.write_text("", "utf-8"); now[0] = "whole"; h = hands.Hands("driver-test"); back = []
    try:
        for x in steps:
            if isinstance(x, str): now[0] = x; continue
            tool, a = x(back) if callable(x) else x
            try: back.append(h.call(tool, **a))
            except Exception as e: back.append(e)
            time.sleep(.1)
        return [json.loads(x) for x in book.read_text("utf-8").splitlines()], back
    finally: h.close()
look, end, click = ("get_window_state", at), ("press_key", dict(at, key="end")), lambda n: lambda back: ("click", dict(at, element_token=f"{back[n]['data']['snapshot_id']}:7"))
did, back = session(look, click(0)); check("a control is pressed by the number it had in the reading", did[-1] == ["click", dict(at, element_token="s00000001:7")] and back[-1]["ok"], (did, back))
did, back = session(look, end, look, click(0), click(2))
check("a new driver counts its readings from 1 again: a number from before is not pressed in the new one", not back[3]["ok"] and "nothing was done" in back[3]["text"] and [x for x in did if x[0] == "click"] == [["click", dict(at, element_token="s00000001:7")]] and back[4]["ok"], (did, back))
did, back = session(look, "half", end, "whole", look); check("ended, renewed, read: goes on by itself", not back[1]["ok"] and isinstance(back[2], dict) and back[2]["ok"], back)
def halved():
    now[0] = "half"; h = hands.Hands("driver-test"); now[0] = "whole"
    try: return h.call(*look[:1], **at)
    except Exception as e: return e
    finally: h.close()
r = halved(); check("it ends in the middle of an answer: the window is read by a new one", isinstance(r, dict) and r["ok"], repr(r))
def missing():
    """An update has taken the file away just when it is needed."""
    now[0] = "whole"; h = hands.Hands("driver-test"); was, Sub.Popen = Sub.Popen, staticmethod(lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError("driver")))
    try:
        try: first = h.call("press_key", **at, key="end")
        except RuntimeError as e: first = e
        Sub.Popen = was; return first, h.call("click", **at, x=1, y=1)
    finally: Sub.Popen = was; h.close()
first, then = missing(); check("it ends during a key and is not back yet: it is said that the key may have arrived", isinstance(first, dict) and not first["ok"] and "nobody knows" in first["text"], repr(first)); check("  and it goes on once it is back", then["ok"], then)
def hung():
    """The very first start gives no answer. In a thread, or the test would hang with it."""
    import threading
    now[0], hands.STUCK, was, out = "hangs", 1, hands.STUCK, []
    def go():
        try: hands.Hands("driver-test", spare=True); out.append("started")
        except Exception as e: out.append(repr(e))
    t = threading.Thread(target=go, daemon=True); t.start(); t.join(12); hands.STUCK = was; return out
r = hung(); check("the very first start hangs: that is found out, too, and TerpPilot starts without it", r == ["started"], r)
# a window that takes longer to read than usual
import pilot
class Slow:
    """A window that needs so many milliseconds to be read. Less, and nothing comes."""
    def __init__(self, ms): self.ms, self.asked = ms, []
    def call(self, tool, timeout_ms=0, **a):
        self.asked.append(timeout_ms); late = timeout_ms < self.ms
        return dict(ok=True, text="", data=dict(snapshot_id=f"s{len(self.asked)}", elements=[] if late else [dict(element_index=1, role="Button", label="Save", value="", frame=dict(x=0, y=0, w=9, h=9))], truncated=late, **(dict(truncation_reason="timeout") if late else {})))
def reads(hwnd, ms, times): s = Slow(ms); w = pilot.Window(s, 1, hwnd); return s.asked, [(w.read().text.strip(), w.snapshot) for _ in range(times)]
whole = lambda got: all("Save" in x for x, _ in got)
asked, got = reads(990001, 100, 2); check("a quick window is read once, as always", asked == [2000, 2000] and whole(got), asked)
asked, got = reads(990002, 3500, 3); check("one that needs longer gets longer, and from then on at once", asked == [2000, pilot.LONGER, pilot.LONGER, pilot.LONGER] and whole(got), asked)
asked, got = reads(990003, 99999, 3); check("one that never answers is waited for once, not each time", asked == [2000, pilot.LONGER, 2000, 2000] and got[0][1] == "s2", asked)
pilot.PATIENCE[990003] = 0, time.monotonic() - pilot.CHANCE - 1; asked, got = reads(990003, 3500, 2); check("  minutes later it is given another chance", asked == [2000, pilot.LONGER, pilot.LONGER] and whole(got), asked)
asked, got = reads(990002, 99999, 2); check("one that stops answering is not waited for so long each time", asked == [pilot.LONGER, 2000], asked)
def left_out():
    """He said no to it at setup, or security software took it away. Then it comes."""
    was, hands.subprocess = hands.subprocess, subprocess; h = None; why = []; exe = Path(tempfile.mkdtemp()) / "cua-driver.exe"
    import desktop; t = time.perf_counter()          # loading that part takes seconds on a slow PC, and is not the waiting meant here
    try:
        h = hands.Ready("driver-test", exe)
        for _ in range(5):
            why.append(h.call("click", **at)["text"])
        seen = desktop.Desktop.windows(types.SimpleNamespace(listed=((), [], 0), hands=h, allowed=lambda pid: True, front=None, counting=threading.Lock(), numbers={})); took = time.perf_counter() - t
        hands.subprocess = was; now[0] = "old"; exe.touch(); h.started = -99; return why, seen, took, h.call("click", **at)["ok"]
    except Exception as e: return repr(e), None, 0, None
    finally: hands.subprocess = was; h and h.close()
why, seen, took, after = left_out(); check("without a driver TerpPilot still starts, and a press says what is missing", len(why) == 5 and all("install.cmd -Keep" in x for x in why), why)
check("Windows itself says which windows are open then, nobody waits for it, and once it is installed it is used", isinstance(seen, list) and took < 3 and after is True, (seen, took, after))
def cut():
    """It ends in the middle of a long answer."""
    book.write_text("", "utf-8"); now[0] = "cut"; h = hands.Hands("driver-test"); now[0] = "old"
    try: return h.call("list_windows")
    except Exception as e: return dict(ok=False, text=repr(e))
    finally: h.close()
r = cut(); check("ended in the middle of an answer: a look is asked for again", r["ok"], r)
print("all good" if all(good) else f"{good.count(False)} WRONG"); sys.exit(not all(good))
