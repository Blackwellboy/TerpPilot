"""With a private window of a browser in front an address opens in a private one, never in the normal one. Without a window: the desktop, the browsers and Windows are stand-ins, and go() is the real one.

    python lab/privately_test.py
"""
import sys
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import page                         # first: it decides how COM runs
import desktop, native, privacy, reflex, sent
from pilot import Stop
good = bad = 0


def check(name, ok, more=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok); print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {more!r}"[:600]), flush=True)


NORMAL, PRIVATE, NEWS = 7, 9, "https://news.example.com/a?b=1&c=2"
class Desk(desktop.Desktop):
    """A normal window (7) and a private one (9) of the same browser. An address goes where the command says."""
    def __init__(self, exe, his=(), front=PRIVATE, other=False):
        self.exe, self.his, self.front, self.other = exe, list(his), front, other
        self.tabs, self.started, self.opened, self.visited = {NORMAL: 1, PRIVATE: 1}, [], [], []; self.opener = self.normal
    def normal(self, url): self.opened.append(url); self.tabs[NORMAL] += 1
    def start(self, command):
        self.started.append(command); self.tabs[PRIVATE] += 1
        if self.other: self.tabs[NORMAL] += 1               # his normal window opens a tab of its own in the same moment
    def windows(self): return [dict(window_id=h, pid=h, app_name=self.exe.rsplit("\\", 1)[-1], title="News", minimized=False) for h in self.tabs]
    def front_of(self, x): return self.window(x["window_id"])
    def window(self, hwnd, url=NEWS):
        w = Fake(at=dict(window_id=hwnd), url=url, failed=False, body=[1, 2], app=self.exe.rsplit("\\", 1)[-1]); w.read = lambda: w; w.settle = lambda _: w; w.visit = lambda to: self.visited.append((hwnd, to)); return w


def go(d, url=NEWS, current=None):
    """The real go(), with stand-ins for what Windows says."""
    was = page.tabs, page.address, page.modern, desktop.owner, privacy.file, sent.BOOK.shut, desktop.arguments
    page.tabs, page.address, page.modern = lambda h: [dict(id=i, label="t", selected=True) for i in range(d.tabs[h])], lambda _: NEWS, lambda _: True
    desktop.owner, privacy.file, desktop.arguments = lambda h: h, lambda pid: d.exe if pid else "", lambda pid: d.his
    sent.BOOK.shut = lambda h: h == PRIVATE
    try: return d.go(url, current=current)
    except Stop as e: return str(e)
    finally: page.tabs, page.address, page.modern, desktop.owner, privacy.file, sent.BOOK.shut, desktop.arguments = was


AT = "C:\\Program Files\\Some Browser\\"
for exe, word in {"chrome.exe": "--incognito", "chromium.exe": "--incognito", "brave.exe": "--incognito", "vivaldi.exe": "--incognito", "msedge.exe": "--inprivate", "opera.exe": "--private",
                  "firefox.exe": "-private-window", "zen.exe": "-private-window", "librewolf.exe": "-private-window", "waterfox.exe": "-private-window", "floorp.exe": "-private-window"}.items():
    d = Desk(AT + exe); got = go(d)
    check(f"{exe}: it opens in the private window", d.started == [f'"{AT}{exe}" {word} {NEWS}'] and not d.opened and getattr(got, "at", {}).get("window_id") == PRIVATE, (d.started, d.opened, got))
check("every browser has a word for it, or is refused", set(desktop.PRIVATELY) | {"arc.exe"} == reflex.BROWSERS, reflex.BROWSERS)
for exe in ("C:\\Apps\\arc.exe", "C:\\Tor Browser\\Browser\\firefox.exe"):
    d = Desk(exe); got = go(d); check(f"{exe}: nothing opens anywhere, and it says why", isinstance(got, str) and "private window" in got and not d.started and not d.opened, (got, d.started, d.opened))
d = Desk(AT + "chrome.exe", front=NORMAL); got = go(d); check("a normal window in front: as ever", d.opened == [NEWS] and not d.started and got.at["window_id"] == NORMAL, (d.opened, d.started))
d = Desk(AT + "chrome.exe", front=None); go(d); check("no window at all: as ever", d.opened == [NEWS] and not d.started)
was = desktop.owner, privacy.file, sent.BOOK.shut; desktop.owner, privacy.file, sent.BOOK.shut = lambda h: h, lambda pid: AT + "notepad.exe", lambda h: True
check("a program that is no browser: as ever", Desk(AT + "notepad.exe").veiled() is None); desktop.owner, privacy.file, sent.BOOK.shut = was
d = Desk(AT + "chrome.exe", other=True); got = go(d); check("a new tab in the normal window is not taken for it", got.at["window_id"] == PRIVATE, got)
d = Desk(AT + "chrome.exe"); go(d, current=d.window(PRIVATE)); check("on the same site it stays in the tab", d.visited == [(PRIVATE, NEWS)] and not d.started and not d.opened)
d = Desk(AT + "chrome.exe"); go(d, current=d.window(NORMAL)); check("but not in a normal window behind the private one", not d.visited and d.started and not d.opened, (d.visited, d.started))
d = Desk(AT + "chrome.exe", front=NORMAL); go(d, current=d.window(PRIVATE, "https://other.example.org/")); check("the window he works in counts too", d.started and not d.opened)
d = Desk(AT + "chrome.exe", ["--user-data-dir=C:\\My data", "--profile-directory=Profile 2", "--restore-last-session", "https://old.example.com/"]); go(d)
check("in the same browser data and profile, and nothing else of its start", d.started == [f'"{AT}chrome.exe" "--user-data-dir=C:\\My data" "--profile-directory=Profile 2" --incognito {NEWS}'], d.started)
d = Desk(AT + "firefox.exe", ["-P", "work", "-foreground"]); go(d); check("Firefox names its profile in two words", d.started == [f'"{AT}firefox.exe" -P work -private-window {NEWS}'], d.started)
for command in (NEWS, f'"{AT}chrome.exe" --incognito {NEWS}'):
    try: native.launch(command); got = ""
    except OSError as e: got = str(e)
    check("a test never opens the browser of whoever uses this PC", "a test wanted to open" in got, got)
print(f"{good}/{good + bad}"); sys.exit(bool(bad))
