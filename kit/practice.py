"""What an add-on's test works with: the add-on, loaded the way TerpPilot loads it, and a pretend TerpPilot that writes down what it is asked for.

    a, host = load(__file__)
    a.serve(dict(do="dice", sides=6), None)      what the planner would hand in
    a.quick("flip a coin", None)                 what the user would say
    host.asked, host.aloud, host.shown, host.steps, host.logged, host.known     what the add-on wanted from TerpPilot
    host.cards                                   the same questions with all that stands on the card: dict(what=, item=, who=)
    host.waiting = True                          a question of TerpPilot's is open: host.say and host.know are kept back until it is False again, as in TerpPilot
    host.yes = True                              from now on every question is answered with yes. Without it every one is a no
    host.answer = "blue"                         what the pretend model says
    load(__file__, currency="USD")               the same with an option set, as the user would in data/setup.toml. Without it, each is what addon.toml says
    host.web["https://api.example.com/v1?q=a"] = {"n": 1}      what host.fetch gets there: a dict or list as JSON, a text, a number such as 404, or an error to raise
    host.web["POST https://api.example.com/v1"] = {}           the same for what is sent, once the answer to the question was yes
    host.fetched                                 every request that went out: dict(how="GET", url=..., send=None). One without an answer in host.web fails the test
    a.real, a.module                             the Addon itself and its addon.py, to put pretend things into them
    a.real.host.data                             the add-on's own folder, when it keeps its host as self.host. host.data is TerpPilot's, and the add-on's lies in it: host.data / "addons-data" / NAME
    Window("Total", dict(role="Button", label="Buy"), title="Shop")      a pretend window to hand to serve and quick: a text, or a row with a role.
                                                 host.step works in it: a click turns a CheckBox or picks a RadioButton, and set writes the value. Give those selected=False or True
    host.trouble = True                          from now on what host.step presses changes nothing. An error instead, such as PermissionError("you said no"), is raised by it

Nothing here is real: no voice, no model, no window of the user's, and a folder that is gone afterwards.
"""
import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(next(p for p in (ROOT / "src", ROOT) if (p / "extras.py").is_file())))
sys.path.append(str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="utf-8")
import nowindows                                # before extras: on a Mac or Linux it stands in for what only Windows has
import extras

APART = "TERPPILOT_PRACTICE_CLIPBOARD"          # set in the second run: where the first one was


class Asking:
    """The lock that TerpPilot holds while a question is open. What an add-on wants to say meanwhile waits behind it."""

    def __init__(self):
        self.lock, self.behind = threading.Lock(), 0

    def acquire(self, blocking=True):
        got = self.lock.acquire(blocking)
        self.behind += not got                  # it comes once more, and stands in line then
        return got

    def release(self):
        self.lock.release()

    def __enter__(self):
        self.lock.acquire()

    def __exit__(self, *_):
        self.behind -= 1
        self.lock.release()


class Host:
    def __init__(self):
        atexit.register(self.settle)            # the first one in is the last to run
        self.data = Path(tempfile.mkdtemp(prefix="terppilot-practice-"))
        atexit.register(shutil.rmtree, self.data, True)
        self.line = Asking()
        self.s = SimpleNamespace(asking=self.line)                     # where extras.py looks for it
        self.yes, self.answer, self.said, self.order, self.live, self.open = False, "", "", "", False, False
        self.cards, self.asked, self.aloud, self.known, self.shown, self.steps, self.logged, self.minds = [], [], [], [], [], [], [], []
        self.web, self.fetched, self.unknown, self.pretend = {}, [], [], self.internet
        self.desktop = self.draw = self.trouble = None
        self.terppilot = SimpleNamespace(act=self.act)

    @property
    def waiting(self):
        return self.open

    @waiting.setter
    def waiting(self, is_open):
        if bool(is_open) == self.open:
            return
        self.open = bool(is_open)
        if self.open:
            self.line.acquire()
            return
        self.line.release()
        end = time.monotonic() + 5
        while self.line.behind and time.monotonic() < end:          # what was kept back is said now, so the test can look at once
            time.sleep(.001)

    def act(self, step, window):
        """What host.step leads to."""
        self.steps.append(step)
        if isinstance(self.trouble, Exception):
            raise self.trouble
        if isinstance(window, Window) and not self.trouble:
            window.takes(step)

    def approve(self, what, item="", who=""):
        self.asked.append(what)
        self.cards.append(dict(what=what, item=item, who=who or getattr(extras.ASKING, "who", "")))
        return self.yes

    def say(self, text, exact=False):
        self.aloud.append(text)

    def know(self, text):
        self.known.append(text)

    def push(self, **what):
        self.shown.append(what)

    def shell(self, do, **more):
        self.shown.append(dict(more, t="shell", do=do))

    def log(self, kind, **data):
        self.logged.append(data)

    def brain(self, kind="fast", whose=None):
        return SimpleNamespace(ask=lambda text, *_: self.minds.append(text) or dict(text=self.answer))

    def forget(self, whose):
        pass

    def talk(self):
        return []

    def screens(self):
        return [dict(id=0, x=0, y=0, w=1920, h=1080, scale=1, main=True)]

    def private(self):
        pass

    def internet(self, rules, site, path, how, body, kind):
        """As much of it as the test wrote down."""
        url = f"{site}:{path}" if "address" in rules[site] else f"https://{site}{path}"
        text = body.decode() if body is not None else None
        self.fetched.append(dict(how=how, url=url, send=json.loads(text) if kind == "application/json" else text))
        key = url if how == "GET" else f"{how} {url}"
        if key not in self.web:
            self.unknown.append(key)
            raise AssertionError(f"the test has no answer for host.web[{key!r}]")
        got = self.web[key]
        if isinstance(got, Exception):
            raise got
        return (got, "", b"") if isinstance(got, int) else (200, "", (got if isinstance(got, str) else json.dumps(got)).encode())

    def settle(self):
        """An add-on can swallow the error above, so the test ends with it as well."""
        if self.unknown:
            print("FAIL it asked for what the test has no answer to:", ", ".join(dict.fromkeys(self.unknown)))
            sys.stdout.flush()
            os._exit(1)


class Window:
    """A window that is not there, with what an add-on may look at. rows: texts, or dicts with a role and a label. Its text has every text twice, as that of a web page does."""
    app, url, blind, canvas, loading, menus = "chrome.exe", "https://example.com/", False, None, False, ()

    def __init__(self, *rows, title="Example", **more):
        self.at, self.title, self.painted, self.options = dict(window_id=1, pid=1), title, {}, {}
        self.term = None                        # it is no terminal
        rows = [dict(dict(id=n, role="Text", label="", value="", selected=False, enabled=True), **(dict(label=r) if isinstance(r, str) else r)) for n, r in enumerate(rows, 1)]
        self.rows = {r["id"]: r for r in rows if r["role"] != "Text"}
        self.labels = [r["label"] for r in rows if r["role"] == "Text"]
        self.all = rows
        self.write()
        self.__dict__.update(more)

    def write(self):
        self.text = "\n".join([self.title, *(f"{r['label']}\n{r['value']}" for r in self.all), *self.labels])

    def takes(self, step):
        """Somebody presses or writes in it. For a window that does something else, give it a function of your own: window.takes = ..."""
        row = self.rows[step["id"]] if "id" in step else {}
        if step["do"] == "click" and row.get("role") == "CheckBox":
            row["selected"] = not row["selected"]
        elif step["do"] == "click" and row.get("role") == "RadioButton":
            for r in self.rows.values():
                r["selected"] = r is row if r["role"] == "RadioButton" else r["selected"]
        elif step["do"] == "set":
            row["value"] = str(step["value"])
            self.write()

    def read(self):
        return self
    look = read


def own_clipboard():
    """The clipboard belongs to everything the user has open, also on a hidden desktop. After this line the test works on another one.
    Windows gives all background programs of a user the same other one, so these tests take turns.
    It starts the test once more in a place nobody else is in, and ends the first one with what came of it. Call it before load."""
    if not nowindows.WINDOWS:
        sys.exit("a test with a clipboard needs Windows")
    import msvcrt
    sys.path.append(str(ROOT / "lab"))
    from aside import Made, Startup, alone, c, k, u, w
    u.CreateWindowStationW.restype = u.CreateDesktopW.restype = u.GetProcessWindowStation.restype = w.HANDLE

    def here():
        name = c.create_unicode_buffer(200)
        u.GetUserObjectInformationW(w.HANDLE(u.GetProcessWindowStation()), 2, name, 400, None)
        return name.value
    if APART in os.environ:
        if here() == os.environ[APART]:         # still where the first one is
            sys.exit("no clipboard of its own, so nothing was tried")
        return
    alone(2)
    first, place = here(), u.CreateWindowStationW(None, 0, 0x37F, None)
    if not place or not u.SetProcessWindowStation(w.HANDLE(place)) or not u.CreateDesktopW("practice", None, None, 0, 0x10000000, None):
        sys.exit("Windows gives no second clipboard here")
    os.environ[APART] = first
    s, p, code = Startup(), Made(), w.DWORD(1)
    s.cb, s.desktop, s.flags = c.sizeof(s), here() + "\\practice", 0x100
    s.i, s.o, s.e = handles = [msvcrt.get_osfhandle(f.fileno()) for f in (sys.stdin, sys.stdout, sys.stderr)]
    for h in handles:
        k.SetHandleInformation(w.HANDLE(h), 1, 1)
    if k.CreateProcessW(None, c.create_unicode_buffer(subprocess.list2cmdline([sys.executable, *sys.argv])), None, None, True, 0x08000000, None, None, c.byref(s), c.byref(p)):
        k.WaitForSingleObject(w.HANDLE(p.process), 300_000)
        k.GetExitCodeProcess(w.HANDLE(p.process), c.byref(code))
    sys.exit(code.value)


def load(where, /, **options):
    """where: the add-on's folder, or a file in it. options: what the user set for it. Ends the test with the reason when TerpPilot would not take the add-on."""
    where, host = Path(where).resolve(), Host()
    try:
        a = extras.Extra(host, where if where.is_dir() else where.parent, options)
    except extras.Bad as e:
        sys.exit(f"TerpPilot would not load it: {e}")
    a.module = sys.modules[type(a.real).__module__]
    atexit.register(a.close)
    return a, host
