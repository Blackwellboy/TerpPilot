"""The PC itself: sound, whatever is playing, the window in front, timers, and what TerpPilot remembers.

Everything here is done and then read back by this program, so "done" is a fact and not a guess.
"""
import collections
import concurrent.futures
import contextlib
import ctypes
import json
import os
import queue
import re
import subprocess
import threading
import time
from pathlib import Path

import door
import monitors
import native
import stage
import when
import words
from native import u, w
from when import clock

MEDIA = {"play", "pause", "next", "previous"}
SOUND = {"volume", "louder", "quieter", "mute", "unmute"}
STILL = "it was so already"         # nothing to see then, so he has to hear it
FRAME = {"minimize": 6, "maximize": 3, "restore": 9}


class Trouble(Exception):
    pass


class Declined(Trouble):
    """He was asked and said no. That ends the request: the brain does not get to try the same thing again."""


class ReplyExpired(Declined):
    """This particular reply timed out before dispatch. Its approval cannot be reused."""


def patient(do, wait=1.0):
    """File Explorer or a virus scanner can have a file open for a moment, above all one that was written or moved just now. Then it is tried again."""
    end = time.monotonic() + wait
    while True:
        try:
            return do()
        except PermissionError:
            if time.monotonic() > end:
                raise
            time.sleep(.03)


GUARD = r"Microsoft\Windows Defender\Windows Defender Exploit Guard\Controlled Folder Access"


def guarding():
    """Is Controlled folder access on? Windows then lets only programs that it knows write into Documents, Pictures, the desktop and whatever else is on its list. What an administrator has set comes first."""
    import winreg
    for root in "SOFTWARE\\Policies\\", "SOFTWARE\\":
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root + GUARD) as key:
                return winreg.QueryValueEx(key, "EnableControlledFolderAccess")[0] == 1         # 2 only writes down what it would have stopped
        except OSError:
            pass
    return False


def barred(e, path):
    """What he is told when that is why nothing could be written to this path, or "". The path may be a short one, as TEMP often is, with ~1 in it. A program that it stops hears "access denied" or, just as often, "no such file", although the folder is there.
    TerpPilot stays outside then: it neither asks for an exception nor looks for a way round."""
    path, code = Path(os.path.realpath(path)), getattr(e, "winerror", None) or getattr(e, "errno", None)
    odd = code == 2 or code in (5, 13) and path.is_relative_to(os.path.realpath(Path.home())) and (not path.exists() or os.access(path, os.W_OK))        # elsewhere, or on a file that is only for reading, "denied" is nothing special
    return f"Windows' Controlled folder access keeps me from writing in {path.parent.name or path.parent}. Its list of folders is in Windows Security, Ransomware protection" if odd and path.parent.is_dir() and guarding() else ""


class Sent(Trouble):
    """The order reached the player, and nobody saw it work. So it is not given a second time, there or anywhere else: that might skip two."""
class Busy(Trouble):
    """A small file could not be read or written just now, because another program holds it or the disk is full. A moment later it may work."""


KEEPS = {}                      # small file -> its lock: two that write the same one at once share its .new, and one takes it away from under the other. Each has its own: a lesson saved on a drive that has to wake up must not hold up an alarm, which is written down before it rings


def keep(path, text, *, before_replace=None):
    """Writes a small file as a whole or not at all: the old one stays until the new one is complete."""
    with KEEPS.setdefault(os.path.normcase(path), threading.Lock()):
        new = path.with_name(path.name + ".new")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(new, "wb") if isinstance(text, bytes) else open(new, "w", encoding="utf-8", errors="replace") as f:         # a name on the screen can be cut off in the middle of an emoji. That half cannot be written, and must not cost all the rest
                f.write(text)
                f.flush()
                os.fsync(f.fileno())                # on the disk, and not only on its way there: else a power cut leaves the new name with nothing in it
            def commit():
                if before_replace:
                    before_replace()            # check again on each Windows sharing retry
                return new.replace(path)
            return patient(commit)
        except (OSError, Trouble) as e:
            with contextlib.suppress(OSError):
                new.unlink()                     # discard only the temporary copy
            if isinstance(e, Trouble):
                raise
            raise Busy("the disk is full" if e.errno == 28 or getattr(e, "winerror", 0) in (39, 112) else barred(e, path) or f"{path.name} cannot be written")


def bytes_of(path, tries=10):
    """What is in a small file, or None when there is none. One that another program holds is not an empty one: that is Trouble after some tries, and then nothing is written over it."""
    for left in range(tries - 1, -1, -1):
        try:
            return path.read_bytes()
        except FileNotFoundError:
            return None
        except OSError:                         # another program is looking at it, or puts a new one in its place
            if not left:
                raise Busy(f"{path.name} cannot be read right now")
            time.sleep(.03)


OLD = "mbcs"                    # how this Windows writes letters where a program does not use Unicode


def older(raw):
    """A text that is not UTF-8, and how it is written: as this Windows does it, like an old Notepad and Excel's CSV. Read as western Europe writes, one in Russian or Czech would be noise, and be saved as noise."""
    for code in (OLD, "cp1252"):
        with contextlib.suppress(UnicodeDecodeError, LookupError):
            return raw.decode(code), code
    return raw.decode("cp1252", "replace"), "cp1252"


def news(host, text, exact=False, of=None, still=None):
    """Says what he did not ask for just now. While others would hear it, meetings.py writes it instead and keeps it. exact: somebody else's words; "secret": and they may stand in no log. of: as in host.say."""
    kept = held(host, text, exact, of, still)
    if not kept and still and not still():       # hold() also returns nothing when the source went away
        return
    if kept == UNSURE:                          # nobody can say whether others would hear it
        host.push(t="note", text="Something came in that I do not read out, because I cannot tell whether you are in a call" if exact else text)
    elif not kept:
        host.quote(text) if exact else host.say(text, of=of) if of else host.say(text)


UNSURE = "unsure"


def held(host, text, exact=False, of=None, still=None):
    return door.ask(host, "meetings", "hold", text, exact, of, *[still] * bool(still), broke=UNSURE)


def others(host):
    """Whether others would hear it now if something is said."""
    return door.ask(host, "meetings", "others", broke=True)


def later(host, text, still):
    """Before work in the background asks him something: not into his call. It waits until he is done, or asks what came in."""
    item = held(host, text, still=still)
    while item and still() and door.ask(host, "meetings", "keeps", item):
        time.sleep(.5)


def preserve_damage(path, raw):
    """Keep the original under the name known to Privacy. Never reuse it for different bytes."""
    copy = path.with_name(f"{path.stem}.unreadable{path.suffix}")
    try:
        with copy.open("xb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
    except FileExistsError:
        pass                                    # the same damaged file may have been read on a previous start
    except OSError as e:
        raise Busy(f"I could not save {copy.name}. Check the file and restart before saving changes") from e

    def unchanged():
        if bytes_of(copy) != raw:
            raise Busy(f"Move {copy.name} to a safe place and restart before saving changes")
        if bytes_of(path) != raw:
            raise Busy(f"{path.name} changed during recovery. Restart to use the new file")
    unchanged()
    return unchanged


def aside(path):
    """A file that makes no sense is kept beside the new one, in case he wants to repair it."""
    try:
        return path.replace(path.with_name(f"{path.stem}.unreadable{path.suffix}"))
    except OSError:
        pass


# What PowerShell writes when a rule stops our script, whatever we ask for on the way in: only signed ones may run, none at all, or it may not call Windows. These names are the same in every language, and are looked for without spaces because long lines are broken anywhere
REFUSED = re.compile(rb"(?i)FullyQualifiedErrorId:UnauthorizedAccess(?!Exception)|ConstrainedLanguage")


class Player:
    """A warm helper that talks to Windows' own media controls, so it works for Spotify, YouTube and anything else that plays."""

    REST = 60                                   # seconds it is left alone after it gave no answer, by whoever only wants to know
    RULE = "a rule on this PC does not let PowerShell run my part for play, pause and next. Only whoever manages the PC can change that"
    GOOD = 30                                   # seconds an answer that came too late for one request is still good enough for the next

    def __init__(self):
        self.p, self.lock, self.lines = None, threading.Lock(), None
        self.silent, self.door, self.look = None, threading.Lock(), None         # when it last gave no answer; the look that is under way
        self.last = None                        # when it last told what is playing, and what that was

    def quiet(self):
        """Did Windows not answer a moment ago? Then it is no use to wait for it again."""
        return self.silent is not None and time.monotonic() - self.silent < self.REST

    def glance(self, wait=.4):
        """What is playing, for somebody who has better things to do than wait for it: nothing, if it is not there at once. The look goes on, and the next one is quick."""
        if self.quiet():
            return {}
        with self.door:
            if self.look is None or self.look.done():
                self.look = look = concurrent.futures.Future()

                def see():
                    try:
                        got = self.ask("now")
                        self.last = time.monotonic(), got
                        look.set_result(got)
                    except Exception as e:
                        look.set_exception(e)
                threading.Thread(target=see, daemon=True).start()
            look = self.look
        try:
            return dict(look.result(wait))
        except concurrent.futures.TimeoutError:  # not there yet. On a slow PC it never would be, but the last request's answer is
            last = self.last
            return dict(last[1]) if last and time.monotonic() - last[0] < self.GOOD else {}
        except Exception:                       # nothing is playing, or no answer at all
            return {}

    def ask(self, what, wait=5):
        with self.lock:
            if self.p is None or self.p.poll() is not None:
                exe = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
                try:
                    self.p = subprocess.Popen([str(exe), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                                               str(Path(__file__).with_name("player.ps1"))], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                              stderr=subprocess.PIPE, creationflags=0x08000000)
                except OSError as e:
                    self.silent = time.monotonic()
                    raise Trouble(self.RULE if getattr(e, "winerror", None) in stage.RULED else "Windows' media controls did not answer")
                self.lines = lines = queue.Queue()
                self.wrong = wrong = collections.deque(maxlen=60)

                def answers(out):
                    try:
                        for x in iter(out.readline, b""):
                            lines.put(x)
                    finally:
                        lines.put(None)          # the helper has ended

                def errors(err):
                    # Drain concurrently so a full pipe cannot stop the helper. Bound even a single long line.
                    wrong.extend(iter(lambda: err.readline(4096), b""))

                threading.Thread(target=answers, args=(self.p.stdout,), daemon=True).start()
                self.reads = threading.Thread(target=errors, args=(self.p.stderr,), daemon=True)
                self.reads.start()
                wait += 8
            try:
                self.p.stdin.write(what.encode() + b"\n")
                self.p.stdin.flush()
                r = json.loads(self.lines.get(timeout=wait))
            except (OSError, ValueError, TypeError, queue.Empty):
                p, self.p = self.p, None
                p.kill()                        # it can take a moment to be gone, and must not get the next order
                self.silent = time.monotonic()
                self.reads.join(2)
                message = b"".join(list(self.wrong))
                raise Trouble(self.RULE if REFUSED.search(b"".join(message.split())) else "Windows' media controls did not answer")
            if what != "forget":                # that one never gets as far as Windows
                self.silent = time.monotonic() if r.get("why") == "no answer" else None
        if not r.pop("ok"):
            raise (Sent if r.get("sent") else Trouble)(r.get("why") or "that did not work")
        return r

    def forget(self):
        """Something new plays: "play" is no longer for what "pause" stopped before that."""
        if self.p is not None and self.p.poll() is None:        # else there is nothing it remembers
            self.ask("forget")

    def close(self):
        if p := self.p:
            p.kill()


player = Player()


def playing():
    """What is playing: dict(title, by, playing), or nothing."""
    try:
        return {} if player.quiet() else player.ask("now")
    except Trouble:
        return {}


def media(act):
    """Gives what came of it. idle: it was so already, nothing was done."""
    return player.ask(act, 12)                  # the next song may have to load


def speaker():
    import page                                 # sets up COM for this thread the same way everywhere
    page.client()
    from comtypes import COMError
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    try:
        d = AudioUtilities.GetSpeakers()
    except COMError:
        d = None
    if d is None:                               # the headphones were the only one, and they are unplugged
        raise Trouble("this PC has nothing to play sound on right now")
    if hasattr(d, "EndpointVolume"):
        return d.EndpointVolume
    return d.Activate(IAudioEndpointVolume._iid_, 23, None).QueryInterface(IAudioEndpointVolume)


def volume():
    try:
        s = speaker()
        return round(100 * s.GetMasterVolumeLevelScalar()), bool(s.GetMute())
    except Exception:
        return None


def sound(act, to=None, by=None):
    s = speaker()
    if act in ("mute", "unmute"):
        s.SetMute(act == "mute", None)
        if bool(s.GetMute()) != (act == "mute"):
            raise Trouble("the sound did not change")
        return
    now = round(100 * s.GetMasterVolumeLevelScalar())
    want = now + (by or 10) if act == "louder" else now - (by or 10) if act == "quieter" else int(float(to))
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
            if boxes := native.popups(window_id):
                raise Trouble(f"it asks something first: {(native.message(boxes[0])[0] or native.title(boxes[0]))[:200]!r}")
            time.sleep(.05)
        raise Trouble("the window is still open; it may be asking something first")
    h = w.HWND(window_id)
    there = lambda: bool(u.IsIconic(h)) if act == "minimize" else bool(u.IsZoomed(h)) and not u.IsIconic(h) if act == "maximize" else not u.IsIconic(h) and not u.IsZoomed(h)
    if not u.IsWindow(h):                       # closed since he asked: that has no size, so it is not "already" anything
        raise Trouble("that window is closed")
    if there():
        return STILL
    u.ShowWindowAsync(h, FRAME[act])
    end = time.time() + 1.5
    while time.time() < end:
        if there():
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
    return sorted(found, key=lambda s: (s[1].left, s[1].top))


def edges(r):
    return r.left, r.top, r.right, r.bottom


def screen_at(box, all_=None):
    """The monitor that has the middle of this box, or most of it, or is nearest."""
    all_ = all_ or screens()
    return all_[monitors.on([edges(s[1]) for s in all_], box)]


def screen_of(window_id):
    u.MonitorFromWindow.restype = w.HMONITOR
    return u.MonitorFromWindow(w.HWND(window_id), 2)


def scale_of(screen):
    x, y = w.UINT(), w.UINT()
    native.c.windll.shcore.GetDpiForMonitor(w.HMONITOR(screen[0]), 0, native.c.byref(x), native.c.byref(y))
    return (x.value or 96) / 96


def frame_of(window_id):
    r = w.RECT()
    u.GetWindowRect(w.HWND(window_id), native.c.byref(r))
    return edges(r)


def covers(window_id):
    """Is this window on its whole screen, taskbar and all?"""
    now = next((s for s in screens() if s[0] == screen_of(window_id)), None)
    return bool(now) and frame_of(window_id) == edges(now[1])


def pick_screen(all_, now, where):
    """Which monitor he means. "Over" is to the main one, or away from it if the window is already there."""
    if len(all_) < 2:
        if monitors.word(where) in ("main", "first", "here"):
            return all_[0]
        raise Trouble("there is only one screen")
    main = next((i for i, s in enumerate(all_) if s[3]), 0)
    try:
        return all_[monitors.which([edges(s[1]) for s in all_], main, next((i for i, s in enumerate(all_) if s[0] == now), main), where)]
    except ValueError as e:
        raise Trouble(str(e))


SHIFTED = {}            # window: (where it went, where it was, the monitor it was on)


def shift(window_id, where):
    """Put a window on another monitor: in the same half or corner if it was in one, full size if it was that. Back again, untouched meanwhile, it is exactly where it was.
    The keyboard stays where it is."""
    import system                               # here, because it needs this file
    h, all_ = w.HWND(window_id), screens()
    old = next((s for s in all_ if s[0] == screen_of(window_id)), None) or screen_at(frame_of(window_id), all_)
    to = pick_screen(all_, old[0], where)
    if old[0] == to[0] and not u.IsIconic(h):
        return STILL
    full, whole = bool(u.IsZoomed(h)), covers(window_id) and not u.IsZoomed(h)
    if full or u.IsIconic(h):
        u.ShowWindowAsync(h, 4)                 # to its normal size, without making it the active one
        system.until(lambda: not u.IsZoomed(h) and not u.IsIconic(h), .6)
    if old[0] != to[0]:
        k, fixed = scale_of(to) / scale_of(old), not u.GetWindowLongW(h, -16) & 0x40000        # no edge to pull: its size is its own
        try:
            was, (went, back, home) = tuple(system.rect(window_id, True)), SHIFTED.pop(window_id, (None, None, None))
            system.put(window_id, edges(to[1]) if whole else back if went == was and home == edges(to[2]) else monitors.land(was, edges(old[2]), edges(to[2]), k, fixed), to)
            if not whole:
                SHIFTED[window_id] = tuple(system.rect(window_id, True)), was, edges(old[2])
        except Trouble:
            if screen_of(window_id) != to[0]:
                full and u.ShowWindowAsync(h, 3)
                raise
    if full:
        u.ShowWindowAsync(h, 3)
    if not system.until(lambda: screen_of(window_id) == to[0] and bool(u.IsZoomed(h)) == full, 1.5, .03):
        raise Trouble("the window did not move")


class Notes:
    """Short facts, one per line, in a plain file the user can read and edit."""

    def __init__(self, path):
        self.path, self.new = Path(path), {}        # new: what was noted since the start, and when, for "forget the last ten minutes"
        self.first_read = True

    def lines(self, sure=False):
        """The file as it is. sure: it is about to be written over, so "it cannot be read just now" must not look like "there is nothing in it"."""
        try:
            tries = 10 if sure or self.first_read else 1
            self.first_read = False             # retry at startup, but do not stall every background lookup
            raw = bytes_of(self.path, tries) or b""
        except Trouble:
            if sure:
                raise
            return []
        return self.decode(raw)

    @staticmethod
    def decode(raw):
        try:                                    # he may write in it himself: with any editor, and without the dash
            return raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig").splitlines()         # the first is what PowerShell's > and an old Notepad's "Unicode" write
        except UnicodeDecodeError:
            return older(raw)[0].splitlines()

    @staticmethod
    def note(line):
        """What stands on a line, or "" for a heading and an empty one."""
        x = "" if line.startswith("# ") else re.sub(r"^\s*[-*]\s+", "", line).strip()
        return "" if x == "-" else x

    def all(self, sure=False):
        return [x for x in map(self.note, self.lines(sure)) if x]

    def fit(self, room=1500, text=""):
        """As many as there is room for, in letters, so that a long memory never makes a request slower: first what the text is about, then the newest."""
        notes, want, out, whole = self.all(), words.about(text), [], room
        for n, note in sorted(enumerate(notes), key=lambda x: (len(want & words.about(x[1])) if want else 0, x[0]), reverse=True):
            if len(note) + 3 > whole:           # a whole page that he put on one line himself would keep out every other one too
                continue
            room -= len(note) + 3
            if room < 0:
                break
            out.append(n)
        return [notes[n] for n in sorted(out)]

    def save(self, notes, bare=False, *, expected=None):
        """bare: only these, and nothing else that he wrote in the file."""
        import privacy                          # here, because it needs this file
        before = bytes_of(self.path)
        lines = self.decode(before or b"")
        old = [x for x in map(self.note, lines) if x]
        if expected is not None and expected != old:
            raise Trouble("the notes changed in the meantime, so I left them alone")
        fresh = [n for n in notes if n not in old]
        if any(map(privacy.secret, fresh)):
            raise Trouble("that looks like a password, a key or a card number, and I never keep those")
        left, out = list(notes), []
        for line in () if bare else lines:      # his headings, empty lines and own way of writing stay as they are, also when the last note goes
            if not (x := self.note(line)):
                out.append(line)
            elif left and (left[0] == x or left[0] not in old):
                n = left.pop(0)
                out.append(line if n == x else f"- {n}")
        self.replace("".join(f"{x}\n" for x in out + [f"- {n}" for n in left]), before)
        self.new = {**{n: at for n, at in self.new.items() if n in notes}, **dict.fromkeys(fresh, time.time())}

    def replace(self, text, before):
        """Check the original again on each sharing retry, including a whole-file undo."""
        def unchanged():
            if bytes_of(self.path) != before:
                raise Trouble("the notes changed in the meantime, so I left them alone")
        keep(self.path, text, before_replace=unchanged)

    def add(self, note):
        note = re.sub(r"\s+", " ", str(note)).strip()[:400]
        if not note:
            raise Trouble("there was nothing to remember")
        old = self.all(True)
        new = note.casefold() not in [n.casefold() for n in old]
        if new:
            self.save(old + [note], expected=old)
        return note if new else None

    def drop(self, note):
        """Forget one note, given word for word."""
        old = self.all(True)
        left = [n for n in old if n.casefold() != str(note).strip().casefold()]
        if len(left) == len(old):
            raise Trouble(f"there is no note {str(note)[:80]!r}")
        self.save(left, expected=old)
        return next(n for n in old if n not in left)


k = ctypes.WinDLL("kernel32", use_last_error=True)
for f, args, out in ((k.CreateWaitableTimerW, [ctypes.c_void_p, w.BOOL, w.LPCWSTR], w.HANDLE), (k.CreateEventW, [ctypes.c_void_p, w.BOOL, w.BOOL, w.LPCWSTR], w.HANDLE), (k.SetEvent, [w.HANDLE], w.BOOL),
                     (k.SetWaitableTimer, [w.HANDLE, ctypes.POINTER(ctypes.c_int64), w.LONG, ctypes.c_void_p, ctypes.c_void_p, w.BOOL], w.BOOL), (k.CancelWaitableTimer, [w.HANDLE], w.BOOL),
                     (k.WaitForMultipleObjects, [w.DWORD, ctypes.POINTER(w.HANDLE), w.BOOL, w.DWORD], w.DWORD), (k.CloseHandle, [w.HANDLE], w.BOOL)):
    f.argtypes, f.restype = args, out


class Alarm:
    """A moment on the clock that Windows wakes us at. Waiting for it costs nothing, and it also holds when the PC slept meanwhile or its clock was set."""

    def __init__(self, wake=False):
        self.handle, self.wake = k.CreateWaitableTimerW(None, False, None), wake        # wake: also out of sleep, where Windows' power settings allow it

    def set(self, at=None):
        k.SetWaitableTimer(self.handle, ctypes.byref(ctypes.c_int64(int((at + 11644473600) * 10 ** 7))), 0, None, None, self.wake) if at else k.CancelWaitableTimer(self.handle)

    def close(self):
        k.CloseHandle(self.handle)


def lasting(seconds):
    """Roughly, as one says it: "50 seconds", "7 minutes", "1 hour 20 minutes"."""
    m = round(seconds / 60)
    some = lambda n, one: f"{n} {one}{'s' * (n != 1)}"
    return some(max(1, round(seconds)), "second") if seconds < 90 else some(m, "minute") if m < 90 else some(round(m / 1440), "day") if m >= 2880 else some(m // 60, "hour") + (" " + some(m % 60, "minute") if m % 60 else "")


# What a timer is called by that has no name, also in the other languages he can speak, and "the 10 minute timer".
ANY_TIMER = set("timer timers reminder reminders alarm alarms the my a to that this it one last next only first all der die den mein el la mi le mon o meu il mio wecker erinnerung alarma temporizador recordatorio réveil minuteur rappel despertador lembrete sveglia promemoria".split())
A_LENGTH = re.compile(r"(?<![^\W\d])(?:secs?|seconds?|sekunden?|segundos?|secondes?|second[io]|mins?|minut\w*|hours?|hrs?|stunden?|horas?|heures?|or[ae])\b", re.I)


def check_reminders(order, rows):
    """A planner may name an ordinary timer, or the last one left may be a timer.
    Check the actual selection before asking or removing any of it."""
    text = " ".join(words.clean(str(order or "").partition(" user: ")[0]))
    if re.search(r"(?:^|\b(?:delete|cancel|drop|stop|remove|end|turn off) )(?:(?:all(?: of)?|every) )?(?:(?:the|my) )?reminders?(?: please)?$", text):
        if any(not (t.get("kind") == "reminder" or not t.get("kind") and t["what"].startswith("to ")) for t in rows):
            raise Trouble("That is not a reminder. I left it alone.")


class Timers:
    """Timers and reminders. Kept in a file, so closing this program does not lose them. While it is closed Windows rings instead, see bell.py."""
    AFTER = 5       # seconds Windows waits longer than we do: it only rings if nobody took the timer off its list by then
    LONG = 600      # seconds something rings aloud, and an alarm keeps the PC awake for it

    def __init__(self, path, ring, bell=None, waits=False):
        self.path, self.ring, self.bell, self.lock, self.up = Path(path), ring, bell, threading.RLock(), time.time()
        self.list, self.closed, self.changed, self.trouble = [], False, lambda: None, None          # trouble: what he should know about the last change
        self.mentioned = {}                     # "add five seconds" can refer only to a timer just set, asked about or changed
        self.paused = []                        # these stand still, each with the seconds it has left. Not in the list, so nothing here and nothing at Windows rings for them
        self.listed = {}                        # by the name of a line: under which moments Windows has it, each with its day, see when.days_of
        self.waits, self.ringing = waits, []        # waits: what has rung stays in ringing, and in the file, until he answers it
        self.unread = False                     # another program held the file at the start: nothing goes over it then, and Windows rings for what is in it
        self.missing, self.recovering = "", None
        damaged = False
        try:
            raw, rows, damaged = bytes_of(self.path, 30), [], False
            kept = [] if raw is None else json.loads(raw.decode("utf-8"))
            if not isinstance(kept, list):
                raise ValueError("not a list of timers")
            for t in kept:
                try:
                    row = when.sound(t)
                    rows.append(row)
                    if t.get("listed") and "rang" not in row and "left" not in row:
                        self.listed[self.name(row)] = when.listing(t["listed"])        # bad metadata must not discard this alarm or shift the next one's dates
                except (OSError, ValueError, TypeError, LookupError, AttributeError, OverflowError, StopIteration):
                    damaged = True              # the other reminders still have to ring
            self.paused = [t for t in rows if "left" in t]
            self.list = self.at_home([t for t in rows if "rang" not in t and "left" not in t])       # he may have travelled while this program was closed
            self.ringing = [t for t in rows if "rang" in t] if waits else []
            if damaged:
                if len(rows) < len(kept):       # else each of them still rings
                    self.missing = "Some of your timers and reminders could not be read and will not ring"
        except Trouble:
            self.unread = True
            self.missing = "Another program holds the file with your timers and reminders, so I do not know them until you start me again"
        except (ValueError, RecursionError):
            damaged = True
            self.missing = "Your timers and reminders could not be read, so I start without them"
        if damaged:
            try:
                self.recovering = preserve_damage(self.path, raw)
                if self.missing:
                    self.missing += f". The file as it was is kept as {self.path.stem}.unreadable{self.path.suffix}"
            except Trouble as e:
                self.unread = True
                self.missing = ". ".join(filter(None, (self.missing, str(e))))
        self._saved = tuple(self.list)         # a timer that only runs in memory can be cancelled even while writes fail
        self.poke, self.alarm, self.waker = k.CreateEventW(None, False, False, None), Alarm(), Alarm(True) if bell else None
        self.thread = threading.Thread(target=self.watch, daemon=True, name="timers")
        if not waits:                           # else whoever waits for answers starts it
            self.thread.start()

    all = property(lambda self: self.list + self.paused)

    def write(self):
        if self.unread:
            raise Trouble(f"{self.path.name} could not be read when I started")
        rows = [dict(t, listed=self.listed[n]) if (n := self.name(t)) in self.listed else t for t in self.list] + self.paused + self.ringing
        text = json.dumps(rows, ensure_ascii=False)
        if self.recovering:
            keep(self.path, text, before_replace=self.recovering)
        else:
            keep(self.path, text)
        self.recovering = None
        self._saved = tuple(self.list)

    def save(self):
        """Gives what he should know, if anything: a timer runs and rings whether or not it can be written down."""
        try:
            self.write()
        except Trouble as e:
            return f"The timer runs, but {e}, so it is lost if I am closed before it rings."

    def put(self, new):
        """The new list."""
        with self.lock:
            new = self.apart(new, self.paused)
            more, self.list = len(new) > len(self.list), new
            said = self.save()
            self.trouble = said if more else None
        k.SetEvent(self.poke)
        self.changed()

    def swap(self, old, new):
        """Another line in the place of this one, or none, or one more: longer, shorter, paused or going on. Gives the new one, or None if the old one has rung or is gone.
        If it cannot be written down nothing changes: after a restart it would ring at its old time."""
        with self.lock:
            if old is not None and old not in self.all:
                return None
            rest = [t for t in self.all if t != old]
            if new:
                new, = self.apart([new], rest)
            self._commit(rest + ([new] if new else []))
        k.SetEvent(self.poke)
        self.changed()
        return new or old

    def _commit(self, rows):
        """While locked, persist a single edit or a whole selection together."""
        was = self.list, self.paused
        self.list, self.paused = [t for t in rows if "left" not in t], [t for t in rows if "left" in t]
        try:
            self.write()
        except Trouble as e:
            self.list, self.paused = was
            raise Trouble(f"{e}, so I changed nothing")

    def taken(self, old, new, wait=1.5):
        """Read back from Windows' own list: the old moment is gone from it, and the new one is there. True as well where there is no such list."""
        if not getattr(self.bell, "on", False):
            return True
        end, want = time.time() + wait, set() if "left" in new else {self.name(new)}
        while True:
            there = self.bell.list(None)
            if there is not None and self.name(old) not in there - want and want <= there or new not in self.all:      # not in all: it has just rung
                return True
            if time.time() > end:
                return False
            time.sleep(.02)

    @staticmethod
    def apart(rows, kept=()):
        """Two at the same minute are a thousandth of a second apart, because Windows' list and the panel tell them apart by their moment."""
        out, seen = [], {round(1000 * at) for t in kept for at in when.ahead(t)}
        for t in rows:
            while seen.intersection(moments := [round(1000 * at) for at in when.ahead(t)]):       # a daily and a Friday alarm may first meet days from now
                t = dict(t, at=t["at"] + .001)
            seen.update(moments)
            out.append(t)
        return out

    @staticmethod
    def bare(what):
        """Its name without a key or a card number in it, because it stands in a file and on Windows' own list. All else stays, word for word: it is all he hears when it rings."""
        import privacy                          # here, because it needs this file
        return privacy.sure(str(what))

    def mention(self, rows):
        until = time.monotonic() + 60
        self.mentioned = {self.name(t): until for t in rows if not t.get("kind") and not when.often(t)}

    def add(self, seconds, what, kind=None):
        seconds = float(seconds)
        if not 1 <= seconds <= 30 * 86400:
            raise Trouble("that is not a time I can set")
        new = self.again(dict(at=time.time() + seconds, long=round(seconds), what=self.bare(what or kind or "Timer")[:120].encode("utf-8", "ignore").decode(), **({"kind": kind} if kind else {})))
        self.mention([new])
        return new

    def set(self, step):
        """At a time on the clock, once or again and again, see when.py. The same one twice is still one."""
        try:
            new = when.row(dict(step, **{"for": self.bare(step["for"])}) if step.get("for") else step, time.time())
        except (ValueError, TypeError, OverflowError) as e:
            raise Trouble(str(e))
        with self.lock:
            return next((t for t in self.list if dict(t, at=int(t["at"])) == dict(new, at=int(new["at"]))), None) or self.again(new)

    def moved(self):
        """The PC is in another time zone: an alarm for seven rings at seven there, every day or once. "In an hour" stays in an hour."""
        with self.lock:
            new = self.at_home(self.list)
            if [t["at"] for t in new] != [t["at"] for t in self.list]:
                self.put(new)

    def at_home(self, rows):
        """These lines by the clock of the time zone the PC is in now. What Windows has them under stays known until watch has asked it what it rang for."""
        now, was = time.time(), [self.listed.get(self.name(t), []) for t in rows]
        out = self.apart([dict(t, at=when.here(t, now, old)) for t, old in zip(rows, was)], self.paused)
        self.listed = {self.name(new): old or [[t["at"], t["on"]]] for t, new, old in zip(rows, out, was) if old or t.get("on") and new["at"] != t["at"]}     # a new one: one line can have moved to where another was
        return out

    def answer(self, snooze=0):
        """He has heard it: what rang. snooze: in so many seconds it rings once more."""
        with self.lock:
            rang, self.ringing = self.ringing, []
            if rang:
                self.put(self.list + [dict(at=time.time() + snooze, what=t["what"], **({"kind": t["kind"]} if t.get("kind") else {})) for t in rang if snooze])
        return rang

    def again(self, t):
        """One more, or one that was taken off comes back, for its next time if that is over by now."""
        if "left" in t:
            return self.swap(None, t)
        if when.often(t) and t["at"] <= time.time():
            t = dict(t, at=when.following(t, time.time()))
        with self.lock:
            self.put(self.list + [t])
            return self.list[-1]

    def drop(self, t):
        """This very one, whatever it is called. False if it has rung already."""
        return bool(self.drop_many([t]))

    def drop_many(self, rows):
        """Only one save for the entire selection. Return the rows actually removed for undo."""
        def same(x, t):
            # A recurring timer may already have moved on, or the time zone may have changed.
            return x == t or (when.often(t) or t.get("on")) and dict(x, at=0) == dict(t, at=0)
        with self.lock:
            gone = []
            for t in rows:
                current = t if t in self.all else next((x for x in self.list if same(x, t)), None)
                if current is not None and current not in gone:
                    gone.append(current)
            if not gone:
                return []
            if not any("left" in t or any(same(x, t) for x in self._saved) for t in gone):
                self.put([x for x in self.list if x not in gone])
                return gone
            self._commit([x for x in self.all if x not in gone])
        k.SetEvent(self.poke)
        self.changed()
        return gone

    def set_for(self, name):
        """Those that were set for so long: "the 10 minute timer", "the 10 minute pasta timer"."""
        seconds, more = when.length(name) or (None, ())
        label = " ".join(x for x in more if x not in ANY_TIMER)
        return [t for t in self.all if seconds and t.get("long") == seconds and when.matches_name(t, label)]

    def cancel(self, what, sure=None, *, order=""):
        """sure: asks him first, for one that comes back, and for the only one left when he named another."""
        with self.lock:
            rows = self.all
            text = str(what).casefold().strip()
            partial = [t for t in rows if text in t["what"].casefold() and words.same_numbers(text, t["what"])]
            if (number := when.timer_number(rows, text)):
                hit = [t for t in rows if not t.get("kind") and t["what"] == number]
                if len(hit) != 1:
                    raise Trouble("I could not tell which timer you mean")
            else:
                hit = [t for t in rows if text == t["what"].casefold() and text not in ANY_TIMER] or [t for t in partial if re.search(rf"(?<!\w){re.escape(text)}", t["what"].casefold())] or [t for t in rows if when.called(t, " ".join(words.clean(text)))]
            named = set() if hit else set(words.clean(text)) - ANY_TIMER
            hit = hit or partial or (rows if len(rows) == 1 and ("alarm" not in text or rows[0].get("kind") == "alarm") else [])
            if len(hit) != 1 and len(long := [t for t in self.set_for(text) if t.get("kind") != "alarm" or "timer" not in text]) == 1:
                hit, named = long, set()
            if len(hit) != 1:
                raise Trouble("I could not tell which timer you mean" if rows else "no timer is running")
        check_reminders(order, hit)
        check_reminders(what, hit)
        label = hit[0]["what"]
        other = named and (not named & set(words.clean(label)) or not words.same_numbers(" ".join(words.numbers(text)), " ".join(words.numbers(label)))) and not (label in ("Timer", "Reminder") and A_LENGTH.search(text))
        if (when.often(hit[0]) or other) and (sure is None or not sure(hit[0])):
            raise Trouble("he wants to keep it")
        if not self.drop(hit[0]):
            raise Trouble("it has rung already")
        return hit[0]

    def describe(self):
        return [f"{t['what']} at {clock(t['at'])}, in {lasting(t['at'] - time.time())}" + self.often(t) for t in sorted(self.list, key=lambda t: t["at"])] + [f"{t['what']} paused, with {lasting(t['left'])} left" for t in self.paused]

    @staticmethod
    def often(t):
        return ", " + when.often(t) if when.often(t) else ""

    def said(self, some=None):
        """How long is left, for the ear."""
        rows = sorted(self.all if some is None else some, key=lambda t: ("left" in t, t["at"]))
        self.mention(rows)
        name = lambda t: f"The reminder {t['what']}" if t["what"].startswith("to ") else f"The {t['what'].lower()}" if t["what"] in ("Timer", "Alarm", "Reminder") else t["what"][:1].upper() + t["what"][1:]
        return ". ".join(f"{name(t)} is paused, with {lasting(t['left'])} left" if "left" in t else f"{name(t)} rings in {lasting(t['at'] - time.time())}, at {clock(t['at'])}" + self.often(t) for t in rows) + "." if rows else "No timer is running."

    @staticmethod
    def name(t):
        """What it is called on Windows' list. 16 letters is the most an older Windows takes."""
        return f"{round(1000 * t['at'])}"[-16:]

    def names(self, t, last):
        """What it is called there for the time it was due last, by the clock he had when Windows got it. Under the present moment Windows can have had another line."""
        day, had = t.get("on") or time.strftime("%Y-%m-%d", time.localtime(last)), self.listed.get(self.name(t), [])
        return {self.name(dict(at=x)) for x in [x for x, _ in had if abs(x - last) < .0005] or [x for x, d in had if d == day] or [last]}

    def watch(self):
        due, tries = list(self.ringing), 0      # these rang, and nobody answered before this program was closed. tries: how often Windows did not take the list
        left, ahead = list(self.list), lambda rows: {self.name(dict(at=at)): (at + self.AFTER, "Time " + t["what"] if t["what"].startswith("to ") else t["what"][:1].upper() + t["what"][1:],
                              clock(at, False) if t.get("kind") else f"Time's up. It was set for {clock(at, False)}.", "alarm" if t.get("kind") == "alarm" else True) for t in rows for at in when.ahead(t)}
        while not self.closed:
            now = time.time()
            with self.lock:
                new = [(t, *when.catch_up(t, now)) for t in self.list if t["at"] <= now]
                if new:
                    shown = self.bell.shown() if self.bell and any(now - last > self.AFTER for _, last, _ in new) else ()
                    rung = [dict(t, at=last, rang=now) for t, last, _ in new if not self.names(t, last) & set(shown)]        # otherwise Windows rang, while this program was closed or the PC asleep
                    self.list = self.apart([t for t in self.list if t["at"] > now] + [dict(t, at=next_) for t, _, next_ in new if next_], self.paused)
                    if self.waits:
                        same = lambda t: (t["what"], t.get("days"), t.get("every"), t.get("clock"))
                        self.ringing = [t for t in self.ringing if not when.often(t) or same(t) not in map(same, rung)] + rung
                    due += rung
                listed = {self.name(t): when.days_of(t) if when.settled(t) else self.listed.get(self.name(t), []) for t in self.list if t.get("days")}
                if new or listed != self.listed:
                    self.listed = listed
                    self.save()                 # first, so that a crash can never make it ring twice
                left, loud = list(self.list), [t["rang"] + self.LONG for t in self.ringing if t.get("kind") == "alarm" and now - t["rang"] < self.LONG]
            for t in due:
                if self.waits and t not in self.ringing:       # he answered both while the first one rang
                    continue
                try:
                    self.ring(t["what"], now - t["at"], *[t][:self.waits])
                except Exception:               # the timers after this one still have to ring
                    pass
            due = []
            if self.bell:
                took = self.unread or self.bell.keep(ahead(left))
                self.waker.set(min([t["at"] for t in left if t.get("kind") == "alarm"], default=None))
                k.SetThreadExecutionState(0x80000003 if loud else 0x80000000)       # the PC and its screen stay on while an alarm rings
            if new:
                self.changed()
            self.alarm.set(min([t["at"] for t in left] + loud, default=None))
            tries = 0 if not self.bell or took else tries + 1            # Windows can be too busy for it. Left like that, it would ring for a timer that he has called off
            k.WaitForMultipleObjects(2, (w.HANDLE * 2)(self.poke, self.alarm.handle), False, 1000 if 0 < tries < 20 and getattr(self.bell, "on", False) else 0xFFFFFFFF)
        if self.bell and not self.unread and self.list != left:         # paused or called off in the very moment of closing: else Windows rings for it all the same
            self.bell.keep(ahead(self.list))

    def close(self):
        self.closed = True
        k.SetEvent(self.poke)
        if self.thread.is_alive():
            self.thread.join(2)
