"""The PC itself: sound, whatever is playing, the window in front, timers, and what TerpPilot remembers.

Everything here is done and then read back by this program, so "done" is a fact and not a guess.
"""
import json
import os
import queue
import re
import subprocess
import threading
import time
from pathlib import Path

import native
from native import u, w

MEDIA = {"play", "pause", "next", "previous"}
SOUND = {"volume", "louder", "quieter", "mute", "unmute"}
FRAME = {"minimize": 6, "maximize": 3, "restore": 9}


class Trouble(Exception):
    pass


class Declined(Trouble):
    """He was asked and said no. That ends the request: the brain does not get to try the same thing again."""


class Player:
    """A warm helper that talks to Windows' own media controls, so it works for Spotify, YouTube and anything else that plays."""

    def __init__(self):
        self.p, self.lock, self.lines = None, threading.Lock(), None

    def ask(self, what, wait=5):
        with self.lock:
            if self.p is None or self.p.poll() is not None:
                exe = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
                self.p = subprocess.Popen([str(exe), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                                           str(Path(__file__).with_name("player.ps1"))], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                          stderr=subprocess.DEVNULL, creationflags=0x08000000)
                self.lines = lines = queue.Queue()
                threading.Thread(target=lambda out=self.p.stdout: [lines.put(x) for x in out], daemon=True).start()
                wait += 8
            try:
                self.p.stdin.write(what.encode() + b"\n")
                self.p.stdin.flush()
                r = json.loads(self.lines.get(timeout=wait))
            except (OSError, ValueError, queue.Empty):
                self.p.kill()
                raise Trouble("Windows' media controls did not answer")
        if not r.pop("ok"):
            raise Trouble(r.get("why") or "that did not work")
        return r

    def close(self):
        if self.p:
            self.p.kill()


player = Player()


def playing():
    """What is playing: dict(title, by, playing), or nothing."""
    try:
        return player.ask("now")
    except Trouble:
        return {}


def media(act):
    player.ask(act)


def speaker():
    import page                                 # sets up COM for this thread the same way everywhere
    page.client()
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    d = AudioUtilities.GetSpeakers()
    if hasattr(d, "EndpointVolume"):
        return d.EndpointVolume
    return d.Activate(IAudioEndpointVolume._iid_, 23, None).QueryInterface(IAudioEndpointVolume)


def volume():
    try:
        s = speaker()
        return round(100 * s.GetMasterVolumeLevelScalar()), bool(s.GetMute())
    except Exception:
        return None


def sound(act, to=None):
    s = speaker()
    if act in ("mute", "unmute"):
        s.SetMute(act == "mute", None)
        if bool(s.GetMute()) != (act == "mute"):
            raise Trouble("the sound did not change")
        return
    now = round(100 * s.GetMasterVolumeLevelScalar())
    want = now + 10 if act == "louder" else now - 10 if act == "quieter" else int(float(to))
    want = max(0, min(100, want))
    s.SetMasterVolumeLevelScalar(want / 100, None)
    if want:
        s.SetMute(False, None)
    if abs(round(100 * s.GetMasterVolumeLevelScalar()) - want) > 1:
        raise Trouble("the volume did not change")


def frame(act, window_id):
    if act == "close":
        u.PostMessageW(w.HWND(window_id), 0x10, 0, 0)       # asks the app to close, so it can still offer to save
        end = time.time() + 2.5
        while time.time() < end:
            if not u.IsWindow(w.HWND(window_id)) or not u.IsWindowVisible(w.HWND(window_id)):
                return
            time.sleep(.05)
        raise Trouble("the window is still open; it may be asking something first")
    u.ShowWindowAsync(w.HWND(window_id), FRAME[act])
    end = time.time() + 1.5
    while time.time() < end:
        small, big = bool(u.IsIconic(w.HWND(window_id))), bool(u.IsZoomed(w.HWND(window_id)))
        if small if act == "minimize" else big if act == "maximize" else not small and not big:
            return
        time.sleep(.04)
    raise Trouble("the window did not change")


def screens():
    """Every monitor: (handle, whole area, area without the taskbar, is it the main one), from left to right."""
    found = []

    class Info(native.c.Structure):
        _fields_ = [("size", w.DWORD), ("all", w.RECT), ("work", w.RECT), ("flags", w.DWORD)]

    def visit(handle, *_):
        i = Info(size=native.c.sizeof(Info))
        u.GetMonitorInfoW(w.HMONITOR(handle), native.c.byref(i))
        found.append((handle, i.all, i.work, bool(i.flags & 1)))
        return True
    u.EnumDisplayMonitors(None, None, native.c.WINFUNCTYPE(w.BOOL, w.HMONITOR, w.HDC, native.c.POINTER(w.RECT), w.LPARAM)(visit), 0)
    return sorted(found, key=lambda s: s[1].left)


def screen_of(window_id):
    u.MonitorFromWindow.restype = w.HMONITOR
    return u.MonitorFromWindow(w.HWND(window_id), 2)


def covers(window_id):
    """Is this window on its whole screen, taskbar and all?"""
    r, now = w.RECT(), next((s for s in screens() if s[0] == screen_of(window_id)), None)
    u.GetWindowRect(w.HWND(window_id), native.c.byref(r))
    return bool(now) and (r.left, r.top, r.right, r.bottom) == (now[1].left, now[1].top, now[1].right, now[1].bottom)


def pick_screen(all_, now, where):
    """Which monitor he means. "Over" is to the main one, or away from it if the window is already there."""
    if len(all_) < 2:
        raise Trouble("there is only one screen")
    at, main = next(i for i, s in enumerate(all_) if s[0] == now), next(i for i, s in enumerate(all_) if s[3])
    away = [i for i in range(len(all_)) if i != at]
    where = str(where or "over").split()[0]
    if where in ("main", "primary", "first") or where == "over" and at != main:
        return all_[main]
    if where == "second" and at == main:
        away = [i for i in away if i != main]
    if where == "second" and at != main and len(all_) == 2:
        return all_[at]
    if where in ("left", "right"):
        side = [i for i in away if (i < at) == (where == "left")]
        if not side:                                # already as far that way as it goes
            return all_[0 if where == "left" else -1]
        return all_[max(side) if where == "left" else min(side)]
    return all_[away[0]]


def shift(window_id, where):
    """Put a window on another monitor. It keeps being full size if it was, and the keyboard stays where it is."""
    h, to = w.HWND(window_id), pick_screen(screens(), screen_of(window_id), where)
    if screen_of(window_id) == to[0] and not u.IsIconic(h):
        return
    full, r, area = bool(u.IsZoomed(h)), w.RECT(), to[2]
    if full or u.IsIconic(h):
        u.ShowWindow(h, 4)                          # to its normal size, without making it the active one
    rect = lambda: (u.GetWindowRect(h, native.c.byref(r)), (r.right - r.left, r.bottom - r.top))[1]
    wide, high = rect()
    u.SetWindowPos(h, None, area.left + 40, area.top + 40, 0, 0, 0x11)          # there first: with another scaling it may change its own size
    time.sleep(.05)
    wide, high = (min(a, b) for a, b in zip(rect(), (area.right - area.left, area.bottom - area.top)))
    u.SetWindowPos(h, None, (area.left + area.right - wide) // 2, (area.top + area.bottom - high) // 2, wide, high, 0x10)
    if full:
        u.ShowWindowAsync(h, 3)
    end = time.time() + 1.5
    while time.time() < end:
        if screen_of(window_id) == to[0] and bool(u.IsZoomed(h)) == full:
            return
        time.sleep(.03)
    raise Trouble("the window did not move")


class Notes:
    """Short facts, one per line, in a plain file the user can read and edit."""

    def __init__(self, path):
        self.path = Path(path)

    def all(self):
        try:
            return [self.note(x) for x in self.path.read_text("utf-8").splitlines() if self.note(x)]
        except (OSError, ValueError):
            return []

    note = staticmethod(lambda line: line[2:].strip() if line.startswith("- ") else "")

    def lines(self):
        """All of the file, before it is written again. He writes in it too, so what cannot be read is not written over, and lines that are no notes stay."""
        try:
            return self.path.read_text("utf-8").splitlines()
        except FileNotFoundError:
            return []
        except (OSError, ValueError):
            raise Trouble("I cannot read the file with my notes just now, so I left it as it is")

    def save(self, lines):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        new = self.path.with_suffix(".new")
        new.write_text("".join(x + "\n" for x in lines), "utf-8")
        new.replace(self.path)

    def add(self, note):
        note = re.sub(r"\s+", " ", str(note)).strip()[:400]
        if not note:
            raise Trouble("there was nothing to remember")
        old = self.lines()
        if note.casefold() not in [self.note(x).casefold() for x in old]:
            self.save(old + ["- " + note])

    def drop(self, note):
        """Forget one note, given word for word."""
        old = self.lines()
        left = [x for x in old if not self.note(x) or self.note(x).casefold() != str(note).strip().casefold()]
        if len(left) == len(old):
            raise Trouble(f"there is no note {str(note)[:80]!r}")
        self.save(left)


class Timers:
    """Timers and reminders. Kept in a file, so closing TerpPilot does not lose them; they ring while it is open."""

    def __init__(self, path, ring):
        self.path, self.ring, self.lock = Path(path), ring, threading.Lock()
        try:
            self.list = json.loads(self.path.read_text("utf-8"))
        except (OSError, ValueError):
            self.list = []
        threading.Thread(target=self.watch, daemon=True).start()

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        new = self.path.with_suffix(".new")         # whole or not at all
        new.write_text(json.dumps(self.list, ensure_ascii=False), "utf-8")
        new.replace(self.path)

    def add(self, seconds, what):
        seconds = float(seconds)
        if not 1 <= seconds <= 30 * 86400:
            raise Trouble("that is not a time I can set")
        with self.lock:
            self.list.append(dict(at=time.time() + seconds, what=str(what or "Timer")[:120]))
            self.save()

    def cancel(self, what):
        with self.lock:
            want = str(what).casefold().strip()
            hit = [t for t in self.list if want == t["what"].casefold()][-1:] or [t for t in self.list if want in t["what"].casefold()]
            if not hit and set(re.findall(r"[a-z]+", want)) <= {"the", "my", "that", "this", "it", "one", "last", "timer", "reminder", "alarm"}:
                hit = self.list                 # "cancel the timer" fits the only one there is, "cancel the pasta timer" does not
            if len(hit) != 1:
                raise Trouble("I could not tell which timer you mean" if self.list else "no timer is running")
            self.list.remove(hit[0])
            self.save()

    def describe(self):
        return [f"{t['what']} at {time.strftime('%I:%M %p', time.localtime(t['at'])).lstrip('0')}" for t in sorted(self.list, key=lambda t: t["at"])]

    def watch(self):
        while True:
            time.sleep(.25)
            with self.lock:
                due = [t for t in self.list if t["at"] <= time.time()]
                if due:
                    self.list = [t for t in self.list if t not in due]
                    try:
                        self.save()
                    except OSError:             # another program has the file open for a moment. Ringing matters more, and this thread has to live
                        pass
            for t in due:
                try:
                    self.ring(t["what"], time.time() - t["at"])
                except Exception:               # one that cannot be said must not silence the others
                    pass
