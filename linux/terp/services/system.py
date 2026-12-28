"""The PC itself: sound, music, screen, power, radio, windows, files, commands and notifications. Everything that changes is read back before it counts as done.

System.do(act, step, screen, desktop) runs {"do":"pc","act":...}. What each desktop does in its own way is in looks.py, sound in sound.py, music in players.py, files in files.py, commands in commands.py.
"""
from __future__ import annotations

import os
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from ..core import Halt, Rect, Step, Trouble, Unsure, cut, flat, quote
from . import files, looks
from .bus import Bus, Refused
from .commands import Commands, spawn, there, tool
from .players import Players
from .sound import Sound, fits, listed

WINDOW = {"minimize": "minimize", "maximize": "maximize", "restore": "restore", "close": "close", "left half": "left half", "right half": "right half", "other screen": "other screen",
          "full screen": "fullscreen", "leave full screen": "leave fullscreen"}
PAGE = {"back": "alt+left", "forward": "alt+right", "reload": "ctrl+r"}
TABS = {"close tab": "ctrl+w", "new tab": "ctrl+t", "next tab": "ctrl+pagedown", "previous tab": "ctrl+pageup"}
# Programs that have tabs and say nothing about it in a menu. True: a terminal, where Ctrl+W deletes a word.
TABBED = {"gnome-terminal": True, "org.gnome.terminal": True, "org.gnome.console": True, "kgx": True, "ptyxis": True, "xfce4-terminal": True, "xfce.terminal": True, "mate-terminal": True, "tilix": True, "terminator": True, "konsole": True, "ghostty": True, "tilda": True,
          "nautilus": False, "nemo": False, "thunar": False, "caja": False, "dolphin": False, "gedit": False, "texteditor": False, "org.gnome.texteditor": False, "kate": False, "mousepad": False, "xed": False, "pluma": False, "code": False}
SAME = {"mission control": "overview", "show all windows": "overview", "activities": "overview", "log off": "log out", "logout": "log out", "sign out": "log out", "reboot": "restart", "shutdown": "shut down", "power off": "shut down", "turn off": "shut down",
        "suspend": "sleep", "fullscreen": "full screen", "leave fullscreen": "leave full screen", "dim": "darker", "skip": "next", "resume": "play", "stop": "pause", "refresh": "reload", "lock screen": "lock", "empty the trash": "empty trash", "empty bin": "empty trash",
        "take screenshot": "screenshot", "mute mic": "mute microphone", "unmute mic": "unmute microphone", "microphone off": "mute microphone", "microphone on": "unmute microphone", "output": "sound output", "input": "sound input", "microphone": "sound input",
        "dnd on": "do not disturb on", "dnd off": "do not disturb off", "do not disturb": "do not disturb on", "night light": "night light on", "airplane mode": "airplane mode on",
        "bluetooth connect": "connect", "bluetooth disconnect": "disconnect", "power saver": "power profile", "balanced": "power profile", "performance": "power profile", "disk": "disk space", "storage": "disk space", "now playing": "what is playing", "display off": "screen off"}
GRAVE = {"restart": "Restart this PC", "shut down": "Shut down this PC", "log out": "Log out of this PC", "sleep": "Put this PC to sleep", "hibernate": "Put this PC to sleep, with everything written to the disk", "empty trash": "Empty the trash. What is in it is gone for good", "wifi off": "Turn off Wi-Fi",
         "airplane mode on": "Turn on airplane mode. That ends Wi-Fi and Bluetooth"}
LOGIN, LOGIN_AT, MANAGER = "org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager"
NM, NM_AT = "org.freedesktop.NetworkManager", "/org/freedesktop/NetworkManager"
NOTES, NOTES_AT = "org.freedesktop.Notifications", "/org/freedesktop/Notifications"


def named(act: str, to: Any = None) -> str:
    """The name of an act as it is known here, whoever wrote it. What is a dangerous act here must be one for gate.grave(), too: tests/test_system.py tries all of them."""
    a = flat(act).lower().replace("wi-fi", "wifi").replace("-", " ")
    if a in ("wifi", "bluetooth", "airplane mode", "night light", "do not disturb") and to is not None:
        to = str(to or "").lower() if a == flat(act).lower() else ""         # the gate does not know "Wi-Fi" with "to"
        return a + (" on" if to in ("on", "true", "1") else " off" if to in ("off", "false", "0") else "")
    return SAME.get(a, a)


def asked(*args: Any, **more: Any) -> None:
    """Nobody keeps the way back."""


class System:
    def __init__(self, keep: Callable[[Callable[[], None]], None] | None = None, stopped: Callable[[], bool] | None = None, practice: bool = False, key: Callable[[str], None] | None = None):
        self.keep, self.stopped, self.practice, self.key = keep or asked, stopped or (lambda: False), practice, key
        self.session, self.system = Bus(), Bus(system=True)
        self.speaker, self.players, self.commands = Sound(), Players(self.session), Commands(lambda: self.stopped())
        self.night, self.quiet, self.spaces = looks.Night(self.session), looks.Quiet(self.session), looks.Spaces(self.session, self._key)
        self.backlights = Path("/sys/class/backlight")
        self._desktop: Any = None
        self._heard: dict[int, Callable[[str], None]] = {}
        self._listens, self._abilities = False, None
        self._lock = threading.RLock()

    # ---- the way in ----

    def do(self, act: str, step: dict, screen=None, desktop=None) -> str:
        step, said, a = Step(step or {}), flat(str(act)).lower(), named(str(act), (step or {}).get("to"))
        if desktop is not None:
            self._desktop = desktop
        if a in WINDOW:
            return self._window(a, screen)
        if self.practice:
            raise Trouble(f"{a} is not available here")
        if a in PAGE or a in TABS:
            return self._page(a, screen)
        if a == "power profile" and not step.get("to"):
            step["to"] = said
        run = ACTS.get(a)
        if not run:
            raise Trouble(f"I don't know how to do {quote(cut(a, 60))}")
        return run(self, a, step, screen) or ""

    def needs_yes(self, act: str, step: dict | None = None) -> str | None:
        """The question to ask first, or None. A keyboard that is connected by Bluetooth would be gone, too."""
        a = named(str(act), (step or {}).get("to"))
        if a == "empty trash" and not self.practice and (n := files.trashed()):
            return f"Empty the trash. {'The one thing' if n == 1 else f'The {n} things'} in it {'is' if n == 1 else 'are'} gone for good"
        if a == "bluetooth off" and not self.practice:
            try:
                if some := [d["name"] for d in self._paired(.6) if d["on"] and d["icon"].startswith("input-")]:
                    return f"Turn off Bluetooth. {listed(some)} will stop working"
            except (Trouble, Halt):
                pass
        return GRAVE.get(a)

    def stop(self) -> None:
        self.commands.stop()
        self.session.stop()
        self.system.stop()

    def close(self) -> None:
        self.commands.close()
        if self.night.own and self.night.own.poll() is None:
            self.night.own.terminate()
        self.session.close()
        self.system.close()

    def _key(self, combo: str) -> None:
        if self.key:
            return self.key(combo)
        hands = getattr(self._desktop, "hands", None)
        if hands is None:
            from ..hands import pick
            hands = pick(getattr(self._desktop, "name", ""))
        if hands is None:
            raise Trouble("I can't press keys on this desktop")
        hands.key(combo)

    def _wait(self, good: Callable[[], bool], seconds: float) -> bool:
        end = time.monotonic() + seconds
        while not good():
            if self.stopped():
                raise Halt()
            if time.monotonic() > end:
                return False
            time.sleep(.03)
        return True

    # ---- windows and pages ----

    def _window(self, a: str, s) -> str:
        if s is None:
            raise Trouble("there is no window in front")
        was = self._frame(s) if a in ("maximize", "left half", "right half", "other screen") else None
        s.window(WINDOW[a])
        if a == "other screen" and was:
            self.keep(lambda: s.move(was))
        elif a in ("maximize", "left half", "right half"):
            def back() -> None:
                try:
                    s.window("restore")         # the desktop knows best how it was
                except Trouble:
                    if not was:
                        raise
                    if self._frame(s) != was:
                        s.move(was)
            self.keep(back)
        elif a == "full screen":
            self.keep(lambda: s.window("leave fullscreen"))
        elif a == "leave full screen":
            self.keep(lambda: s.window("fullscreen"))
        return ""

    def _frame(self, s) -> Rect | None:
        """Where it stands now. A window that nobody has read yet does not know, but the desktop does."""
        try:
            for w in self._desktop.windows() if self._desktop is not None else []:
                if w.frame and w.pid == s.pid and (w.current or w.title == s.title):
                    return Rect(*w.frame)
        except (Trouble, AttributeError):
            pass
        return getattr(s, "frame", None)

    def _page(self, a: str, s) -> str:
        if s is None:
            raise Trouble("there is no window in front")
        if s.is_browser:
            if a == "close tab":
                try:
                    s.read()
                except Trouble:
                    pass
                if not s.partial and sum(r.kind == "tab" and not r.web for r in s.rows) == 1:
                    raise Trouble("this is the only tab. Say close the window to close it")
            s.key_press((PAGE | TABS)[a])
            return ""
        # Ctrl+R runs a program elsewhere, and Ctrl+W may close the window, so another app needs a menu command that says so.
        want = {"back": r"(?:go )?back", "forward": r"(?:go )?forward", "reload": r"(?:reload|refresh)\b.*", "close tab": r"close (?:current )?tab", "new tab": r"(?:open )?new tab", "next tab": r"next tab", "previous tab": r"previous tab"}[a]
        try:
            path = next((p for p in s.menu_commands() if p and re.fullmatch(want, p[-1].strip().rstrip("….").replace("_", ""), re.I)), None)
        except Trouble:
            path = None
        if path:
            s.menu(path)
            return ""
        id = (s.bundle or s.app or "").lower().removesuffix(".desktop")
        kind = next((v for k, v in TABBED.items() if k == id or k == id.rsplit(".", 1)[-1] or len(k) > 6 and k in id), None)
        if a in PAGE:
            if kind is False and id.rsplit(".", 1)[-1] in ("nautilus", "nemo", "thunar", "caja", "dolphin"):
                s.key_press("f5" if a == "reload" else PAGE[a])
                return ""
            raise Trouble("there is no page in front")
        if kind is None:
            raise Trouble("this app has no tabs that I know of")
        s.key_press(TABS[a].replace("ctrl+", "ctrl+shift+") if kind and a in ("close tab", "new tab") else TABS[a])
        return ""

    # ---- sound ----

    def volume(self) -> int | None:
        try:
            return self.speaker.box().volume
        except Trouble:
            return None

    def set_volume(self, n: int) -> None:
        self.speaker.volume(min(100, n))

    def _volume(self, a: str, step: Step, _s) -> str:
        app = flat(str(step.get("app") or ""))
        if app:
            return self._app_sound(a, step, app)
        mic = named(str(step.get("of") or "")) in ("sound input", "mic")
        box = self.speaker.box(mic)
        now = box.volume
        if now is None:
            raise Trouble("this sound device has no volume of its own")
        to = self._aim(a, step, now)
        if a == "louder" and now >= 100 and not box.muted:
            return "It is as loud as it goes."
        self.speaker.volume(to, box, mic)
        def back() -> None:
            self.speaker.volume(now, self.speaker.again(box, mic), mic)
            if box.muted:
                self.speaker.mute(True, self.speaker.again(box, mic), mic)
        self.keep(back)
        return ""

    @staticmethod
    def _aim(a: str, step: Step, now: int) -> int:
        def number(key: str) -> int | None:
            m = re.fullmatch(r"\s*(\d{1,9})\s*(?:%|percent)\s*", str(step.get(key) or ""))
            return int(m[1]) if m else step.number(key)
        to = number("to")
        if a in ("volume", "brightness") and to is None:
            raise Trouble(f"the {a} needs a number from 0 to 100")
        if to is not None:
            return min(100, max(0, to))
        by = abs(number("by") or 10)
        return min(max(100, now), max(0, now + (by if a in ("louder", "brighter") else -by)))          # some let it go above 100. From there it goes down in steps, too

    def _app_sound(self, a: str, step: Step, app: str) -> str:
        """Only this app. It has a volume of its own while it makes a sound."""
        some = self.speaker.streams(app)
        if not some:
            raise Trouble(f"{cut(app, 40)} makes no sound right now, so it has no volume to change")
        back = self.speaker.back
        # PulseAudio and PipeWire can reuse the same stream number. Keep the
        # selected streams fixed, even if the focused player or the order changes.
        key = lambda s: (s.id, s.pid, s.app, s.binary)
        live = lambda: {key(s): s for s in back.streams()}

        def check(s):
            if key(s) not in live():
                raise Trouble(f"The sound stream for {cut(app, 40)} changed")

        mute = a in ("mute", "unmute")
        aims = {} if mute else {s.id: self._aim(a, step, s.volume or 0) for s in some}
        for s in some:
            check(s)
            if mute:
                back.stream_mute(s, a == "mute")
            else:
                if s.muted and aims[s.id]:
                    back.stream_mute(s, False)
                    check(s)
                back.stream_louder(s, aims[s.id])

        def good() -> bool:
            now = live()
            for s in some:
                current = now.get(key(s))
                if current is None:
                    raise Unsure(f"The sound stream for {cut(app, 40)} changed before I could verify it")
                if mute:
                    if current.muted != (a == "mute"):
                        return False
                elif (aims[s.id] and current.muted) or current.volume is None or abs(current.volume - aims[s.id]) > (3 if current.volume != s.volume else 1):
                    return False
            return True

        if not self._wait(good, .5):
            raise Trouble(f"the sound of {some[0].app} did not change")

        def undo() -> None:
            for s in some:
                if not mute and s.volume is not None and key(s) in live():
                    back.stream_louder(s, s.volume)
                if key(s) in live():
                    back.stream_mute(s, s.muted)
        self.keep(undo)
        return ""

    def _mute(self, a: str, step: Step, _s) -> str:
        if step.get("app"):
            return self._app_sound(a, step, flat(str(step["app"])))
        mic, on = a.endswith("microphone"), a.startswith("mute")
        box = self.speaker.box(mic)
        if box.muted != on:
            self.speaker.mute(on, box, mic)
            self.keep(lambda: self.speaker.mute(not on, self.speaker.again(box, mic), mic))
        return ""

    def _output(self, a: str, step: Step, _s) -> str:
        mic, said = a == "sound input", flat(str(step.get("to") or step.get("name") or ""))
        if not said:
            all = [label for label, _, _ in self.speaker.list(mic)]
            if not all:
                raise Trouble("I found no microphone" if mic else "there is no sound device here")
            now = self.speaker.box(mic).label
            return f"There is {listed(all)}. {flat(now)} is in use."
        was = self.speaker.box(mic)
        label = self.speaker.choose(said, mic)
        def back() -> None:
            old = self.speaker.find(was.name, mic)
            if not old:
                raise Trouble("what was used before is not there any more")
            self.speaker.back.choose(old, was.port, mic)
        self.keep(back)
        return f"{'The microphone is' if mic else 'Sound comes out of'} {flat(label)} now."

    # ---- music and videos ----

    def _media(self, a: str, step: Step, s) -> str:
        app = flat(str(step.get("app") or ""))
        try:
            text, _ = self.players.do(a, app, s)
        except Trouble as e:
            if a == "play" and str(e).startswith("no player"):
                raise Trouble("no player is open. Open one first, or say what to play and where") from None
            raise
        if a == "pause" and text:           # something may play that does not listen to anybody
            try:
                loud = [x for x in self.speaker.streams(app) if not x.quiet and not x.muted]
            except Trouble:
                loud = []
            if loud:
                raise Trouble(f"{listed(sorted({cut(x.app, 40) for x in loud}))} makes a sound, but takes no orders from outside. Say mute, or pause it in its window")
        return text

    def _playing(self, *_: Any) -> str:
        return (self.players.now() or "Nothing is playing") + "."

    # ---- the screen ----

    def _light(self) -> tuple[Callable[[], int], Callable[[int], None]]:
        """(read, write) in percent."""
        best = None
        for kind in ("firmware", "platform", "raw"):        # as the kernel's makers want them to be preferred
            for d in sorted(self.backlights.glob("*")):
                try:
                    if best is None and (d / "type").read_text().strip() == kind and int((d / "max_brightness").read_text()) > 0:
                        best = d
                except (OSError, ValueError):
                    pass
        if best:
            top = int((best / "max_brightness").read_text())
            def put(n: int) -> None:
                self.system.call(LOGIN, LOGIN_AT + "/session/auto", LOGIN + ".Session.SetBrightness", "ssu", ("backlight", best.name, max(1, round(top * n / 100))))
            return lambda: round(int((best / "brightness").read_text()) * 100 / top), put
        name, at, iface = "org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement/Actions/BrightnessControl", "org.kde.Solid.PowerManagement.Actions.BrightnessControl"
        if looks.desk() == "kde":
            try:
                if (top := self.session.call(name, at, iface + ".brightnessMax")) > 0:
                    return lambda: round(self.session.call(name, at, iface + ".brightness") * 100 / top), lambda n: self.session.call(name, at, iface + ".setBrightness", "i", (round(top * n / 100),))
            except Refused:
                pass
        if there("ddcutil"):                # a monitor on a cable
            def read() -> int:
                m = re.search(r"VCP 10 C (\d+) (\d+)", tool("ddcutil", "getvcp", "10", "--brief", wait=8))
                if not m or not int(m[2]):
                    raise Trouble("this monitor does not say how bright it is")
                return round(int(m[1]) * 100 / int(m[2]))
            return read, lambda n: tool("ddcutil", "setvcp", "10", str(n), wait=8) and None
        raise Trouble("this PC has no screen whose brightness I can change. For a monitor on a cable, install ddcutil")

    def _bright(self, a: str, step: Step, _s) -> str:
        read, put = self._light()
        now = read()
        if a != "brightness" and not step.get("by") and now <= (10 if a == "darker" else 9):
            step["by"] = 5                  # near the end the steps are smaller
        to = max(1, self._aim(a, step, now))     # never a black screen
        if to == now or a == "brighter" and now >= 99:
            return "It is as bright as it goes." if a == "brighter" else ""
        try:
            put(to)
        except Refused as e:
            raise Trouble("the brightness could not be changed: " + str(e)) from None
        if not self._wait(lambda: abs((n := read()) - to) <= (7 if n != now else 1), .6):
            raise Trouble("the brightness did not change")
        self.keep(lambda: put(now))
        return ""

    def _screen_off(self, *_: Any) -> str:
        d, x = looks.desk(), not looks.on_wayland() and bool(os.environ.get("DISPLAY"))
        if d == "gnome" or not x and d == "budgie":
            try:
                self.session.call("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver", "org.gnome.ScreenSaver.SetActive", "b", (True,), wait=5)
                return ""
            except Refused:
                if not x:
                    raise Trouble("this desktop did not turn the screen off") from None
        if x:
            return self._x_off()
        if d == "kde":
            try:
                looks.shortcut(self.session, "org_kde_powerdevil", "Turn Off Screen")
            except Refused:
                tool("kscreen-doctor", "--dpms", "off")
            return ""
        if d == "hyprland":                 # without these two only a restart would bring the picture back
            try:
                for k in ("misc:key_press_enables_dpms", "misc:mouse_move_enables_dpms"):
                    if tool("hyprctl", "keyword", k, "true").strip() != "ok":
                        raise Trouble("Hyprland did not take that keyword")
            except Trouble:
                config = "hl.config({ misc = { key_press_enables_dpms = true, mouse_move_enables_dpms = true } })"
                if tool("hyprctl", "eval", config).strip() != "ok":
                    raise Trouble("Hyprland could not set up waking the screen") from None
                off = ('hl.dsp.dpms({ action = "disable" })',)
            else:
                off = ("dpms", "off")
            if tool("hyprctl", "dispatch", *off).strip() != "ok":
                raise Trouble("Hyprland did not turn off the screen")
            return ""
        if d == "sway":
            if not there("swayidle"):
                raise Trouble("the screen could not wake up again by itself. Install swayidle")
            p = spawn("swayidle", "timeout", "1", "swaymsg 'output * power off'", "resume", "swaymsg 'output * power on'")
            def watch() -> None:            # ends the watchman once the screen was off and is on again
                off, end = False, time.monotonic() + 86400
                while p.poll() is None and time.monotonic() < end:
                    time.sleep(1)
                    try:
                        on = '"power": true' in tool("swaymsg", "-r", "-t", "get_outputs")
                    except Trouble:
                        continue
                    if off and on:
                        p.terminate()
                        return
                    off = off or not on
            threading.Thread(target=watch, daemon=True).start()
            return ""
        raise Trouble("I can't turn the screen off on this desktop")

    @staticmethod
    def _x_off() -> str:
        from Xlib import display, error
        from Xlib.ext import dpms
        try:
            d = display.Display()
        except (error.DisplayError, OSError):
            raise Trouble("I can't reach the desktop") from None
        try:
            if not d.has_extension("DPMS") or not d.dpms_capable().capable:
                raise Trouble("this screen cannot be turned off from here")
            d.dpms_enable()
            d.dpms_force_level(dpms.DPMSModeOff)
            d.sync()
            if d.dpms_info().power_level != dpms.DPMSModeOff:
                raise Trouble("the screen did not turn off")
        except error.XError:
            raise Trouble("this screen cannot be turned off from here") from None
        finally:
            d.close()
        return ""

    def _dark(self, a: str, *_: Any) -> str:
        if back := looks.dark(a == "dark mode", self.session):
            self.keep(back)
        return ""

    def _night(self, a: str, *_: Any) -> str:
        text, back = self.night.set(a.endswith(" on"))
        if back:
            self.keep(back)
        return text

    def _shot(self, a: str, step: Step, s) -> str:
        if self._desktop is None:
            raise Trouble("there is no desktop to take a picture of")
        from gi.repository import GLib
        png, _ = self._desktop.picture(s if step.get("of") == "window" else None)
        if not png or png[:4] != b"\x89PNG":
            raise Trouble("the picture of the screen is empty")
        at = Path(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES) or Path.home() / "Pictures") / "Screenshots"
        name = f"Screenshot from {datetime.now():%Y-%m-%d %H-%M-%S}"
        try:
            at.mkdir(parents=True, exist_ok=True)
            for n in range(1, 100):
                file = at / (name + (f" {n}" if n > 1 else "") + ".png")
                try:
                    with open(os.open(file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
                        f.write(png)
                    break
                except FileExistsError:
                    continue
        except OSError as e:
            raise Trouble(f"the screenshot could not be saved ({e.strerror})") from None
        if file.stat().st_size != len(png):
            raise Trouble("the screenshot was not saved whole. Is the disk full?")
        self.keep(lambda: file.unlink(missing_ok=True))
        return f"The screenshot is in {at.parent.name}, Screenshots."

    # ---- power ----

    def _lock_it(self, *_: Any) -> str:
        d, x = looks.desk(), not looks.on_wayland()
        savers = {"gnome": "org.gnome", "budgie": "org.gnome", "cinnamon": "org.cinnamon", "mate": "org.mate", "xfce": "org.xfce", "kde": "org.freedesktop"}
        for head in ([savers[d]] if d in savers else []) + ["org.freedesktop"]:
            name, at = head + ".ScreenSaver", "/" + head.replace(".", "/") + "/ScreenSaver"
            if not self.session.has(name):
                continue
            try:
                self.session.call(name, at, name + ".Lock", *(("s", ("",)) if head == "org.cinnamon" else ()), wait=4)
            except Refused as e:
                if not e.absent:
                    raise Unsure("the PC may not be locked: " + str(e)) from None
                continue
            def shut() -> bool:
                try:
                    return bool(self.session.call(name, at, name + ".GetActive", wait=1))
                except Refused:
                    return False
            if self._wait(shut, 3):
                return ""
            raise Unsure("I asked for the lock, but I can't see that the PC is locked. Please look")
        # A window manager on its own has a program for it, or a guard that waits for logind's word.
        if p := (there("hyprlock", "swaylock", "gtklock", "waylock") if not x else there("light-locker-command", "xfce4-screensaver-command", "mate-screensaver-command", "i3lock", "slock", "xsecurelock")):
            job = spawn(*{"light-locker-command": (p, "-l"), "xfce4-screensaver-command": (p, "--lock"), "mate-screensaver-command": (p, "--lock")}.get(p, (p,)))
            time.sleep(.4)
            if job.poll() in (None, 0):
                return ""
            raise Trouble(f"{p} could not lock the PC")
        try:
            self.system.call(LOGIN, LOGIN_AT + "/session/auto", LOGIN + ".Session.Lock", ask=True, wait=5)
            if self._wait(lambda: bool(self.system.get(LOGIN, LOGIN_AT + "/session/auto", LOGIN + ".Session.LockedHint")), 2):
                return ""
        except Refused:
            pass
        raise Trouble("this desktop has nothing that locks it. Install " + ("i3lock" if x else "swaylock"))

    def _blocked(self, *what: str) -> None:
        """Somebody has work that is not saved, or is in the middle of an update. That one is named, not overruled."""
        why = []
        try:
            for w, who, reason, mode, *_ in self.system.call(LOGIN, LOGIN_AT, MANAGER + ".ListInhibitors") or []:
                if mode == "block" and set(what) & set(w.split(":")):
                    why.append(f"{cut(flat(who), 40)} ({cut(flat(reason), 80)})")
        except Refused:
            pass
        name, at = "org.gnome.SessionManager", "/org/gnome/SessionManager"
        if self.session.has(name):
            try:
                for i in self.session.call(name, at, name + ".GetInhibitors") or []:
                    if self.session.call(name, i, name + ".Inhibitor.GetFlags") & (4 if "sleep" in what else 1):
                        who, reason = (self.session.call(name, i, f"{name}.Inhibitor.{k}") for k in ("GetAppId", "GetReason"))
                        why.append(f"{cut(flat(who).removesuffix('.desktop'), 40)} ({cut(flat(reason), 80)})")
            except Refused:
                pass
        if why:
            raise Trouble("this is held up by " + listed(list(dict.fromkeys(why))[:4]) + ". Finish that first")

    def _login(self, method: str) -> None:
        """PowerOff, Reboot or Suspend, by the one who may do it."""
        word = {"PowerOff": "be shut down", "Reboot": "be restarted", "Suspend": "sleep", "Hibernate": "hibernate"}[method]
        try:
            can = self.system.call(LOGIN, LOGIN_AT, f"{MANAGER}.Can{method}")
        except Refused as e:
            raise Trouble("this PC has no logind, so I can't do that" if e.absent else f"this PC did not answer: {e}") from None
        if can not in ("yes", "challenge"):
            raise Trouble(f"this PC cannot {word}" if can == "na" else f"you are not allowed to do that. An administrator decided that it may not {word} this way")
        try:
            self.system.call(LOGIN, LOGIN_AT, f"{MANAGER}.{method}", "b", (True,), wait=60, ask=True)
        except Refused as e:
            if e.name.endswith(("NoReply", "Disconnected", "Closed", "Timeout")):       # it is on its way, or a question for a password still waits
                raise Unsure("the PC did not say whether it does it") from None
            raise Trouble(f"it did not {word.removeprefix('be ')}: {e}" if not word.startswith("be ") else f"it could not {word}: {e}") from None

    def _sleep(self, a: str, *_: Any) -> str:
        self._blocked("sleep")
        self._login("Suspend" if a == "sleep" else "Hibernate")
        return ""

    def _end(self, a: str, *_: Any) -> str:
        self._blocked("shutdown")
        d, s = looks.desk(), self.session
        tries: list[tuple] = []
        if d == "kde":
            tries = [("org.kde.Shutdown", "/Shutdown", "org.kde.Shutdown." + {"log out": "logout", "restart": "logoutAndReboot", "shut down": "logoutAndShutdown"}[a]),
                     ("org.kde.ksmserver", "/KSMServer", "org.kde.KSMServerInterface.logout", "iii", (0, {"log out": 0, "restart": 1, "shut down": 2}[a], 2))]
        elif d == "xfce":                   # with a chance for every app to save
            tries = [("org.xfce.SessionManager", "/org/xfce/SessionManager", "org.xfce.Session.Manager." + {"log out": "Logout", "restart": "Restart", "shut down": "Shutdown"}[a], *(("bb", (False, True)) if a == "log out" else ("b", (True,))))]
        elif d == "lxqt":
            tries = [("org.lxqt.session", "/LXQtSession", "org.lxqt.session." + {"log out": "logout", "restart": "reboot", "shut down": "powerOff"}[a])]
        elif a == "log out":
            tries = [("org.gnome.SessionManager", "/org/gnome/SessionManager", "org.gnome.SessionManager.Logout", "u", (1,))]
        for t in tries:
            try:
                s.call(*t, wait=10, start=d == "kde")
                return ""
            except Refused as e:
                if e.name.endswith(("NoReply", "Closed", "Disconnected")):
                    return ""               # the desktop went before it could answer
                if not e.absent:
                    raise Trouble(f"the desktop did not do that: {e}") from None
        if a != "log out":
            self._login("Reboot" if a == "restart" else "PowerOff")
            return ""
        if d in ("sway", "i3"):
            tool(*{"sway": ("swaymsg", "exit"), "i3": ("i3-msg", "exit")}[d])
            return ""
        if d == "hyprland":
            try:
                if tool("hyprctl", "dispatch", "exit").strip() != "ok":
                    raise Trouble("Hyprland did not exit")
            except Trouble:
                if tool("hyprctl", "dispatch", "hl.dsp.exit()").strip() != "ok":
                    raise Trouble("Hyprland did not exit") from None
            return ""
        try:
            self.system.call(LOGIN, LOGIN_AT + "/session/auto", LOGIN + ".Session.Terminate", wait=10, ask=True)
        except Refused as e:
            raise Trouble(f"I could not log you out: {e}") from None
        return ""

    def _profile(self, a: str, step: Step, _s) -> str:
        for name in ("org.freedesktop.UPower.PowerProfiles", "net.hadess.PowerProfiles"):
            at = "/" + name.replace(".", "/")
            try:
                p = self.system.all(name, at, name)
                break
            except Refused:
                continue
        else:
            raise Trouble("this PC has no power profiles. Install power-profiles-daemon")
        all, now = [str(x.get("Profile")) for x in p.get("Profiles") or []], p.get("ActiveProfile", "")
        said = flat(str(step.get("to") or "")).lower().replace("-", " ").removesuffix(" mode")
        if said in ("", "power profile"):
            return f"The power profile is {now.replace('-', ' ')}. There is {listed([x.replace('-', ' ') for x in all])}."
        to = {"power saver": "power-saver", "power saving": "power-saver", "saver": "power-saver", "battery saver": "power-saver", "save power": "power-saver", "low power": "power-saver", "balanced": "balanced", "normal": "balanced", "performance": "performance", "high performance": "performance", "fast": "performance"}.get(said, said)
        if to not in all:
            raise Trouble(f"there is no power profile {quote(cut(said, 40))}. There is {listed([x.replace('-', ' ') for x in all])}")
        if to != now:
            try:
                self.system.set(name, at, name + ".ActiveProfile", "s", to, ask=True)
            except Refused as e:
                raise Trouble(f"the power profile did not change: {e}") from None
            if not self._wait(lambda: self.system.get(name, at, name + ".ActiveProfile") == to, 1):
                raise Trouble("the power profile did not change")
            self.keep(lambda: self.system.set(name, at, name + ".ActiveProfile", "s", now))
        return ""

    def battery(self) -> str:
        up, dev, out = "org.freedesktop.UPower", "org.freedesktop.UPower.Device", []
        def span(s: int) -> str:
            h, m = divmod(round(s / 60), 60)
            return listed([f"{n} {w}{'s' * (n != 1)}" for n, w in ((h, "hour"), (m, "minute")) if n])
        try:
            d = self.system.all(up, "/org/freedesktop/UPower/devices/DisplayDevice", dev)
            if d.get("IsPresent"):
                n, state = round(d.get("Percentage", 0)), d.get("State")
                left = span(d.get("TimeToFull") or 0) if state == 1 else span(d.get("TimeToEmpty") or 0) if state == 2 else ""
                out.append(f"The battery is at {n}%" + (", charging" + (f", full in {left}" if left else "") if state == 1 else f", {left} left" if left else ", full" if state == 4 else "") + ".")
            for path in self.system.call(up, "/org/freedesktop/UPower", up + ".EnumerateDevices") or []:
                p = self.system.all(up, path, dev, wait=.5)
                if not p.get("PowerSupply") and p.get("IsPresent", True) and p.get("Type", 0) not in (0, 1) and p.get("Percentage"):       # a mouse, a headset
                    out.append(f"{cut(flat(p.get('Model') or 'Another device'), 40)} is at {round(p['Percentage'])}%.")
        except Refused:
            for b in sorted(Path("/sys/class/power_supply").glob("BAT*")):
                try:
                    out.append(f"The battery is at {int((b / 'capacity').read_text())}%{', charging' if (b / 'status').read_text().strip() == 'Charging' else ''}.")
                except (OSError, ValueError):
                    pass
        return " ".join(out) or "This PC has no battery."

    # ---- Wi-Fi and Bluetooth ----

    def _wifi(self, a: str, *_: Any) -> str:
        on = a.endswith(" on")
        s, prop = self.system, NM + ".WirelessEnabled"
        try:
            p = s.all(NM, NM_AT, NM)
            if not any(s.get(NM, d, NM + ".Device.DeviceType") == 2 for d in s.call(NM, NM_AT, NM + ".GetDevices") or []):
                raise Trouble("this PC has no Wi-Fi")
            if on and p.get("WirelessHardwareEnabled") is False:
                raise Trouble("Wi-Fi is turned off by a switch or a key on this PC. Turn it on there")
            if p.get("WirelessEnabled") == on:
                return ""
            s.set(NM, NM_AT, prop, "b", on, ask=True, wait=20)
            if not self._wait(lambda: s.get(NM, NM_AT, prop) == on, 3):
                raise Trouble("Wi-Fi did not change")
            self.keep(lambda: s.set(NM, NM_AT, prop, "b", not on))
            return ""
        except Refused as e:
            if not e.absent:
                raise Trouble(f"Wi-Fi did not change: {e}") from None
        try:                                # iwd alone
            all = [(path, d["net.connman.iwd.Device"]) for path, d in s.call("net.connman.iwd", "/", "org.freedesktop.DBus.ObjectManager.GetManagedObjects").items() if "net.connman.iwd.Device" in d]
            other = [path for path, d in all if d.get("Powered") != on]
            def put(v: bool) -> None:
                for path in other:
                    s.set("net.connman.iwd", path, "net.connman.iwd.Device.Powered", "b", v)
            put(on)
            if not self._wait(lambda: not any(s.get("net.connman.iwd", path, "net.connman.iwd.Device.Powered") != on for path in other), 3):
                raise Trouble("Wi-Fi did not change")
            if other:
                self.keep(lambda: put(not on))
            if all:
                return ""
        except Refused as e:
            if not e.absent:
                raise Trouble(f"Wi-Fi did not change: {e}") from None
        self._rfkill("wlan", on, "Wi-Fi")
        return ""

    @staticmethod
    def _rfkill(kind: str, on: bool, name: str) -> None:
        if not there("rfkill"):
            raise Trouble(f"I found nothing that looks after {name} here. Install network-manager, or rfkill")
        def state() -> list[str]:
            return re.findall(r"Soft blocked: (\w+)", tool("rfkill", "list", kind))
        if not state():
            raise Trouble(f"this PC has no {name}")
        tool("rfkill", "unblock" if on else "block", kind)
        if set(state()) != {"no" if on else "yes"}:
            raise Trouble(f"{name} did not change")

    def _bluez(self, wait: float = 2) -> dict:
        try:
            return self.system.call("org.bluez", "/", "org.freedesktop.DBus.ObjectManager.GetManagedObjects", wait=wait) or {}
        except Refused as e:
            raise Trouble("Bluetooth is not running on this PC. Install bluez, or start its service" if e.absent else f"Bluetooth did not answer: {e}") from None

    def _paired(self, wait: float = 2) -> list[dict]:
        out = []
        for path, d in self._bluez(wait).items():
            if (p := d.get("org.bluez.Device1")) and p.get("Paired"):
                out.append(dict(path=path, name=cut(flat(p.get("Alias") or p.get("Name") or p.get("Address", "")), 40), icon=p.get("Icon") or "", on=bool(p.get("Connected"))))
        return out

    def _bluetooth(self, a: str, *_: Any) -> str:
        on, prop = a.endswith(" on"), "org.bluez.Adapter1.Powered"
        all = [path for path, d in self._bluez().items() if "org.bluez.Adapter1" in d]
        if not all:
            raise Trouble("this PC has no Bluetooth, or a switch turned it off")
        changed = []
        for path in all:
            if self.system.get("org.bluez", path, prop) == on:
                continue
            try:
                self.system.set("org.bluez", path, prop, "b", on, wait=8)
            except Refused as e:
                if not on or not there("rfkill"):
                    raise Trouble(f"Bluetooth did not change: {e}") from None
                tool("rfkill", "unblock", "bluetooth")
                time.sleep(.3)
                try:
                    self.system.set("org.bluez", path, prop, "b", on, wait=8)
                except Refused as e:
                    raise Trouble(f"Bluetooth did not change: {e}") from None
            if not self._wait(lambda: self.system.get("org.bluez", path, prop) == on, 3):
                raise Trouble("Bluetooth did not change")
            changed.append(path)
        if changed:
            self.keep(lambda: [self.system.set("org.bluez", p, prop, "b", not on, wait=8) for p in changed] and None)
        return ""

    def _connect(self, a: str, step: Step, _s) -> str:
        on, said = a == "connect", flat(str(step.get("to") or step.get("name") or ""))
        all = self._paired()
        if not all:
            raise Trouble("no Bluetooth device is paired with this PC. Pair it in the settings first")
        if not said:
            raise Trouble(f"say which one: {listed([d['name'] for d in all])}")
        kinds = {"audio-headset": "headset headphones", "audio-headphones": "headphones", "audio-card": "speaker", "input-keyboard": "keyboard", "input-mouse": "mouse", "input-gaming": "controller gamepad joystick", "phone": "phone"}
        rated = [(fits(said, d["name"], kinds.get(d["icon"], "")), d) for d in all]
        top = max(r for r, _ in rated)
        best = [d for r, d in rated if r and r == top]
        if not best:
            raise Trouble(f"no paired device is called {quote(cut(said, 40))}. There is {listed([d['name'] for d in all])}")
        if len(best) > 1:
            raise Trouble(f"more than one fits: {listed([d['name'] for d in best])}. Say which one")
        d = best[0]
        if d["on"] == on:
            return f"{d['name']} is {'connected' if on else 'disconnected'} already."
        if on:
            self._bluetooth("bluetooth on")
        try:
            self.system.call("org.bluez", d["path"], "org.bluez.Device1." + ("Connect" if on else "Disconnect"), wait=20)
        except Refused as e:
            raise Trouble(f"{d['name']} did not {'connect. Is it turned on and near?' if on else f'disconnect: {e}'}") from None
        if not self._wait(lambda: self.system.get("org.bluez", d["path"], "org.bluez.Device1.Connected") == on, 4):
            raise Trouble(f"{d['name']} did not {a}")
        self.keep(lambda: self.system.call("org.bluez", d["path"], "org.bluez.Device1." + ("Disconnect" if on else "Connect"), wait=20))
        return f"{d['name']} is {'connected' if on else 'disconnected'}."

    def _plane(self, a: str, *_: Any) -> str:
        on, name, at = a.endswith(" on"), "org.gnome.SettingsDaemon.Rfkill", "/org/gnome/SettingsDaemon/Rfkill"
        if self.session.has(name):
            try:
                if self.session.get(name, at, name + ".AirplaneMode") != on:
                    self.session.set(name, at, name + ".AirplaneMode", "b", on)
                    if not self._wait(lambda: self.session.get(name, at, name + ".AirplaneMode") == on, 3):
                        raise Trouble("airplane mode did not change")
                    self.keep(lambda: self.session.set(name, at, name + ".AirplaneMode", "b", not on))
                return ""
            except Refused:
                pass
        word, done, why = "off" if on else "on", [], []
        for part, run in (("Wi-Fi", self._wifi), ("Bluetooth", self._bluetooth)):
            try:
                run(f"{'wifi' if part == 'Wi-Fi' else 'bluetooth'} {word}")
                done.append(part)
            except Trouble as e:
                why.append(str(e))
        if not done:
            raise Trouble("; ".join(why))
        return f"{listed(done)} {'are' if len(done) > 1 else 'is'} {word}."

    # ---- the desktop ----

    def _space(self, a: str, step: Step, s) -> str:
        to: Any = step.get("to")
        if a in ("next workspace", "previous workspace"):
            to = a.split()[0]
        elif step.number("to") is not None:
            to = step.number("to")
        else:
            to = {"left": "previous", "right": "next", "last": "previous", **{w: i + 1 for i, w in enumerate("one two three four five six seven eight nine ten".split())}}.get(str(to or "").lower(), str(to or "").lower())
        if to not in ("next", "previous") and not (isinstance(to, int) and 1 <= to <= 99):
            raise Trouble("say which workspace: a number, next or previous")
        if a.startswith("move"):
            if s is None:
                raise Trouble("there is no window in front")
            back = self.spaces.carry(to, s)
        else:
            back = self.spaces.go(to)
        if back:
            self.keep(back)
        return ""

    def _overview(self, a: str, *_: Any) -> str:
        if a == "overview":
            looks.overview(self.session, self._key)
        elif back := looks.show_desktop(self.session, self._key):
            self.keep(back)
        return ""

    def _dnd(self, a: str, *_: Any) -> str:
        if back := self.quiet.set(a.endswith(" on")):
            self.keep(back)
        return ""

    # ---- files and commands ----

    def find(self, step: dict, desktop=None) -> str:
        if self.practice:
            raise Trouble("find is not available here")
        return files.find(str(step.get("words") or ""), str(step.get("kind") or ""), self.show, stopped=self.stopped)

    def show(self, path: str, inside: bool = False) -> bool:
        """In the file manager: goes into a folder, or shows where a file is. Never opens the file itself."""
        name = "org.freedesktop.FileManager1"
        try:
            self.session.call(name, "/org/freedesktop/FileManager1", f"{name}.{'ShowFolders' if inside else 'ShowItems'}", "ass", ([Path(path).as_uri()], ""), wait=6)
            return True
        except Refused as e:
            if e.name.endswith(("NoReply", "Timeout")):
                return False
        if not there("xdg-open") or not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            return False
        folder = path if inside else os.path.dirname(path)
        p = spawn("xdg-open", folder)
        time.sleep(.2)
        return p.poll() in (None, 0)

    def run(self, command: str, cwd: str | Path | None = None, limit: float = 180) -> str:
        """Only after the user saw it whole and said yes."""
        if self.practice:
            raise Trouble("run is not available here")
        return self.commands.run(command, cwd, limit)

    def trash(self, path: str | Path) -> str:
        if self.practice:
            raise Trouble("the trash is not available here")
        self.keep(files.trash(path))
        return ""

    def _empty(self, *_: Any) -> str:
        n = files.empty(self.stopped)
        return "The trash is empty already." if not n else "The trash is empty."

    def disk(self) -> str:
        return files.disk()

    def facts(self) -> str:
        """For the brain, before each question: so it is quick, and it never fails."""
        if self.practice:
            return ""
        out = []
        try:
            b = self.speaker.box()
            if b.volume is not None:
                out.append(f"Volume: {b.volume}{', muted' if b.muted else ''}.")
        except (Trouble, Halt):
            pass
        try:
            d = self.system.all("org.freedesktop.UPower", "/org/freedesktop/UPower/devices/DisplayDevice", "org.freedesktop.UPower.Device", wait=.3)
            if d.get("IsPresent"):
                out.append(f"Battery: {round(d.get('Percentage', 0))}%{', charging' if d.get('State') == 1 else ''}.")
        except (Trouble, Halt):
            pass
        try:
            if some := [p for p in self.players.all() if p.state == "Playing"][:2]:
                out.append("Playing: " + ", ".join(f"{quote(p.what)} in {quote(cut(p.app, 40))}" for p in some) + ".")
        except (Trouble, Halt):
            pass
        return " ".join(out)

    # ---- notifications ----

    def notify(self, title: str, text: str = "", actions: dict[str, str] | None = None, sound: bool | str = False, on: Callable[[str], None] | None = None, urgent: bool = False, replaces: int = 0) -> int:
        from gi.repository import GLib
        tune = "complete" if sound is True else sound or ""
        try:
            with self._lock:
                if self._abilities is None:
                    self._abilities = self.session.call(NOTES, NOTES_AT, NOTES + ".GetCapabilities", wait=4) or []
                if on and not self._listens:
                    self.session.listen(NOTES, NOTES, NOTES_AT, self._told)
                    self._listens = True
            can = self._abilities
            if "body-markup" in can:            # the words may come from a window: they are words, not markup
                text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            hints = {"desktop-entry": GLib.Variant("s", "terppilot"), "urgency": GLib.Variant("y", 2 if urgent else 1)}
            if tune and "sound" in can:
                hints["sound-name"] = GLib.Variant("s", tune)
            shown = [x for k, v in (actions or {}).items() for x in (k, v)] if "actions" in can else []
            with self._lock:                    # an answer may come before the number does
                id = self.session.call(NOTES, NOTES_AT, NOTES + ".Notify", "susssasa{sv}i", ("TerpPilot", replaces, "terppilot", title, text, shown, hints, 0 if urgent else -1), wait=4)
                if on:
                    self._heard[id] = on
        except Refused as e:
            self._abilities = None
            if tune:
                self.sound(tune)
            raise Trouble("nothing shows notifications here. Install a notification service, such as dunst" if e.absent else f"the notification was not shown: {e}") from None
        if tune and "sound" not in can:
            self.sound(tune)
        return id

    def _told(self, signal: str, values: tuple) -> None:
        with self._lock:
            on = self._heard.get(values[0]) if signal == "ActionInvoked" else self._heard.pop(values[0], None) if signal == "NotificationClosed" else None
            if signal == "ActionInvoked":
                self._heard.pop(values[0], None)
        if on:
            on(values[1] if signal == "ActionInvoked" else "closed")

    def unnotify(self, id: int) -> None:
        with self._lock:
            self._heard.pop(id, None)
        try:
            self.session.call(NOTES, NOTES_AT, NOTES + ".CloseNotification", "u", (id,), wait=2)
        except Refused:
            pass

    def sound(self, name: str = "complete") -> bool:
        """A short sound of the desktop. Does not wait for its end."""
        if not re.fullmatch(r"[\w-]+", name):
            return False
        dirs = [os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")] + (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
        file = next((str(f) for d in dirs for theme in ("freedesktop", "Yaru", "ocean", "oxygen") for ext in ("oga", "ogg", "wav") if (f := Path(d) / "sounds" / theme / "stereo" / f"{name}.{ext}").is_file()), "")
        player = there("pw-play", "paplay")
        if file and player:
            spawn(player, file)
        elif there("canberra-gtk-play"):
            spawn("canberra-gtk-play", "-i", name)
        else:
            return False
        return True


Act = Callable[[System, str, Step, Any], Any]
ACTS: dict[str, Act] = {
    **dict.fromkeys(("volume", "louder", "quieter"), System._volume), **dict.fromkeys(("mute", "unmute", "mute microphone", "unmute microphone"), System._mute), **dict.fromkeys(("sound output", "sound input"), System._output),
    **dict.fromkeys(("play", "pause", "next", "previous"), System._media), "what is playing": System._playing,
    **dict.fromkeys(("brighter", "darker", "brightness"), System._bright), "screen off": System._screen_off, **dict.fromkeys(("dark mode", "light mode"), System._dark), **dict.fromkeys(("night light on", "night light off"), System._night), "screenshot": System._shot,
    "lock": System._lock_it, "sleep": System._sleep, "hibernate": System._sleep, **dict.fromkeys(("restart", "shut down", "log out"), System._end), "power profile": System._profile, "battery": lambda s, *_: s.battery(),
    **dict.fromkeys(("wifi on", "wifi off"), System._wifi), **dict.fromkeys(("bluetooth on", "bluetooth off"), System._bluetooth), **dict.fromkeys(("airplane mode on", "airplane mode off"), System._plane), **dict.fromkeys(("connect", "disconnect"), System._connect),
    **dict.fromkeys(("next workspace", "previous workspace", "workspace", "move to workspace"), System._space), **dict.fromkeys(("overview", "show desktop"), System._overview), **dict.fromkeys(("do not disturb on", "do not disturb off"), System._dnd),
    "empty trash": System._empty, "disk space": lambda s, *_: s.disk(),
}
System.ACTS = frozenset(ACTS) | frozenset(WINDOW) | frozenset(PAGE) | frozenset(TABS)
