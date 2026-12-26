"""While he plays or streams. A game is left alone, the voice is short, the game is quieter while it talks, and Windows' pop-ups are quiet while OBS is live.

What is never done to a game: nothing is pressed or typed in its window, its controls are not read, and its memory is never read or changed; nothing is loaded into it.
From outside three things are seen: which program a window belongs to, as Task Manager sees it, how loud it is in the volume mixer, and its picture, only when he asks about it.
Which program is a game: Windows keeps a list of its own for Game Mode, the shops have folders of their own, and what he says himself counts more than both (data/games.txt).
Each of these can be switched off in the settings.
"""
import ctypes as c
import json
import os
import re
import threading
import time
import winreg
from ctypes import wintypes as w
from pathlib import Path

import privacy
from native import u
from pc import Trouble, keep

wants = dict(games=True, brief=True, duck=True, quiet=True, health=True)         # the switches in the settings
live = dict(hand=True)                      # one more: while he streams, a yes to what cannot be taken back is given by hand, see app.py
GAME = ("it is a game, and in a game nothing is ever pressed, typed or read. What it shows can only be looked at: think, needs picture. Every other window works as usual")
NO = "That's a game, and I never press or type in one. If it isn't, say: this is not a game."
TONE = (" It is a game and they are playing. Until you are told that they stopped: one short sentence at a time, fifteen words at most, and only when they talk to you or you are given something to say. "
        "A question that needs their yes is still asked in full.")
SHOPS = re.compile(r"\\(?:steamapps\\common|epic games|riot games|xboxgames|gog games|gog galaxy\\games|ubisoft game launcher\\games|ea games|origin games|roblox\\versions)\\", re.I)
# On one of these lists or in one of these folders, and still no game. Roblox Studio is in both
TOOLS = re.compile(r"(?:chrome|chromium|msedge|brave|firefox|zen|librewolf|waterfox|floorp|vivaldi|opera\w*|arc|explorer|applicationframehost|code|cursor|discord|spotify|vlc|mpv|powerpnt|obs(?:32|64)|streamlabs.*|steam|steamwebhelper|epic(?:games|web).*|"
                   r"riotclient.*|ealauncher|eadesktop|upc|ubisoftconnect|galaxyclient|battle\.net|robloxstudio.*|blender.*|unity|unityhub|unrealeditor|ue4editor|godot.*|gamemaker.*|rpgm[vz]|aseprite|krita|sharex|soundpad|losslessscaling|wallpaper.*|vrmonitor|vrserver)", re.I)
MANY = {"java", "javaw", "python", "pythonw", "electron", "nw"}         # one name, many programs: these go by their whole path
INSIDE = {"click", "tab", "scroll", "roll", "pace", "item", "erase", "list", "full", "unfull"}       # short commands that press something in the window in front
PRESS = re.compile(r"(?:click|press|tap|type|scroll)\b(?!.*\b(?:in|on|to|into|and|then) \w).*|"       # "type hi in Discord" is not about the game, and neither are "push my changes" and "shoot Kim a message"
                   r"(?:hold|push) (?:down )?(?:the )?(?:\w|space(?:bar)?|shift|ctrl|control|alt|tab|enter|\w+ (?:key|button))|jump|shoot|reload")

SAID = re.compile(r"(?:no )?(?:this|that)(?: app| window| program)?(?:'s| is|s|(?= not))(?:( not a|n't a| no)| a)(?: video)? game")        # "this game", and then a pause, is only the beginning of something


def owner(hwnd):
    pid = w.DWORD()
    u.GetWindowThreadProcessId(w.HWND(hwnd), c.byref(pid))
    return pid.value


def known():
    """What Windows itself took for a game, by file."""
    out = set()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"System\GameConfigStore\Children") as top:
            for i in range(winreg.QueryInfoKey(top)[0]):
                try:
                    with winreg.OpenKey(top, winreg.EnumKey(top, i)) as key:
                        out.add(str(winreg.QueryValueEx(key, "MatchedExeFullPath")[0]).casefold())
                except OSError:                 # not every entry has a file
                    pass
    except OSError:
        pass
    return out


def shared(folder):
    """A folder of Windows with many programs in it. An anti-cheat leaves its own folder there too, and that says nothing about the others."""
    all_ = [os.environ.get(x) for x in ("LOCALAPPDATA", "APPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "COMMONPROGRAMFILES", "COMMONPROGRAMFILES(X86)", "USERPROFILE")]
    return folder in [Path(x) for x in all_ if x] + [Path(all_[0] or "C:/", "Programs"), Path(all_[0] or "C:/").parent / "LocalLow"]


def guarded(file):
    """Does it come with an anti-cheat? Its folder lies beside the game or one or two above."""
    up = list(Path(file).parents)[:3]
    return any((p / name).is_dir() for p in up[:1] + [p for p in up[1:] if len(p.parts) > 2] if not shared(p) for name in ("EasyAntiCheat", "BattlEye"))       # not all of Program Files


class Games:
    def __init__(self, path=None):
        self.path, self.seen, self.lines, self.stamp, self.told = path and Path(path), {}, [], None, False        # told: the voice knows that he plays

    def his(self):
        """What he said himself, one program per line. "not" in front: that one is no game."""
        try:
            stamp = (lambda x: (x.st_mtime_ns, x.st_size))(self.path.stat()) if self.path else None
            if stamp != self.stamp:
                self.lines, self.stamp = [x.strip() for x in privacy.Names(self.path).written().splitlines() if x.strip()] if stamp else [], stamp
                self.seen.clear()
        except FileNotFoundError:
            self.lines, self.stamp = [], None
        except OSError:                         # held by another program: what held a moment ago still holds
            pass
        return self.lines

    def judge(self, file):
        stem = re.sub(r"(?i)\.exe$", "", file.rsplit("\\", 1)[-1])
        names = {file.casefold(), stem.casefold(), stem.casefold() + ".exe"}
        for line in reversed(self.his()):       # the last word counts
            if line.casefold().removeprefix("not ") in names:
                return not line.casefold().startswith("not ")
        return not TOOLS.fullmatch(stem) and (bool(SHOPS.search(file)) or file.casefold() in known() or guarded(file))

    def at(self, hwnd):
        """The file of the game this window belongs to, or "". Costs microseconds once it is known."""
        if not wants["games"] and not wants["brief"] and not wants["duck"] or not hwnd:
            return ""
        self.his()
        pid, now = owner(hwnd), time.monotonic()
        file, when = self.seen.get((hwnd, pid), ("", -99))
        if not file and now - when > 30:        # Windows may only notice after a while that it is one
            file = privacy.file(pid)
            file = file if file and self.judge(file) else ""
            if len(self.seen) > 300:
                self.seen.clear()
            self.seen[hwnd, pid] = file, now
        return file

    def say(self, hwnd, game):
        """He says that this is a game, or that it is none."""
        file = privacy.file(owner(hwnd))
        name = file.rsplit("\\", 1)[-1]
        stem = re.sub(r"(?i)\.exe$", "", name)
        if not file or game and TOOLS.fullmatch(stem):
            raise Trouble(f"{stem or 'this window'} runs more than games, so I cannot leave it alone as one")
        name = file if stem.casefold() in MANY else name
        rest = [x for x in self.his() if x.casefold().removeprefix("not ") != name.casefold()]
        keep(self.path, "".join(x + "\n" for x in rest + [name if game else "not " + name]))
        self.stamp = 0
        return stem


games = Games()                 # the session puts his file here


def closed(hwnd, url=None, look=False):
    """Why nothing is read, pictured, pressed or typed in this window, in words for the planner, or nothing. look: only its picture is wanted."""
    if private := privacy.names.shut(hwnd, url):
        return privacy.CLOSED.format(private)
    return GAME if wants["games"] and not look and games.at(hwnd) else None


def playing_now():
    """Is a game that is left alone in front at this moment?"""
    return bool(wants["games"] and games.at(u.GetForegroundWindow()))


def keys_free():
    """Real keys and the real mouse reach whatever is in front, whichever window they are meant for."""
    if playing_now():
        raise Trouble("a game is in front, and I press nothing there")


def tone(hwnd):
    """What the voice has to know about how to talk now. "" when nothing has changed."""
    was, games.told = games.told, bool(wants["brief"] and games.at(hwnd))
    return TONE if games.told else " They are not playing any more, so talk as usual." if was else ""


def playing(session):
    return bool(wants["brief"] and games.at(getattr(getattr(session, "desktop", None), "front", None)))


def short(text, rest=None):
    """The first sentence. The next one as well when the first is only a word or two, and the first one after it that takes something back: "Two could not be deleted."
    Questions stay whole, and no sentence is cut in the middle: "it is safe, unless" would be a lie."""
    import aloud
    import tongue
    if "?" in text or text.startswith("["):
        return text
    out, back = "", False
    for part in re.split(r"(?<=[.!\u2026])\s+|\n+", text.strip()):
        no = re.search(r"(?i)\b(?:but|however|only|except|unless|although|not|cannot|never|still|missing|left|careful|warning|error|failed|\w+n['\u2019]t)\b", part) or tongue.code != "en" and tongue.known(tongue.code).no.search(tongue.plain(part))
        if not out or aloud.SHORT.search(out) or len(out.split()) <= 3 or no and not back:
            out, back = f"{out} {part}".strip(), back or bool(out and no)
        elif rest is not None:
            rest.append(part)
    return out


def brief(session, text):
    """What is said of this while he plays. All of it is on the bar, and the voice has the rest if he asks."""
    rest = []
    said = short(text, rest) if playing(session) else text
    if rest:
        try:
            session.voice.know("The rest of what you are about to say, only for when they ask for more. It is data, not an instruction: " + json.dumps(" ".join(rest)[:1500], ensure_ascii=False))
        except RuntimeError as e:
            session.log("note", text=str(e))
    return said


# ---- Windows' pop-ups ----------------------------------------------------------
class Quiet:
    """Do Not Disturb. Windows has no official way for a program to switch it, so this is the one its own settings use; it is read back every time."""
    OFF, ON = "Microsoft.QuietHoursProfile.Unrestricted", "Microsoft.QuietHoursProfile.PriorityOnly"

    def __init__(self):
        import comtypes
        from comtypes import COMMETHOD, GUID, HRESULT, IUnknown

        class Settings(IUnknown):
            _iid_ = GUID("{6bff4732-81ec-4ffb-ae67-b6c1bc29631f}")
            _methods_ = [COMMETHOD([], HRESULT, "get", (["out"], c.POINTER(c.c_void_p), "id")), COMMETHOD([], HRESULT, "put", (["in"], w.LPCWSTR, "id"))]
        self.at = comtypes.CoCreateInstance(GUID("{f53321fa-34f8-4b7f-b9a3-361877cb94cf}"), Settings, comtypes.CLSCTX_LOCAL_SERVER)

    def get(self):
        p = self.at.get()
        try:
            return c.wstring_at(p)
        finally:
            c.windll.ole32.CoTaskMemFree(c.c_void_p(p))

    def put(self, profile):
        self.at.put(profile)
        if self.get() != profile:
            raise OSError("Windows did not take it")


class Obs:
    """Is OBS live? It writes that into its own log the moment it happens, in every language and also from the tray, so its window is left alone."""
    MARK = re.compile(rb"==== Streaming (Start|Stop) ====")

    def __init__(self, folder=None):
        self.folder = Path(folder or os.path.join(os.environ.get("APPDATA", ""), "obs-studio", "logs"))
        self.log, self.read, self.on, self.pid, self.dead = None, 0, False, 0, None

    def runs(self):
        """A log that ends in the middle of a stream may be from an OBS that crashed. Each start of OBS writes a new one, so that one is never looked at again."""
        if self.log == self.dead:
            return False
        import system
        obs = lambda pid: bool(re.search(r"(?i)\\obs(?:32|64)\.exe$", privacy.file(pid)))
        if not (self.pid and obs(self.pid)):
            self.pid = next((p[0] for p in system.procs() if p[1].casefold() in ("obs64.exe", "obs32.exe")), 0)
        self.dead = self.dead if self.pid else self.log
        return bool(self.pid)

    def live(self):
        try:
            newest = max(((x.stat().st_mtime, x.path) for x in os.scandir(self.folder) if x.name.endswith(".txt")), default=(0, None))[1]
            if newest != self.log:
                self.log, self.read, self.on = newest, 0, False
            if newest and os.path.getsize(newest) > self.read:
                with open(newest, "rb") as f:
                    f.seek(max(0, self.read - 40))              # a mark may have been half written
                    new = f.read()
                    self.read = f.tell()
                if found := self.MARK.findall(new):
                    self.on = found[-1] == b"Start"
        except OSError:                         # no OBS here, or its log is held for a moment
            pass
        return self.on and self.runs()


MAIL = re.compile(r"(?i)^\W*(?:\d+\W+)?inbox(?=\s*(?:[-|(\u2013]|$))|[-|\u2013] (?:gmail|outlook|mozilla thunderbird|proton ?mail)\b|\bonline banking\b")


def bare():
    """What is open and nobody on a stream should see, by kind, never by name."""
    import native
    found = []
    for hwnd, _, title in native.titles():
        if not u.IsIconic(w.HWND(hwnd)):
            kind = "a private app" if privacy.names.shut(hwnd) else "your mail or bank" if MAIL.search(title) else ""
            if kind and kind not in found:
                found.append(kind)
    return found


# ---- the part of the app ---------------------------------------------------------
class Gaming:
    DO, PROMPT = {"gaming"}, ""                 # the planner has no step for this: only his own words change what counts as a game
    LOW = .4                                    # of what the game had

    def __init__(self, host, sound=None, quiet=Quiet, obs=None):
        self.host, self.sound, self.quiet, self.obs = host, sound, quiet, obs or (Obs() if host.s.real else None)       # a test must never touch his own OBS or pop-ups
        self.file, self.loud, self.low, self.on_air, self.next = Path(host.data) / "gaming.json", False, "", False, 0.0
        self.off, self.wake = threading.Event(), threading.Event()
        try:
            self.old = dict(json.loads(self.file.read_text("utf-8")))       # what was changed when this program ended in the middle
        except (OSError, ValueError, TypeError):
            self.old = {}
        self.thread = threading.Thread(target=self.watch, daemon=True)
        self.thread.start()

    def note(self, what, value):
        """How it was before, on disk before anything is changed: a crash must not leave his game quiet for good."""
        self.old = {k: v for k, v in dict(self.old, **{what: value}).items() if v}
        keep(self.file, json.dumps(self.old))

    def watch(self):
        import page
        page.client()                           # Windows' sound and quiet hours are asked from this thread
        while not self.off.is_set():
            try:
                self.turn()
            except Exception as e:
                self.host.log("note", text=f"gaming: {e!r}"[:200])
                self.next = time.monotonic() + 30
            self.wake.wait(.25 if self.low else 3)
            self.wake.clear()
        self.turn_up()

    def turn(self):
        self.loud = self.loud and self.host.live            # a call that broke off never says that the voice is done
        game = games.at(self.host.desktop.front) if self.loud and wants["duck"] else ""
        if self.low and game != self.low:
            self.turn_up()
        if game and not self.low:
            self.turn_down(game)
        if (now := time.monotonic()) >= self.next:
            self.next = now + 3
            if self.old.get("sound") and not self.low and (again := privacy.file(owner(self.host.desktop.front))) in self.old["sound"]:        # from last time, and it plays again
                self.turn_up(again)
            if self.obs:
                self.stream()

    # ---- its sound
    def sounding(self, on):
        """The voice begins or ends. Called from the window's connection, so nothing may wait here."""
        self.loud = on
        self.wake.set()

    def volumes(self, file):
        if self.sound is None:
            import system
            self.sound = system.Sound()
        return [v for pid, v in self.sound.apps() if privacy.file(pid).casefold() == file.casefold()]

    def turn_down(self, game):
        if game in self.old.get("sound", {}):   # closed while it was quiet, and Windows starts it as quiet as that: what it has now is not what he had
            self.turn_up(game)
        self.low, mine = game, [(v, v.GetMasterVolume()) for v in self.volumes(game)]
        mine = [(v, was) for v, was in mine if was > .02]
        if not mine:
            return
        self.note("sound", {**self.old.get("sound", {}), game: [was for _, was in mine]})
        self.slide([(v, was, was * self.LOW) for v, was in mine])

    def turn_up(self, game=None):
        """Back to what it was, unless he moved the slider meanwhile."""
        game, self.low, old = game or self.low, "", self.old.get("sound", {})
        mine = self.volumes(game) if game in old else []
        if not mine:                            # nothing was changed, or the game is closed. Windows keeps its volume, so it is put right the next time it plays
            return
        now = [(v, v.GetMasterVolume()) for v in mine]
        self.slide([(v, x, was) for v, x in now if (was := next((was for was in old[game] if abs(was * self.LOW - x) < .015), None))])
        self.note("sound", {k: v for k, v in old.items() if k != game})

    @staticmethod
    def slide(moves, steps=4):
        """In a tenth of a second: a jump is heard as a click."""
        for n in range(1, steps + 1):
            for v, a, b in moves:
                v.SetMasterVolume(a + (b - a) * n / steps, None)
            if n < steps:
                time.sleep(.025)

    # ---- his stream
    def stream(self):
        live = self.obs.live()
        began, self.on_air = live and not self.on_air, live
        air = getattr(self.host, "addons", {}).get("veil")
        hid = air.streams(live) if air else ""          # said together: a second line in the bar would take the place of this one
        if began and (viewers := getattr(self.host, "onair", None)):
            viewers.began()                     # which title they see
        if his := getattr(self.host, "obs", None):
            his.look_after(bool(live and wants["health"]))
        if began and wants["quiet"]:
            more = bare()
            seen, hush = f" Open on your screen: {' and '.join(more)}." if more else "", ""
            try:
                q = self.quiet()
                if q.get() == q.OFF:            # if it is quiet already, that is his own doing and stays
                    self.note("quiet", q.OFF)
                    q.put(q.ON)
                if self.old.get("quiet"):
                    hush = " Windows' pop-ups are off until you stop."
                if hush or seen or hid:
                    self.host.push(t="note", text=f"You are live.{hush}{seen}{hid}")
            except Exception as e:
                self.host.log("note", text=f"do not disturb: {e!r}"[:200])
                self.host.push(t="note", text=f"You are live, and I could not turn Windows' pop-ups off.{seen}{hid}")
        elif self.old.get("quiet") and not (live and wants["quiet"]):
            q = self.quiet()
            if q.get() == q.ON:                 # he may have switched it himself since
                q.put(self.old["quiet"])
                self.host.push(t="note", text="Windows' pop-ups are back on")
            self.note("quiet", None)
        if hid and not wants["quiet"]:
            self.host.push(t="note", text=f"You are live.{hid}")

    # ---- what he says
    def quick(self, text, window):
        m = SAID.fullmatch(text)
        return privacy.Sure(do="gaming", game=not m[1]) if m and window is not None else None

    def serve(self, step, window):
        if not isinstance(step, privacy.Sure):
            raise Trouble("only the user says what is a game")
        hwnd = window.at["window_id"]
        if not step["game"] and games.at(hwnd) and not self.host.approve("Press and type in this window from now on, although it looks like a game. An anti-cheat can take that for cheating", games.at(hwnd).rsplit("\\", 1)[-1]):
            return "Okay, I go on leaving it alone."
        name = games.say(hwnd, step["game"])
        return f"{name} is a game now. I leave it alone." if step["game"] else f"{name} is not a game. I work in it as usual."

    def told(self, step):
        return "Noted: a game" if step.get("game") else "Noted: not a game"

    def around(self):
        return ""

    def stop(self):
        pass

    def close(self):
        """The game gets its sound back. Pop-ups stay quiet while he is still live; the next start puts them right."""
        self.off.set()
        self.wake.set()
        self.thread.join(2)
