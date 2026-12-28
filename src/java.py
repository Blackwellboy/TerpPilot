"""Programs made with Java (Swing). Windows is told nothing about what is in them, and they take no press from the background. But Java has a bridge of its own, made
for screen readers, and where that is switched on, everything can be read and pressed without the mouse and without the window coming to the front.

hands.py sends everything for such a window here, and gets the answers in the driver's own form. jab.py does the asking, in a program of its own.
Where the bridge is off, he is offered to have it switched on: one line in a file in his user folder, which Java reads when a program starts.
"""
import atexit
import ctypes as c
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
from ctypes import wintypes as w
from pathlib import Path

import chords
import gaming
import knobs
import native
import privacy
from native import k, u
from pc import keep

WINDOW = re.compile(r"SunAwt(?:Frame|Dialog|Window)$")
HOME = Path.home()                      # the tests put a folder of their own here
LINE = "assistive_technologies=com.sun.java.accessibility.AccessBridge"
SLOW = 1.0                              # so long it waits for an answer
HUNG = "the program does not answer right now"
ASKS = "this program asks something, and until he has answered that himself it takes nothing else"
NONE = "this Java program comes without Java's bridge, so it takes nothing from the background"
UNSURE = "{} was given to the program, but it has not answered since, so nobody knows whether it worked. Look before you do it again"
OFF = "this is a Java program, and Java's bridge is off in it, so it takes nothing from the background"
FRONT = "Background delivery is not available for this key in a Java program"          # pilot.py knows these words: then the window comes to the front for it
KEYS = set("enter return backspace delete del home end left right up down ctrl+a ctrl+c ctrl+x ctrl+v ctrl+home ctrl+end".split())
known, lock = {}, threading.Lock()


class Program:
    """One Java program: does it have its bridge on, where is the library for that, and who asks."""
    heard = 0                               # when it last gave a sign

    def __init__(self, pid):
        k.OpenProcess.restype = w.HANDLE
        self.pid, self.handle, self.lock, self.p, self.n, self.open, self.asks = pid, w.HANDLE(k.OpenProcess(0x101410, False, pid)), threading.RLock(), None, 0, 0, None
        self.where, self.menus, paths = {}, (0, 0, []), modules(self.handle)
        self.on = any(x.name.casefold().startswith("javaaccessbridge") for x in paths)
        places = [x.parent.parent for x in paths if x.name.casefold() == "jvm.dll"] + [Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32"]
        self.dll = next((d for x in places if (d := x / "windowsaccessbridge-64.dll").is_file()), None)
        self.has = self.dll and any(places[0].glob("javaaccessbridge*.dll"))         # a cut-down Java comes without it

    def gone(self):
        return k.WaitForSingleObject(self.handle, 0) != 0x102

    def start(self):
        self.p = subprocess.Popen([sys.executable, "-I", "-S", str(Path(__file__).with_name("jab.py")), str(self.dll), str(self.pid)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, creationflags=0x08000000, encoding="utf-8")
        self.lines, self.open = queue.Queue(), 0

        def listen(p, lines):
            for line in p.stdout:
                lines.put(json.loads(line))
            lines.put(None)
        threading.Thread(target=listen, args=(self.p, self.lines), daemon=True).start()

    def answer(self, wait):
        """What came back for the question that is open: the answer, or nothing yet."""
        end = time.perf_counter() + wait
        while self.open:
            try:
                got = self.lines.get(timeout=max(.001, end - time.perf_counter()))
            except queue.Empty:
                return None
            if got is None:
                self.p, self.open = None, 0
                raise ValueError(HUNG)
            self.heard = time.perf_counter()
            if "busy" not in got and got["n"] == self.open:
                self.open = 0
                return got
        return None

    def ask(self, do, *with_, wait=SLOW, press=""):
        """press: what is being done, in words. Then a dialog that comes up ends the waiting too: the program answers only once somebody has answered that."""
        with self.lock:
            if self.waits():
                raise ValueError(ASKS)
            if self.open and self.answer(SLOW) is None and self.open:
                raise ValueError(HUNG)          # nothing new is given to it, least of all the same press once more
            if not self.p or self.p.poll() is not None:
                self.start()
                wait += 1.5
            before = dialogs(self.pid) if press else ()
            self.n += 1
            self.open, self.asks = self.n, None
            try:
                self.p.stdin.write(json.dumps({"do": do, "with": with_, "n": self.n}) + "\n")
                self.p.stdin.flush()
            except OSError:
                self.p, self.open = None, 0
                raise ValueError(HUNG)
            end = time.perf_counter() + wait
            while (got := self.answer(.05 if press else .2)) is None:
                if new := [h for h in dialogs(self.pid) if h not in before] if press else ():
                    if (got := self.answer(.2)) is not None:       # a window that needs no answer
                        break
                    self.asks = new[0]
                    return None
                if time.perf_counter() > max(end, self.heard + SLOW):        # a big window takes longer, and says that it goes on
                    raise ValueError(UNSURE.format(press) if press else HUNG)
            if "why" in got:
                raise ValueError(got["why"])
            return got["back"]

    def waits(self):
        """Is the dialog still open that came up when something was pressed here? Java answers no question until then, so nobody but him can press in it."""
        if self.open and self.asks and u.IsWindowVisible(w.HWND(self.asks)):
            return True
        self.asks = None
        return False

    def close(self):
        if self.p and self.p.poll() is None:
            self.p.kill()
        k.CloseHandle(self.handle)


def modules(process):
    """The libraries a program has loaded."""
    f = c.WinDLL("psapi")
    f.EnumProcessModulesEx.argtypes, f.GetModuleFileNameExW.argtypes = [w.HANDLE, c.c_void_p, w.DWORD, c.c_void_p, w.DWORD], [w.HANDLE, w.HMODULE, w.LPWSTR, w.DWORD]
    all_, n, out = (w.HMODULE * 1024)(), w.DWORD(), []
    if process.value and f.EnumProcessModulesEx(process, all_, c.sizeof(all_), c.byref(n), 3):
        for m in all_[:min(1024, n.value // c.sizeof(w.HMODULE))]:
            b = c.create_unicode_buffer(600)
            if f.GetModuleFileNameExW(process, m, b, 600):
                out.append(Path(b.value))
    return out


def dialogs(pid):
    return [h for h in knobs.tops(pid) if native.kind(h) in ("SunAwtDialog", "#32770")]         # the second: Windows' own, for opening and saving a file


def program(hwnd):
    """The Java program this window belongs to, or nothing if it is another kind of window."""
    if not hwnd or not WINDOW.match(native.kind(hwnd)):
        return None
    with lock:
        for pid, x in list(known.items()):
            if x.gone():
                known.pop(pid).close()
        pid = gaming.owner(hwnd)
        return known.get(pid) or known.setdefault(pid, Program(pid))


def ready(hwnd):
    """The same, if its bridge is on."""
    p = program(hwnd)
    return p if p and p.on and p.dll else None


def waits(hwnd):
    p = program(hwnd)
    return bool(p and p.waits())


@atexit.register
def close():
    while known:
        known.popitem()[1].close()


# ---- what the driver would do ------------------------------------------------
def hands(call, tool, args):
    start, hwnd = time.perf_counter(), args.get("window_id") or args["target"]["window_id"]
    p, data, why, looks = program(hwnd), {}, "", tool == "get_window_state"
    on = p.on and p.dll
    if args.get("delivery_mode") == "foreground" or tool not in DOES and not looks or not on and tool in ("get_window_state", "hotkey", "scroll", "set_value") or looks and (args.get("include_screenshot") or args.get("include_accessibility_tree") is False):
        return call(tool, **args)
    try:
        if not on:
            raise ValueError(OFF if p.has else NONE)        # the driver says that it worked, and nothing arrives
        if looks:
            data = read(p, hwnd, args.get("query"))
        else:
            # One program can have several windows. Only a dialog still waiting on this one may take its press.
            target = p.where.get(args.get("element_token"), hwnd) if tool in ("click", "set_value") else hwnd
            if target != hwnd and target not in native.popups(hwnd):
                raise ValueError("that control is in another window")
            if not u.IsWindowEnabled(w.HWND(target)):
                raise ValueError("a dialog of this program is open and has to be answered first")
            DOES[tool](p, target, args)
    except ValueError as e:
        why = str(e)
        if looks and why.startswith("Java's bridge"):       # it has nothing to say about this window: then it is read as any other
            return call(tool, **args)
    return dict(ok=not why, text=why, data=data, image=None, ms=round(1000 * (time.perf_counter() - start), 1))


def read(p, hwnd, query=None):
    hit = p.ask("find", query, wait=4) if query else None
    if hit:
        n, row, count = hit
        middle = lambda box: box[1] + (row + .5) * (box[3] - box[1]) / count
        roll(p, hwnd, n, lambda box, frame: 0 if frame[1] < middle(box) < frame[3] - 4 else middle(box) - (frame[1] + frame[3]) / 2)
    d = p.ask("read", [hwnd, *(h for h in native.popups(hwnd) if WINDOW.match(native.kind(h)))])
    p.where = {e["element_token"]: e["window"] for e in d["elements"]}
    if query:                                   # not only the rows: it may be the words of a button
        d["elements"] = [e for e in d["elements"] if knobs.flat(query) in knobs.flat(f"{e['label']} {e['value'] or ''}")]
    return dict(d, window_title=native.title(hwnd), app_name=privacy.program(p.pid))


def roll(p, hwnd, part, way, most=80):
    """Turn the wheel over a part of the window until way() gives 0. It gets where that part is and the frame it slides in, and says how far to go, down or up.
    Java looks at the place in the message, not at the mouse. Says how far it came."""
    first = was = None
    for _ in range(most):
        now = p.ask("slides", part)
        if not now or now[1] == was:
            break
        _, was, frame = now
        first = first or was
        if not (far := way(was, frame)):
            break
        x, y, turns = (frame[0] + frame[2]) // 2, (frame[1] + frame[3]) // 2, max(1, min(200, round(abs(far) / 60)))
        u.SendMessageTimeoutW(w.HWND(hwnd), 0x20A, (120 * (turns if far < 0 else -turns) & 0xFFFF) << 16, (y & 0xFFFF) << 16 | x & 0xFFFF, 2, 800, c.byref(c.c_size_t()))
        time.sleep(.03)
    return abs(was[1] - first[1]) if was else 0


def scroll(p, hwnd, args):
    now = p.ask("slides")
    if not now:
        raise ValueError("there is nothing to scroll here")
    part, box, frame = now
    pages = args.get("amount") or 1
    goal = box[1] + (1 if args.get("direction") == "up" else -1) * (pages if pages < 50 else 10 ** 6) * .9 * (frame[3] - frame[1])        # where its upper edge should be then. 50 is to the end
    if not roll(p, hwnd, part, lambda box, frame: 0 if abs(box[1] - goal) < 30 else box[1] - goal):
        raise ValueError("it does not go any further that way")


def key(p, hwnd, args):
    keys = "+".join(args["keys"]) if args.get("keys") else str(args.get("key"))
    if knobs.flat(keys) in ("space", "tab"):            # it would land on whatever had the keyboard last
        raise ValueError(f"{keys} cannot be pressed in a Java program. Press the button itself")
    if knobs.flat(keys) not in KEYS:
        raise ValueError(FRONT)
    p.ask("key", knobs.flat(keys), hwnd, press=keys)


def point(p, hwnd, args):
    if not args.get("element_token"):
        raise ValueError("what is only painted in a Java program cannot be pressed from the background")
    p.ask("click", args["element_token"], hwnd, press="the press")


def never(p, hwnd, args):
    raise ValueError("a Java program takes no right click, double click or dragging from the background")


DOES = dict(right_click=never, double_click=never, drag=never, click=point, press_key=key, hotkey=key, scroll=scroll, type_text=lambda p, hwnd, a: p.ask("type", a["text"], hwnd, wait=2, press="the text"),
            set_value=lambda p, hwnd, a: p.ask("set", a["element_token"], str(a["value"]), hwnd, wait=4, press="the value"))


# ---- its menus and shortcuts ---------------------------------------------------
def entries(hwnd, sure=False):
    """All of the menu bar: [path, is it switched on, its keys]. Nothing opens for that. sure: a program that is too busy to tell must not look like one without menus."""
    p = ready(hwnd)
    if not p:
        return []
    if p.menus[0] != hwnd or time.monotonic() - p.menus[1] > 5:
        begun = time.monotonic()
        try:
            all_ = p.ask("menus", hwnd)
            p.menus = hwnd, time.monotonic() + 10 * (time.monotonic() - begun), all_          # 2,000 entries take a second, so those are kept longer. Before one is pressed, it is looked at once more
        except ValueError:
            if sure:
                raise
            return []
    return p.menus[2]


def menu(hwnd, path):
    """Like knobs.menu: [] when it is done, the names when the path only led to another menu."""
    if not u.IsWindowEnabled(w.HWND(hwnd)):
        raise ValueError("a dialog of this program is open and has to be answered first")
    said, have = [], [e[0] for e in entries(hwnd, True)]
    for name in path:
        next_ = list(dict.fromkeys(p[len(said)] for p in have if p[:len(said)] == said and len(p) > len(said)))
        said.append(next_[knobs.one(name, next_, "in this menu")])
    if said not in have:
        return [p for p in have if p[:len(said)] == said]
    program(hwnd).ask("press", hwnd, said, press=" > ".join(said))
    return []


def says(hwnd, keys, sure=False):
    """The menu entry with this shortcut behind it, and of two the one that is not greyed out. Two that work are not to be told apart: Java 8 and 21 name a key by its first letter,
    so Ctrl+P, Ctrl+Period and Ctrl+Plus all come as ctrl+p."""
    hits = [(not on, n, p) for n, (p, on, its) in enumerate(entries(hwnd, sure)) if its and chords.read(its) == chords.read(keys)]
    if len({knobs.flat(p[-1]) for off, _, p in hits if not off}) > 1:
        raise ValueError(f"{keys} may be any of these here: {', '.join(' > '.join(p) for off, _, p in hits if not off)}. Use menu with the one that is meant")
    return min(hits)[2] if hits else None


# ---- switching the bridge on --------------------------------------------------------
def file():
    return HOME / ".accessibility.properties"


def lines():
    try:
        return file().read_text("latin-1").splitlines()
    except FileNotFoundError:
        return []


ours = lambda line: re.match(r"\s*assistive_technologies\s*[=:]", line)
BRIDGE = LINE.partition("=")[2]


def listed():
    return any(ours(x) and BRIDGE in x for x in lines())


def switch(on):
    """What else stands in that file stays, also another helper that is named there."""
    old = lines()
    names = [n.strip() for x in old if ours(x) for n in re.split(r"[=:]", x, maxsplit=1)[1].split(",") if n.strip() and n.strip() != BRIDGE] + [BRIDGE] * on
    new = [x for x in old if not ours(x)] + ["assistive_technologies=" + ",".join(names)] * bool(names)
    if new or old:
        keep(file(), ("\n".join(new) + "\n" * bool(new)).encode("latin-1"))
    if listed() != on:
        raise RuntimeError("the file .accessibility.properties could not be changed")


COSTS = "One line in .accessibility.properties in your user folder. It counts for every Java program you start after that. One that comes with a cut-down Java may refuse to start until you say: switch Java's bridge off"


def offer(hwnd, approve):
    """For a program that has the bridge and does not use it. Gives what to tell him, or nothing if there is nothing to offer."""
    p = program(hwnd)
    if not p or p.on or not p.has:
        return ""
    if not listed():
        if not approve("Switch on Java's bridge, so that I can work in Java programs", COSTS):
            raise PermissionError("Switch on Java's bridge")
        switch(True)
    return "Java's bridge is on now, but this program was started before that. Can you close it, open it again, and ask me once more?"


ASKED = re.compile(r"(?:please )?(?:(?:switch|turn) (?P<a>on|off) (?:the )?java(?:s|'s)?(?: access)? bridge|(?:switch|turn) (?:the )?java(?:s|'s)?(?: access)? bridge (?P<b>on|off))(?: (?:again|please))*")


class Java:
    """His own words for it. The planner has no step for this."""
    DO, PROMPT = {"java"}, ""

    def __init__(self, host):
        self.host = host

    def quick(self, text, window):
        m = ASKED.fullmatch(knobs.flat(text).replace("\u2019", "'").strip(" .!?"))
        return m and privacy.Sure(do="java", on=(m["a"] or m["b"]) == "on")

    def serve(self, step, window):
        if not isinstance(step, privacy.Sure):
            raise RuntimeError("only the user says whether Java's bridge is on")
        self.was = listed()
        if self.was != step["on"]:
            if not self.host.approve("Switch on Java's bridge, so that I can work in Java programs" if step["on"] else "Switch off Java's bridge", COSTS if step["on"] else ""):
                raise PermissionError("Switch Java's bridge")
            switch(step["on"])

    def told(self, step):
        now = "on" if step["on"] else "off"
        return f"Java's bridge is {now} already" if self.was == step["on"] else f"Java's bridge is {now}, for every Java program you open from now on"
