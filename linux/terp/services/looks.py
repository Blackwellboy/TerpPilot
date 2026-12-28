"""Dark mode, night light, do not disturb and workspaces: every desktop keeps them somewhere else. Each change gives back how to undo it."""
from __future__ import annotations

import json
import os
import re
import signal
import time
from typing import Any, Callable

from ..core import Trouble
from .bus import Bus, Refused
from .commands import spawn, there, tool

Back = Callable[[], None]


def desk() -> str:
    """gnome, kde, cinnamon, mate, xfce, budgie, lxqt, sway, hyprland, i3, ... or ""."""
    all = [d.removeprefix("x-").lower() for d in re.split("[:;]", os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("XDG_SESSION_DESKTOP") or os.environ.get("DESKTOP_SESSION") or "")]
    for a in all:
        for name in ("cinnamon", "budgie", "mate", "xfce", "lxqt", "kde", "plasma", "sway", "hyprland", "unity", "gnome", "i3", "niri", "cosmic"):
            if a.startswith(name):
                return {"plasma": "kde", "unity": "gnome"}.get(name, name)
    return "sway" if os.environ.get("SWAYSOCK") else "hyprland" if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") else "i3" if os.environ.get("I3SOCK") else all[0] if all else ""


def on_wayland() -> bool:
    return bool(os.environ.get("WAYLAND_DISPLAY")) and os.environ.get("XDG_SESSION_TYPE") != "x11"


# ---- GSettings: GNOME, Cinnamon, MATE, Budgie, and what every GTK program asks ----

def settings(schema: str, *keys: str):
    """The settings of this name with all of these keys, or None. Asking for one that is not there would end the program, so it is looked up first."""
    from gi.repository import Gio
    source = Gio.SettingsSchemaSource.get_default()
    s = source and source.lookup(schema, True)
    return Gio.Settings.new(schema) if s and all(s.has_key(k) for k in keys) else None


def write(s, key: str, value: Any) -> Back:
    from gi.repository import Gio
    was, own = s.get_value(key), s.get_user_value(key)
    if not s.is_writable(key):
        raise Trouble("whoever looks after this PC has locked that setting")
    def put(v) -> None:
        s.set_value(key, v) if v is not None else s.reset(key)
        Gio.Settings.sync()
    from gi.repository import GLib
    v = GLib.Variant(was.get_type_string(), value)
    put(v)
    if not s.get_value(key).equal(v):
        raise Trouble("the setting did not change")
    return lambda: put(own)


def undo(all: list[Back]) -> Back:
    def back() -> None:
        for b in reversed(all):
            b()
    return back


# ---- dark and light ----

def is_dark(bus: Bus) -> bool | None:
    """What programs are told. The portal answers for every desktop."""
    for method in ("ReadOne", "Read"):
        try:
            v = bus.call("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop", "org.freedesktop.portal.Settings." + method, "ss", ("org.freedesktop.appearance", "color-scheme"), wait=1.5)
            return v == 1
        except Refused as e:
            if not e.name.endswith("UnknownMethod"):
                break
    s = settings("org.gnome.desktop.interface", "color-scheme")
    return s.get_string("color-scheme") == "prefer-dark" if s else None


def themes() -> list[str]:
    home, dirs = os.path.expanduser("~"), (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    out = {"Adwaita", "Adwaita-dark"}
    for at in [f"{home}/.themes", os.path.join(os.environ.get("XDG_DATA_HOME") or f"{home}/.local/share", "themes")] + [f"{d}/themes" for d in dirs]:
        try:
            out.update(os.listdir(at))
        except OSError:
            pass
    return sorted(out)


def twin(name: str, dark: bool, all: list[str]) -> str:
    """The dark or light brother of a theme, or "" if there is none: Mint-Y-Aqua and Mint-Y-Dark-Aqua, Breeze Light and BreezeDark."""
    # Match the same variants when deciding the shade and comparing families.
    # BreezeLight has a suffix, but Moonlight and Moon are distinct families.
    shade = re.compile(r"(?:(?:^|(?<=[-_ ]))(?i:light)|Light|(?i:dark))(?i:er|est)?(?=$|[-_ ]|[A-Z])")

    def kind(n: str) -> bool:
        said = shade.findall(n)
        return said[-1].lower().startswith("dark") if said else bool(re.search("dark|night|black", n, re.I))

    def bare(n: str) -> str:
        return re.sub(r"[-_ ]|classic", "", shade.sub("", n), flags=re.I).lower()

    if kind(name) == dark:
        return name
    family = bare(name)
    fit = [n for n in all if kind(n) == dark and bare(n) == family]
    # Prefer Blackbird-Dark over an inferred dark theme named Blackbird.
    return min(fit, key=lambda n: (not shade.search(n), len(n), n)) if fit else ""


def dark(on: bool, bus: Bus) -> Back | None:
    """None: it was so already."""
    d, done, ok = desk(), [], False
    if d == "kde" and there("plasma-apply-colorscheme"):
        def now() -> tuple[str, list[str]]:
            rows = re.findall(r"^\s*\*\s*(\S.*?)(\s*\(.*\))?\s*$", tool("plasma-apply-colorscheme", "--list-schemes"), re.M)
            return next((n for n, mark in rows if mark), ""), [n for n, _ in rows]
        was, all = now()
        to = twin(was or "BreezeLight", on, all) or ("BreezeDark" if on else "BreezeLight")
        if to == was:
            return None
        tool("plasma-apply-colorscheme", to, wait=10)
        if now()[0] != to:
            raise Trouble("the colors did not change")
        return lambda: tool("plasma-apply-colorscheme", was, wait=10) and None
    def put(schema: str, key: str, value: Any) -> bool:
        s = settings(schema, key)
        if not s:
            return False
        if s.get_value(key).unpack() != value:
            done.append(write(s, key, value))
        return True
    def theme(schema: str, key: str) -> bool:
        s = settings(schema, key)
        to = s and twin(s.get_string(key), on, themes())
        return bool(to) and put(schema, key, to)
    try:
        if s := settings("org.gnome.desktop.interface", "color-scheme"):
            if (s.get_string("color-scheme") == "prefer-dark") != on:
                put("org.gnome.desktop.interface", "color-scheme", "prefer-dark" if on else "default" if d == "gnome" else "prefer-light")
            ok = d not in ("cinnamon", "mate", "xfce")
        if d in ("gnome", "budgie") or not ok or d in ("sway", "hyprland", "i3", "niri", ""):
            g = settings("org.gnome.desktop.interface", "gtk-theme")
            if g and not (d == "gnome" and g.get_string("gtk-theme").startswith("Adwaita")):         # GNOME's own switch leaves that one alone, too
                theme("org.gnome.desktop.interface", "gtk-theme")
        if d == "budgie":
            put("com.solus-project.budgie-panel", "dark-theme", on)
        if d == "cinnamon":
            put("org.x.apps.portal", "color-scheme", "prefer-dark" if on else "prefer-light")
            ok = theme("org.cinnamon.desktop.interface", "gtk-theme")
            theme("org.cinnamon.theme", "name")
        if d == "mate":
            ok = theme("org.mate.interface", "gtk-theme")
            theme("org.mate.Marco.general", "theme")
        if d == "xfce":
            ok = _xfce_theme("xsettings", "/Net/ThemeName", on, done)
            _xfce_theme("xfwm4", "/general/theme", on, done)
    except Trouble:
        undo(done)()
        raise
    if not ok:
        undo(done)()
        raise Trouble(f"I found no {'dark' if on else 'light'} brother of the theme you use" if d in ("cinnamon", "mate", "xfce") else "this desktop has no dark mode that I know of. Install gsettings-desktop-schemas")
    return undo(done) if done else None


def xfconf(channel: str, prop: str, value: str | None = None, kind: str = "string") -> str:
    if value is None:
        return tool("xfconf-query", "-c", channel, "-p", prop).strip()
    tool("xfconf-query", "-c", channel, "-p", prop, "-n", "-t", kind, "-s", value)
    if xfconf(channel, prop) != value:
        raise Trouble("the setting did not change")
    return value


def _xfce_theme(channel: str, prop: str, on: bool, done: list[Back]) -> bool:
    try:
        was = xfconf(channel, prop)
    except Trouble:
        was = "Adwaita" if channel == "xsettings" else ""
    to = twin(was, on, themes())
    if to and to != was:
        xfconf(channel, prop, to)
        done.append(lambda: xfconf(channel, prop, was) and None)
    return bool(to)


# ---- a warmer screen in the evening ----

class Night:
    """Where the desktop has no night light, gammastep, wlsunset, hyprsunset or redshift does it. The one that was started here is ended here."""
    def __init__(self, bus: Bus):
        self.bus, self.own = bus, None

    def set(self, on: bool) -> tuple[str, Back | None]:
        """What to say, and the way back."""
        for schema in ("org.gnome.settings-daemon.plugins.color", "org.cinnamon.settings-daemon.plugins.color"):
            if ("cinnamon" in schema) == (desk() == "cinnamon") and desk() in ("gnome", "budgie", "cinnamon") and (s := settings(schema, "night-light-enabled")):
                back = None if s.get_boolean("night-light-enabled") == on else write(s, "night-light-enabled", on)
                if on and desk() != "cinnamon":
                    name, at = "org.gnome.SettingsDaemon.Color", "/org/gnome/SettingsDaemon/Color"
                    try:
                        if self.bus.get(name, at, name + ".DisabledUntilTomorrow", start=False):
                            self.bus.set(name, at, name + ".DisabledUntilTomorrow", "b", False)
                        for _ in range(15):
                            if self.bus.get(name, at, name + ".NightLightActive", start=False):
                                return "", back
                            time.sleep(.03)
                        return "Night light is on. It starts in the evening, or at the time that is set for it.", back
                    except Refused:
                        pass
                return "", back
        if desk() == "kde" and (w := there("kwriteconfig6", "kwriteconfig5")):
            r = w.replace("write", "read")
            was = tool(r, "--file", "kwinrc", "--group", "NightColor", "--key", "Active").strip() == "true"
            def put(v: bool) -> None:
                tool(w, "--file", "kwinrc", "--group", "NightColor", "--key", "Active", "--type", "bool", str(v).lower())
                self.bus.call("org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure")
            if was != on:
                put(on)
                if (tool(r, "--file", "kwinrc", "--group", "NightColor", "--key", "Active").strip() == "true") != on:
                    raise Trouble("the night light did not change")
            return ("Night light is on. It starts in the evening, or at the time that is set for it." if on else ""), (lambda: put(was)) if was != on else None
        if not on:
            if self.own and self.own.poll() is None:
                self.own.send_signal(signal.SIGTERM)
                self.own = None
                return "", lambda: self.set(True) and None
            if not on_wayland() and there("redshift"):
                tool("redshift", "-x", wait=5)
                return "", None
            raise Trouble("I did not turn on a night light here, so I can't turn it off")
        if self.own and self.own.poll() is None:
            return "", None
        if on_wayland():
            p = there("hyprsunset", "gammastep", "wlsunset") if desk() == "hyprland" else there("gammastep", "wlsunset")
            if not p:
                raise Trouble("this desktop has no night light of its own. Install gammastep")
            self.own = spawn(*{"hyprsunset": ("hyprsunset", "-t", "4000"), "gammastep": ("gammastep", "-P", "-O", "4000"), "wlsunset": ("wlsunset", "-T", "4001", "-t", "4000", "-S", "23:59", "-s", "00:00")}[p])
            time.sleep(.3)
            if self.own.poll() is not None:
                self.own = None
                raise Trouble(f"{p} could not change the colors of this screen")
            return "", lambda: self.set(False) and None
        if not there("redshift"):
            raise Trouble("this desktop has no night light of its own. Install redshift")
        tool("redshift", "-P", "-O", "4000", wait=5)
        return "", lambda: tool("redshift", "-x", wait=5) and None


# ---- do not disturb ----

class Quiet:
    NAME, AT = "org.freedesktop.Notifications", "/org/freedesktop/Notifications"

    def __init__(self, bus: Bus):
        self.bus, self.cookie = bus, None

    def _way(self):
        """(read, write) for this desktop."""
        d = desk()
        for name, schema, key, turned in (("gnome", "org.gnome.desktop.notifications", "show-banners", True), ("cinnamon", "org.cinnamon.desktop.notifications", "display-notifications", True), ("mate", "org.mate.NotificationDaemon", "do-not-disturb", False)):
            if d == name and (s := settings(schema, key)):
                return (lambda: s.get_boolean(key) != turned), (lambda on: write(s, key, on != turned) and None)
        b = self.bus
        if d == "xfce" and there("xfconf-query"):
            def read() -> bool:
                try:
                    return xfconf("xfce4-notifyd", "/do-not-disturb") == "true"
                except Trouble:
                    return False
            return read, (lambda on: xfconf("xfce4-notifyd", "/do-not-disturb", str(on).lower(), "bool") and None)
        if b.has("org.erikreider.swaync.cc"):
            cc = ("org.erikreider.swaync.cc", "/org/erikreider/swaync/cc")
            return (lambda: b.call(*cc, "org.erikreider.swaync.cc.GetDnd")), (lambda on: b.call(*cc, "org.erikreider.swaync.cc.SetDnd", "b", (on,)))
        try:
            who = b.call(self.NAME, self.AT, self.NAME + ".GetServerInformation", wait=1)[0].lower()
        except Refused:
            raise Trouble("nothing shows notifications here. Install a notification service, such as dunst") from None
        if who == "dunst":
            return (lambda: b.get(self.NAME, self.AT, "org.dunstproject.cmd0.paused")), (lambda on: b.set(self.NAME, self.AT, "org.dunstproject.cmd0.paused", "b", on))
        if who == "mako" and there("makoctl"):
            def mode(on: bool) -> None:
                try:
                    with open(os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "mako/config"), encoding="utf-8", errors="replace") as f:
                        known = "mode=do-not-disturb" in f.read()
                except OSError:
                    known = False
                if on and not known:
                    raise Trouble("mako needs a line [mode=do-not-disturb] with invisible=1 under it in its settings first")
                tool("makoctl", "mode", "-a" if on else "-r", "do-not-disturb")
            return (lambda: "do-not-disturb" in tool("makoctl", "mode").split()), mode
        try:                            # Plasma: as long as this program runs
            self.bus.get(self.NAME, self.AT, self.NAME + ".Inhibited")
        except Refused:
            raise Trouble("the program that shows notifications here has no do not disturb that I know of") from None
        def hold(on: bool) -> None:
            if on and self.cookie is None:
                self.cookie = b.call(self.NAME, self.AT, self.NAME + ".Inhibit", "ssa{sv}", ("terppilot", "Do not disturb", {}))
            elif not on and self.cookie is not None:
                c, self.cookie = self.cookie, None
                b.call(self.NAME, self.AT, self.NAME + ".UnInhibit", "u", (c,))
        return (lambda: b.get(self.NAME, self.AT, self.NAME + ".Inhibited")), hold

    def set(self, on: bool) -> Back | None:
        read, put = self._way()
        if bool(read()) == on:
            return None
        put(on)
        for _ in range(15):
            if bool(read()) == on:
                return lambda: put(not on)
            time.sleep(.03)
        raise Trouble("do not disturb did not change" if on else "do not disturb is still on. It was turned on in the panel or by another program, so turn it off there")


# ---- workspaces ----

class Spaces:
    def __init__(self, bus: Bus, key: Callable[[str], None]):
        self.bus, self.key = bus, key

    def go(self, to: str | int) -> Back | None:
        """to: "next", "previous" or a number."""
        return self._do(to, False, None)

    def carry(self, to: str | int, screen) -> Back | None:
        """The window in front goes there. The user stays."""
        return self._do(to, True, screen)

    def _do(self, to: str | int, carry: bool, screen) -> Back | None:
        d = desk()
        if d in ("sway", "i3"):
            return self._i3("swaymsg" if d == "sway" else "i3-msg", to, carry)
        if d == "hyprland":
            def now() -> Any:
                return json.loads(tool("hyprctl", "activeworkspace", "-j")).get("id")

            def hypr_do(old: tuple[str, ...], lua: str) -> None:
                try:
                    if tool("hyprctl", "dispatch", *old).strip() != "ok":
                        raise Trouble("Hyprland did not take that dispatch")
                except Trouble:
                    if tool("hyprctl", "dispatch", lua).strip() != "ok":
                        raise Trouble("Hyprland did not take that dispatch") from None

            was, where = now(), {"next": "r+1", "previous": "r-1"}.get(str(to), str(to))
            old = ("movetoworkspacesilent" if carry else "workspace", where)
            lua = f"hl.dsp.window.move({{ workspace = {json.dumps(where)}, follow = false }})" if carry else f"hl.dsp.focus({{ workspace = {json.dumps(where)} }})"
            hypr_do(old, lua)
            if not carry and (now() == was) != (str(was) == where):
                raise Trouble("the workspace did not change")
            return None if carry else lambda: hypr_do(("workspace", str(was)), f"hl.dsp.focus({{ workspace = {json.dumps(str(was))} }})")
        if not on_wayland() and os.environ.get("DISPLAY"):
            return self._x11(to, carry, screen)
        if d == "kde":
            return self._kde(to, carry)
        if d in ("gnome", "budgie"):
            return self._keys(to, carry)
        raise Trouble("I can't reach the workspaces of this desktop")

    @staticmethod
    def _i3(msg: str, to: str | int, carry: bool) -> Back | None:
        def every() -> list[dict]:
            return json.loads(tool(msg, "-t", "get_workspaces"))
        def ask(what: str) -> None:
            if not took(tool(msg, what)):
                raise Trouble("the desktop did not take that")
        def took(s: str) -> bool:
            try:
                return all(r.get("success") for r in json.loads(s))
            except (ValueError, AttributeError):
                return not s.strip()
        spaces = every()
        me = next((w for w in spaces if w.get("focused")), None)
        if not me:
            raise Trouble("I can't see which workspace this is")
        mine = [w for w in spaces if w.get("output") == me.get("output")]
        at, n = mine.index(me), me.get("num", -1)
        if to in ("next", "previous"):
            other = at + (1 if to == "next" else -1)
            if 0 <= other < len(mine):
                where = mine[other]["name"]
            elif to == "next" and n >= 0:            # after the last one comes a new one
                where = max(w.get("num", -1) for w in spaces) + 1
            else:
                raise Trouble(f"there is no {to} workspace")
        else:
            where = int(to)
        target = f"workspace number {where}" if isinstance(where, int) else "workspace " + json.dumps(where, ensure_ascii=False)
        if carry:
            ask("move container to " + target)
            return None
        ask(target)
        now = next((w for w in every() if w.get("focused")), {})
        if where not in (now.get("num"), now.get("name")):
            raise Trouble("the workspace did not change")
        return None if now.get("name") == me["name"] else lambda: ask("workspace " + json.dumps(me["name"], ensure_ascii=False))

    @staticmethod
    def _aim(to: str | int, now: int, count: int) -> int:
        aim = now + 1 if to == "next" else now - 1 if to == "previous" else int(to) - 1
        if not 0 <= aim < count:
            raise Trouble(f"there is no {to} workspace" if isinstance(to, str) and not to.isdigit() else f"there are only {count} workspaces" if count > 1 else "there is only one workspace")
        return aim

    def _x11(self, to: str | int, carry: bool, screen) -> Back | None:
        from Xlib import X, display, error
        from Xlib.protocol import event
        try:
            d = display.Display()
        except (error.DisplayError, OSError):
            raise Trouble("I can't reach the desktop") from None
        try:
            root = d.screen().root
            def num(win, name: str) -> int | None:
                p = win.get_full_property(d.intern_atom(name), X.AnyPropertyType)
                return p.value[0] if p and len(p.value) else None
            def tell(win, name: str, *data: int) -> None:
                root.send_event(event.ClientMessage(window=win, client_type=d.intern_atom(name), data=(32, (list(data) + [0] * 5)[:5])), event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
                d.sync()
            def wait(look: Callable[[], Any], want: Any) -> None:
                for _ in range(25):
                    if look() == want:
                        return
                    time.sleep(.02)
                raise Trouble("the window did not move" if carry else "the workspace did not change")
            now, count = num(root, "_NET_CURRENT_DESKTOP"), num(root, "_NET_NUMBER_OF_DESKTOPS")
            if now is None or not count:
                raise Trouble("this window manager has no workspaces")
            aim = self._aim(to, now, count)
            if not carry:
                if aim != now:
                    tell(root, "_NET_CURRENT_DESKTOP", aim, 0)
                    wait(lambda: num(root, "_NET_CURRENT_DESKTOP"), aim)
                return None if aim == now else lambda: self._x11(now + 1, False, None) and None
            def front():
                w = num(root, "_NET_ACTIVE_WINDOW")
                return d.create_resource_object("window", w) if w else None
            win = front()
            if screen is not None and (not win or num(win, "_NET_WM_PID") not in (None, getattr(screen, "pid", None))):
                screen.raise_()
                time.sleep(.1)
                win = front()
            if not win:
                raise Trouble("there is no window in front")
            tell(win, "_NET_WM_DESKTOP", aim, 2)
            wait(lambda: num(win, "_NET_WM_DESKTOP"), aim)
            id = win.id
            def back() -> None:
                d2 = display.Display()
                try:
                    w = d2.create_resource_object("window", id)
                    d2.screen().root.send_event(event.ClientMessage(window=w, client_type=d2.intern_atom("_NET_WM_DESKTOP"), data=(32, [now, 2, 0, 0, 0])), event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
                    d2.sync()
                finally:
                    d2.close()
            return back
        except (error.XError, error.ConnectionClosedError):
            raise Trouble("the desktop did not take that") from None
        finally:
            d.close()

    def _kde(self, to: str | int, carry: bool) -> Back | None:
        name, at, iface = "org.kde.KWin", "/VirtualDesktopManager", "org.kde.KWin.VirtualDesktopManager"
        all, now = sorted(self.bus.get(name, at, iface + ".desktops")), self.bus.get(name, at, iface + ".current")
        here = next((i for i, x in enumerate(all) if x[1] == now), 0)
        aim = self._aim(to, here, len(all))
        if carry:
            shortcut(self.bus, "kwin", f"Window to Desktop {aim + 1}")
            return None
        def put(id: str) -> None:
            self.bus.set(name, at, iface + ".current", "s", id)
        put(all[aim][1])
        if self.bus.get(name, at, iface + ".current") != all[aim][1]:
            raise Trouble("the workspace did not change")
        return None if aim == here else lambda: put(now)

    def _keys(self, to: str | int, carry: bool) -> Back | None:
        """GNOME on Wayland tells nobody about its workspaces, but it says which keys belong to them."""
        head = "move-to-workspace-" if carry else "switch-to-workspace-"
        names = [head + {"next": "right", "previous": "left"}.get(str(to), str(to))]
        if to in ("next", "previous"):
            names.append(head + {"next": "down", "previous": "up"}[str(to)])
        for n in names:
            if (s := settings("org.gnome.desktop.wm.keybindings", n)) and (keys := [k for k in map(combo, s.get_strv(n)) if k]):
                self.key(keys[0])
                return None
        first = settings("org.gnome.desktop.wm.keybindings", head + "1") if isinstance(to, int) else None      # GNOME has keys for the first one only: from there it is so many steps to the right
        right = settings("org.gnome.desktop.wm.keybindings", head + "right") if first else None
        one, on = ([k for k in map(combo, x.get_strv(head + n)) if k] if x else [] for x, n in ((first, "1"), (right, "right")))
        if one and on and to <= 20:
            self.key(one[0])
            for _ in range(to - 1):
                time.sleep(.05)
                self.key(on[0])
            return None
        raise Trouble(f"no keys are set for workspace {to}. You find them in Settings, Keyboard, Navigation")


def combo(accelerator: str) -> str:
    """<Super><Shift>Page_Down as the hands want it: super+shift+pagedown."""
    mods = [{"primary": "ctrl", "control": "ctrl", "ctrl": "ctrl", "super": "super", "meta": "super", "mod4": "super", "alt": "alt", "mod1": "alt", "shift": "shift"}.get(m.lower(), "?") for m in re.findall(r"<(\w+)>", accelerator)]
    key = re.sub(r"<\w+>", "", accelerator).lower()
    key = {"page_down": "pagedown", "page_up": "pageup", "next": "pagedown", "prior": "pageup", "return": "enter"}.get(key, key)
    return "" if "?" in mods or not key or key == "disabled" else "+".join(dict.fromkeys(mods + [key]))


def shortcut(bus: Bus, part: str, name: str) -> None:
    """One of Plasma's own commands, by its name. It says nothing if there is none of that name, so it is looked up first."""
    if name not in (bus.call("org.kde.kglobalaccel", "/component/" + part, "org.kde.kglobalaccel.Component.shortcutNames", start=False) or []):
        raise Refused("this version of Plasma does not know that", "org.freedesktop.DBus.Error.UnknownMethod")
    bus.call("org.kde.kglobalaccel", "/component/" + part, "org.kde.kglobalaccel.Component.invokeShortcut", "s", (name,), start=False)


def overview(bus: Bus, key: Callable[[str], None]) -> None:
    d = desk()
    try:
        if d in ("gnome", "budgie") and bus.has("org.gnome.Shell"):
            bus.set("org.gnome.Shell", "/org/gnome/Shell", "org.gnome.Shell.OverviewActive", "b", True)
            return
        if d == "kde":
            return shortcut(bus, "kwin", "Overview")
        if d == "cinnamon":
            bus.call("org.Cinnamon", "/org/Cinnamon", "org.Cinnamon.ShowOverview", start=False)
            return
    except Refused as e:
        if not e.absent:
            raise
    if d in ("gnome", "cinnamon", "kde"):
        key({"gnome": "super", "cinnamon": "ctrl+alt+down", "kde": "super+w"}[d])
    elif there("xfdashboard"):
        spawn("xfdashboard", "--toggle")
    else:
        raise Trouble("this desktop has no overview of all windows. Say “what is open” instead")


def show_desktop(bus: Bus, key: Callable[[str], None]) -> Back | None:
    if desk() == "kde":
        bus.call("org.kde.KWin", "/KWin", "org.kde.KWin.showDesktop", "b", (True,))
        return lambda: bus.call("org.kde.KWin", "/KWin", "org.kde.KWin.showDesktop", "b", (False,))
    if not on_wayland() and os.environ.get("DISPLAY"):
        return _bare(True)
    s = settings("org.gnome.desktop.wm.keybindings", "show-desktop") if desk() in ("gnome", "budgie") else None
    keys = [k for k in map(combo, s.get_strv("show-desktop")) if k] if s else []
    if not keys:
        raise Trouble("this desktop has no way to show what is under the windows")
    key(keys[0])
    return lambda: key(keys[0])


def _bare(on: bool) -> Back:
    from Xlib import X, display, error
    from Xlib.protocol import event
    try:
        d = display.Display()
    except (error.DisplayError, OSError):
        raise Trouble("I can't reach the desktop") from None
    try:
        root, a = d.screen().root, d.intern_atom("_NET_SHOWING_DESKTOP")
        root.send_event(event.ClientMessage(window=root, client_type=a, data=(32, [int(on), 0, 0, 0, 0])), event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
        for _ in range(25):
            p = root.get_full_property(a, X.AnyPropertyType)
            if p and len(p.value) and p.value[0] == int(on):
                return lambda: _bare(not on) and None
            time.sleep(.02)
        raise Trouble("this window manager cannot show the desktop")
    finally:
        d.close()
