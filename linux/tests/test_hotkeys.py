"""Which key is chosen, what is taken already, and the lines for a config file. What needs a display starts one of its own."""
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path, PurePosixPath
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from terp import hotkeys as h  # noqa: E402
from terp.core import Trouble  # noqa: E402


@pytest.mark.parametrize("said, key", [("<Primary><Alt>l", "ctrl+alt+l"), ("Ctrl + Alt + L", "ctrl+alt+l"), ("Mod1+Control+l", "ctrl+alt+l"), ("<Super>l", "super+l"), ("Meta+L", "super+l"),
                                       ("<Control><Alt>Return", "ctrl+alt+enter"), ("F6", "f6"), ("Mod4+Shift+space", "shift+super+space"), ("", ""), ("banana split", "")])
def test_one_way_to_write_it(said, key):
    assert h.norm(said) == key


class Way:
    """A desktop's way to take keys. `gone`: what other programs hold."""
    releases = True

    def __init__(self, gone=(), broken=False):
        self.gone, self.broken, self.bound, self.esc, self.closed = gone, broken, {}, None, False

    def bind(self, name, combo):
        if self.broken:
            raise RuntimeError("no such interface")
        if combo in self.gone:
            raise Trouble("another program uses that key already")
        self.bound[name] = combo
        return combo

    def escapes(self, fn): self.esc = fn
    def close(self): self.closed = True


def keys(way, busy=None):
    return h.Hotkeys(lambda: None, lambda: None, lambda: None, taken=lambda: busy or {}, way=way)


def test_the_usual_key():
    k = keys(Way())
    assert k.use() == "ctrl+alt+l" and k.note == "" and k.shown == "Ctrl+Alt+L" and k.releases and k.way.esc


def test_where_it_locks_the_screen():
    k = keys(Way(), {"ctrl+alt+l": "locks the screen"})
    assert k.use() == "ctrl+alt+space" and k.note == "Ctrl+Alt+L locks the screen. I use Ctrl+Alt+Space instead."


def test_taken_by_another_program():
    k = keys(Way(gone=("ctrl+alt+l", "ctrl+alt+space")))
    assert k.use("Ctrl+Alt+L") == "alt+super+space" and "taken by another program" in k.note


def test_the_users_own_choice():
    k = keys(Way())
    assert k.use("F9") == "f9" and k.use("nonsense key") == "ctrl+alt+l" and "is no key I know" in k.note


def test_changing_it_keeps_the_way():
    k = keys(Way())
    k.use()
    assert k.use("ctrl+alt+j") == "ctrl+alt+j" and k.way.bound == {"talk": "ctrl+alt+j"}


def test_nothing_works(monkeypatch):
    monkeypatch.setattr(h, "kind", lambda: "niri")
    k = keys(Way(broken=True))
    assert k.use() == "" and "No key could be set up" in k.note and "config.kdl" in k.note


def test_config_of_sway():
    text = "set $mod Mod4\nset $lock swaylock -f\nbindsym $mod+Return exec foot\n  bindsym --to-code Ctrl+Mod1+l exec $lock\nbindsym --release Print exec grim\n# bindsym F6 exec no\n"
    got = h.config_keys(text)
    assert got["super+enter"].startswith("is in use") and got["ctrl+alt+l"] == "locks the screen" or "in use" in got["ctrl+alt+l"]
    assert "print" in got and "f6" not in got


def test_kde(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    (tmp_path / "kglobalshortcutsrc").write_text("[ksmserver]\n_k_friendly_name=Session Management\nLock Session=Meta+L\\tCtrl+Alt+L\\tScreensaver,Meta+L\\tScreensaver,Lock Session\n[kwin]\nOverview=Meta+W,Meta+W,Toggle Overview\n")
    got = h.used("kde")
    assert got["ctrl+alt+l"] == got["super+l"] == "locks the screen" and "super+w" in got
    (tmp_path / "kglobalshortcutsrc").write_text("[terppilot]\n_k_friendly_name=TerpPilot\ntalk=Ctrl+Alt+L,none,Talk\n[kwin]\nOverview=Meta+W,Meta+W,Toggle Overview\n")
    got = h.used("kde")
    assert "ctrl+alt+l" not in got and "super+w" in got                 # what TerpPilot had last time does not stand in its own way


def fake(tmp_path, monkeypatch, name, out):
    f = tmp_path / name
    (tmp_path / (name + ".out")).write_text(out)
    f.write_text(f"#!/bin/sh\ncat '{tmp_path}/{name}.out'\n")
    f.chmod(0o700)
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")


def test_xfce(tmp_path, monkeypatch):
    fake(tmp_path, monkeypatch, "xfconf-query", "/commands/custom/<Primary><Alt>l    xflock4\n/commands/custom/override  true\n/xfwm4/custom/<Alt>F4  close_window_key\n")
    got = h.used("xfce")
    assert got["ctrl+alt+l"] == "locks the screen" and "alt+f4" in got


def test_gnome_and_cinnamon(tmp_path, monkeypatch):
    fake(tmp_path, monkeypatch, "gsettings", "org.x screensaver ['<Control><Alt>l', 'XF86ScreenSaver']\norg.x switch-input-source ['<Super>space']\norg.x empty @as []\norg.x custom-keybindings ['/org/gnome/x/custom0/']\n")
    for where in ("gnome", "cinnamon"):
        got = h.used(where)
        assert got["ctrl+alt+l"] == "locks the screen" and "super+space" in got and len(got) < 6


def test_omarchy_descriptions(tmp_path, monkeypatch):
    fake(tmp_path, monkeypatch, "hyprctl", json.dumps([
        {"modmask": 64, "key": "SPACE", "dispatcher": "__lua", "arg": "17", "description": "Omarchy   menu"},
        {"modmask": 8, "key": "SPACE", "dispatcher": "exec", "arg": "omarchy-dictation toggle", "description": "Toggle dictation"},
        {"modmask": 12, "key": "L", "dispatcher": "exec", "arg": "hyprlock", "description": "Good night"},
        {"modmask": 64, "key": "Q", "dispatcher": "exec", "arg": "app --private-data"},
    ]))
    got = h.used("hyprland")
    assert got["super+space"].endswith("(Omarchy menu)")
    assert got["alt+space"].endswith("(Toggle dictation)")
    assert got["ctrl+alt+l"] == "locks the screen"
    assert "private" not in got["super+q"]


def test_hyprland_manual_shortcut(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    hypr = tmp_path / "hypr"
    hypr.mkdir()
    for file in ("hyprland.lua", "bindings.lua"):
        (hypr / file).touch()
    fake(tmp_path, monkeypatch, "hyprctl", json.dumps([{"modmask": 12, "key": "L", "dispatcher": "exec", "arg": "hyprlock"}]))
    monkeypatch.setattr(h, "program", lambda: "terppilot")
    hint = h.advice("hyprland")
    assert "bindings.lua" in hint and "CTRL + ALT + space" in hint and "TerpPilot Talk" in hint


def test_hyprland_all_suggestions_taken(monkeypatch):
    busy = [(12, "L"), (12, "space"), (72, "space"), (12, "J"), (5, "F9")]
    monkeypatch.setattr(h, "_out", lambda args: json.dumps([dict(modmask=m, key=k) for m, k in busy]))
    hint = h.advice("hyprland")
    assert "All suggested shortcuts are in use" in hint and "hl.bind" not in hint and "bind =" not in hint


@pytest.mark.parametrize("bad", [None, {"modmask": "invalid", "key": "Q"}, {"modmask": 12, "key": "", "keycode": 46}])
def test_hyprland_partial_inventory(monkeypatch, bad):
    bindings = [
        bad,
        dict(modmask=12, key="L", dispatcher="exec", arg="hyprlock --private-data"),
        dict(modmask="12", key="space", dispatcher="exec", arg="app --private-data", description={"arg": "private"}),
        dict(modmask=64, key="Q", dispatcher="exec", arg="app --private-data", description="app --private-data"),
    ]
    monkeypatch.setattr(h, "_out", lambda args: json.dumps(bindings))
    monkeypatch.setattr(h, "hypr_config", lambda name: Path("bindings.lua"))
    monkeypatch.setattr(h, "program", lambda: "terppilot")
    got = h.used("hyprland")
    assert got["ctrl+alt+l"] == "locks the screen" and "ctrl+alt+space" in got
    assert "private" not in str(got)
    hint = h.advice("hyprland", "Alt+Ctrl+L")
    assert "couldn't check every Hyprland shortcut" in hint and "If Alt+Super+Space is free" in hint
    assert 'hl.bind("ALT + SUPER + space"' in hint and "TerpPilot Talk" in hint and "private" not in hint


@pytest.mark.parametrize("reply", ["", "private error", "null", "{}"])
def test_hyprland_unavailable_inventory(monkeypatch, reply):
    monkeypatch.setattr(h, "_out", lambda args: reply)
    monkeypatch.setattr(h, "hypr_config", lambda name: Path("hyprland.conf"))
    monkeypatch.setattr(h, "program", lambda: "terppilot")
    hint = h.advice("hyprland")
    assert "couldn't check Hyprland's shortcuts" in hint and "If Ctrl+Alt+L is free" in hint and "private" not in hint
    assert h.lines("hyprland", run="terppilot") == ["bind = CTRL ALT, l, exec, terppilot talk"]
    own = Path(h.__file__).resolve().parent.parent / "terppilot"
    line = f"bind = CTRL ALT, l, exec, {shlex.quote(str(own))} talk"
    assert hint.endswith(line)
    monkeypatch.setattr(h, "_out", lambda args: "[]")
    assert h.advice("hyprland") == f"Add this line to hyprland.conf: {line}"


def test_hyprland_launcher_path(tmp_path, monkeypatch):
    import shlex
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    (tmp_path / "hypr").mkdir()
    (tmp_path / "hypr/hyprland.lua").touch()
    exe = "/opt/Terp's café/$user/terppilot"
    monkeypatch.setattr(h.shutil, "which", lambda name: exe)
    line, = h.lines("hyprland", run=exe)
    assert json.dumps(shlex.quote(exe) + " talk", ensure_ascii=False) in line
    # A different installation discovered on PATH must not win by default.
    default, = h.lines("hyprland")
    own = Path(h.__file__).resolve().parent.parent / "terppilot"
    assert json.dumps(shlex.quote(str(own)) + " talk", ensure_ascii=False) in default
    assert default != line


def test_hyprland(tmp_path, monkeypatch):
    fake(tmp_path, monkeypatch, "hyprctl", json.dumps([
        dict(modmask=12, key="L", dispatcher="exec", arg="hyprlock"),
        dict(modmask=64, key="Q", dispatcher="killactive", arg=""),
        dict(modmask=12, key="space", dispatcher="HL.Dispatcher(event)", arg="42", description="terppilot-talk-down"),
    ]))
    got = h.used("hyprland")
    assert got["ctrl+alt+l"] == "locks the screen" and "super+q" in got and "ctrl+alt+space" not in got


@pytest.mark.parametrize("lua", (False, True))
def test_hyprkeys_bind_and_unbind(monkeypatch, lua):
    said, bindings = [], []
    monkeypatch.setattr(h, "_out", lambda args: json.dumps(bindings))

    def say(self, *args):
        said.append(args)
        if lua:
            return args[0] == "eval"
        return args[0] == "keyword"

    monkeypatch.setattr(h.HyprKeys, "_listen", lambda self: setattr(self, "sock", object()))
    monkeypatch.setattr(h.HyprKeys, "_say", say)
    k = h.HyprKeys(lambda name, down: None)
    assert k.bind("talk", "ctrl+alt+l") == "ctrl+alt+l"
    assert k.lua is lua
    tag = k.bound["talk"][3]
    if lua:
        assert any(a[0] == "eval" and f'hl.bind("CTRL + ALT + l", hl.dsp.event("{tag}-down")' in a[1] and f'description = "{tag}-down"' in a[1] for a in said)
        assert any(a[0] == "eval" and "release = true, transparent = true" in a[1] and f'description = "{tag}-up"' in a[1] for a in said)
    else:
        assert ("keyword", "bind", f"CTRL ALT, l, event, {tag}-down") in said
    bindings.append(dict(key="l", modmask=12, dispatcher="HL.Dispatcher(event)", description=tag + "-down") if lua else
                    dict(key="l", modmask=12, dispatcher="event", arg=tag + "-down"))
    k.unbind("talk")
    if lua:
        assert said[-1] == ("eval", 'hl.unbind("CTRL + ALT + l")')
    else:
        assert said[-1] == ("keyword", "unbind", "CTRL ALT, l")


@pytest.mark.parametrize("lua", (False, True))
def test_hyprkeys_clears_stale_binds(monkeypatch, lua):
    said = []

    def say(self, *args):
        said.append(args)
        return args[0] == ("eval" if lua else "keyword")

    monkeypatch.setattr(h.HyprKeys, "_listen", lambda self: setattr(self, "sock", object()))
    monkeypatch.setattr(h.HyprKeys, "_say", say)
    old = dict(key="l", modmask=12, dispatcher="HL.Dispatcher(event)", description="terppilot-talk-up") if lua else dict(key="l", modmask=12, dispatcher="event", arg="terppilot-talk-down")
    monkeypatch.setattr(h, "_out", lambda args: json.dumps([old, old]))
    k = h.HyprKeys(lambda name, down: None)
    assert k.bind("talk", "ctrl+alt+l") == "ctrl+alt+l"
    if lua:
        unbind_idx = said.index(("eval", 'hl.unbind("CTRL + ALT + l")'))
        bind_idx = next(i for i, a in enumerate(said) if a[0] == "eval" and "hl.bind(" in a[1])
        assert unbind_idx < bind_idx
    else:
        unbind_idx = said.index(("keyword", "unbind", "CTRL ALT, l"))
        bind_idx = said.index(("keyword", "bind", f'CTRL ALT, l, event, {k.bound["talk"][3]}-down'))
        assert unbind_idx < bind_idx


def test_hyprkeys_recheck_ownership_before_lua_fallback(monkeypatch):
    bindings = [dict(key="l", modmask=12, dispatcher="event", arg="terppilot-talk-down")]
    monkeypatch.setattr(h, "_out", lambda args: json.dumps(bindings))
    k = h.HyprKeys(lambda *args: pytest.fail("a rejected shortcut started Talk"))
    monkeypatch.setattr(k, "_listen", lambda: None)

    def failed(*args):
        assert args == ("keyword", "unbind", "CTRL ALT, l")
        bindings.append(dict(key="l", modmask=12, dispatcher="exec", arg="hyprlock"))
        return False

    monkeypatch.setattr(k, "_say", failed)
    with pytest.raises(Trouble, match="another program"):
        k.bind("talk", "ctrl+alt+l")
    assert not k.bound


def test_hyprkeys_does_not_clear_another_shortcut(monkeypatch):
    calls = []
    old = dict(key="l", modmask=12, dispatcher="event", arg="terppilot-talk-down")
    bindings = [old]
    monkeypatch.setattr(h, "_out", lambda args: json.dumps(bindings))
    k = h.HyprKeys(lambda *args: None)
    k.sock = object()
    monkeypatch.setattr(k, "_say", lambda *args: calls.append(args) or True)
    k.bind("talk", "ctrl+alt+space")
    assert [c[1] for c in calls] == ["bind", "bindrt"]
    bindings.append(dict(key="space", modmask=12, dispatcher="exec", arg="hyprlock", description="terppilot-talk-down"))
    k.unbind("talk")                          # the user reloaded their own config
    bindings.append(dict(old, key="space"))
    with pytest.raises(Trouble, match="another program"):
        k.bind("talk", "ctrl+alt+space")
    assert len(calls) == 2


@pytest.mark.parametrize("lua", (False, True))
def test_hyprkeys_release_failure_rolls_back(monkeypatch, lua):
    monkeypatch.setattr(h.secrets, "token_hex", lambda _: "0123456789abcdef")
    down = "terppilot-talk-0123456789abcdef-down"
    partial = dict(key="l", modmask=12, dispatcher="HL.Dispatcher(event)", description=down) if lua else dict(key="l", modmask=12, dispatcher="event", arg=down)
    monkeypatch.setattr(h, "_out", lambda args: json.dumps([partial] if calls else []))
    k = h.HyprKeys(lambda *args: pytest.fail("the rejected key started Talk"))
    k.sock, k.lua = object(), lua
    calls = []
    monkeypatch.setattr(k, "_say", lambda *args: calls.append(args) or len(calls) != 2)
    with pytest.raises(Trouble, match="release"):
        k.bind("talk", "ctrl+alt+l")
    assert not k.bound and len(calls) == 3
    k._event("custom>>" + down)
    assert calls[-1] == (("eval", 'hl.unbind("CTRL + ALT + l")') if lua else ("keyword", "unbind", "CTRL ALT, l"))


def lua_binds(dispatcher, key="l", mask=12, tag="terppilot-talk"):
    """The fields used from hyprctl binds -j. The arg is a Lua registry index."""
    return [dict(key=key, modmask=mask, submap="", dispatcher=dispatcher, arg=str(42 + i), release=bool(i),
                 has_description=True, description=tag + "-" + suffix) for i, suffix in enumerate(("down", "up"))]


@pytest.mark.parametrize("mask", ["12", "invalid", None])
def test_hyprkeys_shared_key_in_partial_inventory(monkeypatch, mask):
    tag = "terppilot-talk-0123456789abcdef"
    bindings = lua_binds("HL.Dispatcher(event)", tag=tag)
    bindings.append(dict(key="L", modmask=mask, dispatcher="exec", arg="hyprlock"))
    monkeypatch.setattr(h, "_out", lambda args: json.dumps(bindings))
    k = h.HyprKeys(lambda *_: None)
    k.sock = object()
    k.bound["talk"] = (True, "CTRL + ALT + l", "ctrl+alt+l", tag)
    monkeypatch.setattr(k, "_say", lambda *args: pytest.fail("modified a possibly shared shortcut"))
    k.unbind("talk")
    assert not k.bound
    with pytest.raises(Trouble):
        k.bind("talk", "ctrl+alt+l")


def test_hyprkeys_string_masks_still_identify_own_pair(monkeypatch):
    tag = "terppilot-talk-0123456789abcdef"
    bindings = lua_binds("HL.Dispatcher(event)", tag=tag, mask="12")
    bindings.append(dict(key="L", modmask="64", dispatcher="exec", arg="hyprlock"))
    monkeypatch.setattr(h, "_out", lambda args: json.dumps(bindings))
    k = h.HyprKeys(lambda *_: None)
    k.bound["talk"] = (True, "CTRL + ALT + l", "ctrl+alt+l", tag)
    assert k.current()


@pytest.mark.parametrize("version, dispatcher", [("0.55.0", "__lua"), ("0.56.2", "__lua"), ("0.57.2", "HL.Dispatcher(event)")])
def test_hyprkeys_lua_rebind_and_close(monkeypatch, version, dispatcher):
    calls, bindings = [], lua_binds(dispatcher)

    def read(args):
        assert args in (["hyprctl", "version", "-j"], ["hyprctl", "binds", "-j"])
        return json.dumps({"version": version} if args[1] == "version" else bindings)

    monkeypatch.setattr(h, "_out", read)
    k = h.HyprKeys(lambda *_: None)
    monkeypatch.setattr(k, "_listen", lambda: None)
    monkeypatch.setattr(k, "_say", lambda *args: calls.append(args) or args[0] == "eval")
    k.early_lua = k._early_lua()
    assert h.used("hyprland") == {}
    k.bind("talk", "ctrl+alt+l")
    tag = k.bound["talk"][3]
    bindings[:] = lua_binds(dispatcher, tag=tag)
    assert k.current() and h.used("hyprland") == {}
    assert [a for a in calls if a[0] == "eval"][0] == ("eval", 'hl.unbind("CTRL + ALT + l")')
    assert k.early_lua == (dispatcher == "__lua")
    if k.early_lua:
        pair = calls[-1][1]
        assert pair.count('hl.bind("CTRL + ALT + l"') == 2
        assert "on_release, { release = true, transparent = true, non_consuming = true, ignore_mods = true" in pair
        assert f'on_press, {{ description = "{tag}-down" }}' in pair
        assert "up:set_enabled(false)" in pair and "up:set_enabled(true)" in pair
    else:
        assert "ignore_mods" not in calls[-1][1] and "hl.dsp.event" in calls[-1][1]
    before = len(calls)
    k.bind("talk", "f9")
    assert calls[before] == ("eval", 'hl.unbind("CTRL + ALT + l")')
    bindings[:] = lua_binds(dispatcher, "F9", 0, k.bound["talk"][3])
    k.close()
    assert calls[-1] == ("eval", 'hl.unbind("F9")')
    assert not k.bound


@pytest.mark.parametrize("other", [dict(description="terppilot-talk-down-other"), dict(arg="not a reference"),
                                   dict(release=True), dict(submap="special"), dict(dispatcher="exec")])
def test_hyprkeys_early_lua_shared_shortcut(monkeypatch, other):
    bindings = lua_binds("__lua")
    bindings.append(dict(bindings[0], **other))
    monkeypatch.setattr(h, "_out", lambda args: json.dumps(bindings))
    k = h.HyprKeys(lambda *_: None)
    k.sock = object()
    monkeypatch.setattr(k, "_say", lambda *args: pytest.fail("shared shortcut was modified"))
    assert "ctrl+alt+l" in h.used("hyprland")
    with pytest.raises(Trouble, match="another program"):
        k.bind("talk", "ctrl+alt+l")


def test_hyprkeys_early_lua_keeps_reassigned_key_on_failure(monkeypatch):
    calls = []
    reassigned = lua_binds("__lua") + [dict(key="l", modmask=12, dispatcher="exec", arg="hyprlock")]
    monkeypatch.setattr(h, "_out", lambda args: json.dumps(reassigned if calls else []))
    k = h.HyprKeys(lambda *_: None)
    k.sock, k.early_lua, k.lua = object(), True, True
    monkeypatch.setattr(k, "_say", lambda *args: calls.append(args) or False)
    with pytest.raises(Trouble):
        k.bind("talk", "ctrl+alt+l")
    assert len(calls) == 1 and not k.bound


@pytest.mark.parametrize("shared", [True, False])
def test_hyprkeys_retired_pair_cannot_open_talk(monkeypatch, shared):
    bindings, events, calls = [], [], []
    monkeypatch.setattr(h, "_out", lambda args: json.dumps(bindings))
    k = h.HyprKeys(lambda name, down: events.append(down))
    k.lua = True
    monkeypatch.setattr(k, "_listen", lambda: None)
    monkeypatch.setattr(k, "_say", lambda command, chunk: calls.append(chunk) or "hl.unbind" not in chunk)
    k.bind("talk", "ctrl+alt+l")
    old = k.bound["talk"][3]
    bindings[:] = lua_binds("HL.Dispatcher(event)", tag=old)
    if shared:
        bindings.append(dict(key="l", modmask=12, dispatcher="exec", arg="hyprlock", release=True))
    k._event("custom>>terppilot-talk-down")        # a leftover from the old version
    k._event(f"custom>>{old}-down")
    k._event(f"custom>>{old}-down")
    assert events == [True]
    k.bind("talk", "f9")
    assert events == [True, False]
    assert sum("hl.unbind" in cmd for cmd in calls) == (0 if shared else 1)
    new = k.bound["talk"][3]
    assert new != old
    for tag, edge in ((old, "down"), (new, "up"), (new, "down"), (old, "up"), (new, "up")):
        k._event(f"custom>>{tag}-{edge}")
    assert events == [True, False, True, False]
    k.close()
    k._event(f"custom>>{new}-down")
    assert events == [True, False, True, False]


@pytest.mark.parametrize("lua", [False, True])
def test_hyprkeys_reload(monkeypatch, lua):
    bindings, events, calls = [], [], []
    monkeypatch.setattr(h, "_out", lambda args: json.dumps(bindings))
    k = h.HyprKeys(lambda name, down: events.append(down))
    monkeypatch.setattr(k, "_listen", lambda: None)
    keys_ = keys(k)
    keys_.changed = lambda: events.append(keys_.shown)
    keys_.cancel = lambda: events.append("cancel")

    def say(*cmd):
        calls.append(cmd)
        k._event("configreloaded>>")           # a notification during registration must not recurse
        return cmd[0] == ("eval" if lua else "keyword")

    def installed(tag):
        pair = lua_binds("HL.Dispatcher(event)", "F9", 0, tag)
        return pair if lua else [dict(b, dispatcher="event", arg=b["description"]) for b in pair]

    monkeypatch.setattr(k, "_say", say)
    assert keys_.use("f9") == "f9"
    old = k.bound["talk"][3]
    k._event(f"custom>>{old}-down")
    k._event("configreloaded>>")               # the config wiped both runtime bindings
    new = k.bound["talk"][3]
    assert new != old and events == [True, "cancel", "F9"]
    bindings[:] = installed(new)
    count = len(calls)
    k._event("configreloaded>>")
    k._event(f"custom>>{old}-down")
    assert len(calls) == count and events == [True, "cancel", "F9"]
    k._event(f"custom>>{new}-down")
    k._event(f"custom>>{new}-up")
    assert events[-2:] == [True, False]
    bindings.append(dict(key="F9", modmask=0, dispatcher="exec", arg="hyprlock"))
    k._event("configreloaded>>")
    assert keys_.combo == "ctrl+alt+l" and events[-1] == "Ctrl+Alt+L"
    assert not any("unbind" in str(cmd) for cmd in calls)
    k._event(f"custom>>{new}-down")
    assert events[-1] == "Ctrl+Alt+L"
    fallback = k.bound["talk"][3]
    bindings.append(dict(key="l", modmask=12, dispatcher="exec", arg="other"))
    keys_.taken = lambda: dict.fromkeys(h.CHOICES, "taken")
    monkeypatch.setattr(h, "advice", lambda *args: "choose a free key")
    k._event("configreloaded>>")
    assert events[-1] == "" and not k.bound and not keys_.shown
    k._event(f"custom>>{fallback}-down")
    assert events[-1] == "" and not any("unbind" in str(cmd) for cmd in calls)
    bindings.clear()
    k._event("configreloaded>>")
    assert events[-1] == "F9" and k.bound["talk"][3] != old
    reload_keys = k.reload
    keys_.close()
    count = len(calls)
    reload_keys()
    assert keys_.use("f9") == ""
    assert len(calls) == count and not k.bound


@pytest.mark.parametrize("ending", ["retire", "reload", "lost", "reopen", "cli"])
def test_hyprkeys_discard_only_the_owned_hold(monkeypatch, ending):
    from types import SimpleNamespace

    from terp.app import Assistant
    from terp.wiring import Parts

    bindings, calls, removals = [], [], []

    def say(self, *cmd):
        if cmd[:2] == ("keyword", "unbind"):
            removals.append(cmd)
            bindings.clear()
            self._event("configreloaded>>")   # our own change must not bind again
        return cmd[0] == "keyword"

    monkeypatch.setattr(h, "kind", lambda: "hyprland")
    monkeypatch.setattr(h, "_out", lambda args: json.dumps(bindings))
    monkeypatch.setattr(h.Hotkeys, "_tries", lambda self: [h.HyprKeys(self._on)])
    monkeypatch.setattr(h.HyprKeys, "_listen", lambda self: None)
    monkeypatch.setattr(h.HyprKeys, "_say", say)
    voice = SimpleNamespace(start=lambda: calls.append("start"), stop=lambda: calls.append("stop"),
                            press=lambda: calls.append("press"), release=lambda: calls.append("release"))
    parts = SimpleNamespace(settings=dict(ready=True, ears="local", hotkey="ctrl+alt+l"),
                            services=None, pilot=None, voice=voice, deaf=lambda: "",
                            later=lambda fn: None, brains=SimpleNamespace(warm=lambda: None))
    app = parts.app = Assistant(parts)
    parts.keys = Parts._keys(parts)
    way = parts.keys.way
    tag = way.bound["talk"][3]

    def drain():
        while not app._line.empty():
            fn, args, kw = app._line.get_nowait()
            fn(*args, **kw)

    if ending == "cli":
        app.key(True)                        # the keyboard press below will be ignored
    way._event(f"custom>>{tag}-down")
    way._event(f"custom>>{tag}-down")         # immediate duplicate
    drain()
    assert calls == ["start", "press"] and app.is_down
    app.dictating, app.partial, app.held_final = True, "unfinished", ("one more", 0)
    if ending == "reopen":
        app.hang_up()
        app.talk()
    if ending == "lost":
        way.pressed -= 1                     # Hyprland 0.54: Ctrl came up first, no L-up
        way._event(f"custom>>{tag}-down")
        way._event(f"custom>>{tag}-up")
    elif ending == "reload":
        bindings[:] = [dict(key="l", modmask=12, dispatcher="event", arg=f"{tag}-{edge}", release=edge == "up")
                       for edge in ("down", "up")]
        assert way.current()
        way._event("configreloaded>>")       # a pair can survive even if the release did not
        assert len(removals) == 1 and way.bound["talk"][3] != tag
        way._event(f"custom>>{tag}-down")
        way._event(f"custom>>{tag}-up")
    else:
        way.unbind("talk")
    drain()
    assert not way.held
    if ending == "cli":
        assert app.open and app.is_down and app.pushing and app.partial == "unfinished"
        assert calls == ["start", "press"]
        app.key(False)
        drain()
        assert calls[-1] == "release"
        return
    assert not app.is_down and not app.pushing and not app.partial
    assert not app.dictating and app.held_final is None
    if ending == "reopen":
        assert app.open and calls == ["start", "press", "stop", "start"]
        return
    assert not app.open and calls == ["start", "press", "stop"]
    if ending in ("lost", "reload"):
        fresh = way.bound["talk"][3]
        for expected in (True, False):        # the next two taps open and hang up
            way._event(f"custom>>{fresh}-down")
            way._event(f"custom>>{fresh}-up")
            drain()
            assert app.open is expected
        assert calls[3:] == ["start", "press", "release", "stop"]


def test_lines_for_a_config_file(tmp_path, monkeypatch):
    monkeypatch.setattr(h, "_out", lambda args: "[]")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert h.lines("sway", "ctrl+alt+l", "terppilot") == ["bindsym Ctrl+Mod1+l exec terppilot talk"]
    assert h.lines("i3", "ctrl+alt+space", "terppilot") == ["bindsym Ctrl+Mod1+space exec --no-startup-id terppilot talk"]
    assert h.lines("hyprland", "super+alt+space", "terppilot") == ["bind = SUPER ALT, space, exec, terppilot talk"]
    assert "hyprland.conf" in h.advice("hyprland")
    assert "Custom Shortcuts" in h.advice("gnome")
    hypr = tmp_path / "hypr"
    hypr.mkdir()
    (hypr / "hyprland.lua").write_text("")
    assert h.lines("hyprland", "super+alt+space", "terppilot") == ['hl.bind("SUPER + ALT + space", hl.dsp.exec_cmd("terppilot talk"), { description = "TerpPilot Talk" })']
    assert str(hypr / "hyprland.lua") in h.advice("hyprland")
    (hypr / "bindings.lua").write_text("")
    (hypr / "hyprland.conf").write_text("")             # left over after migration
    assert str(hypr / "bindings.lua") in h.advice("hyprland")


def test_login_hint_hyprland(tmp_path, monkeypatch):
    from terp import login
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.delenv("SWAYSOCK", raising=False)
    monkeypatch.setenv("HYPRLAND_INSTANCE_SIGNATURE", "sig")
    launcher = Path(__file__).resolve().parents[1] / "terppilot"
    command = shlex.join([str(launcher), "--quiet"])
    if any(c in str(launcher) for c in "$#,\\"):
        assert "symlink" in login.hint() and "exec-once" not in login.hint()
    else:
        assert "hyprland.conf: exec-once = " + command in login.hint()
    hypr = tmp_path / "hypr"
    hypr.mkdir()
    (hypr / "hyprland.lua").write_text("")
    once = f'hl.on("hyprland.start", function() hl.exec_cmd({json.dumps(command, ensure_ascii=False)}) end)'
    assert str(hypr / "hyprland.lua") + ": " + once in login.hint()
    (hypr / "autostart.lua").write_text("")
    assert str(hypr / "autostart.lua") + ": " + once in login.hint()


@pytest.mark.parametrize("lua", [True, False])
@pytest.mark.parametrize("folder,found", [
    ("/opt/My Projects/TerpPilot/linux", None),
    ("/usr/share/terppilot", "/other/bin/terppilot"),
    ("/work/Ada's \"棋\" folder", "/other/bin/terppilot"),
    ("/work/$HOME", "/other/bin/terppilot"),
    ("/work/#archive", None),
    ("/work/line\nbreak", None),
    ("/missing", "/other/bin/terppilot"),
    ("/replaced", "/other/bin/terppilot"),
])
def test_hyprland_hints_use_only_this_installation(monkeypatch, lua, folder, found):
    from terp import login
    launcher = folder + "/terppilot"

    class Files(PurePosixPath):
        def resolve(self): return self
        def is_symlink(self): return folder == "/replaced"
        def is_file(self):
            return folder != "/missing" if str(self) == launcher else lua and self.suffix == ".lua"

    env = dict(HYPRLAND_INSTANCE_SIGNATURE="test", XDG_CONFIG_HOME="/config")
    monkeypatch.setattr(login, "os", SimpleNamespace(environ=env, X_OK=os.X_OK, access=lambda path, mode: str(path) == launcher))
    monkeypatch.setattr(login, "Path", Files)
    monkeypatch.setattr(login, "__file__", folder + "/terp/login.py")
    monkeypatch.setattr(h, "shutil", SimpleNamespace(which=lambda name: found))
    key, startup = h.advice("hyprland"), login.hint()
    assert "/other/bin" not in key + startup
    if folder in ("/missing", "/replaced") or "\n" in folder or not lua and ("$" in folder or "#" in folder):
        assert not h.lines("hyprland")
        assert "symlink" in key and "talk" in key and "symlink" in startup and "--quiet" in startup
        assert "exec" not in key + startup and folder not in key + startup
        return
    if lua:
        assert "bindings.lua: hl.bind(" in key and "autostart.lua: hl.on(" in startup
        assert "\\u" not in key + startup  # JSON's Unicode escapes aren't Lua strings
        commands = [json.JSONDecoder().raw_decode(line.split("exec_cmd(", 1)[1])[0] for line in (key, startup)]
    else:
        commands = [key.split(", exec, ")[1], startup.split("exec-once = ")[1]]
    for command, action in zip(commands, ("talk", "--quiet")):
        assert shlex.split(command) == [launcher, action]
        if "$" in folder:
            assert command.startswith("'" + launcher + "'")  # no shell expansion


# ---- real desktops ----

@pytest.mark.skipif(not shutil.which("Xvfb"), reason="needs Xvfb")
def test_x11(tmp_path, monkeypatch):
    xtest = pytest.importorskip("Xlib.ext.xtest")
    from Xlib import X, display
    r, w = os.pipe()
    p = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", "640x480x24", "-nolisten", "tcp"], pass_fds=(w,), stderr=subprocess.DEVNULL)
    try:
        monkeypatch.setenv("DISPLAY", ":" + os.read(r, 20).decode().strip())
        monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
        got = []
        k = h.Hotkeys(lambda: got.append("down"), lambda: got.append("up"), lambda: got.append("escape"), taken=lambda: {})
        assert k.use() == "ctrl+alt+l" and k.name == "XKeys", k.why
        d = display.Display()

        def press(*names):
            codes = [d.keysym_to_keycode(n) for n in names]
            for c in codes:
                xtest.fake_input(d, X.KeyPress, c)
            for c in reversed(codes):
                xtest.fake_input(d, X.KeyRelease, c)
            d.sync()
            time.sleep(.15)
        press(0xffe3, 0xffe9, ord("l"))
        assert got == ["down", "up"]
        press(0xff1b), press(0xff1b)
        assert got.count("escape") == 2
        assert k.use("f9") == "f9"
        got.clear()
        press(0xffe3, 0xffe9, ord("l"))
        assert got == []
        press(0xffc6)
        assert got == ["down", "up"]
        other = h.Hotkeys(lambda: None, lambda: None, taken=lambda: {})
        assert other.use("f9") == "ctrl+alt+l" and "taken by another program" in other.note
        other.close(), k.close(), d.close()
    finally:
        p.terminate()
        p.wait(5)


@pytest.mark.skipif(not (shutil.which("sway") and shutil.which("wtype")), reason="needs sway and wtype")
def test_sway(tmp_path, monkeypatch):
    run = tmp_path / "run"
    run.mkdir(mode=0o700)
    (tmp_path / "config").write_text("bindsym Ctrl+Mod1+l exec swaylock\n")
    env = dict(os.environ, XDG_RUNTIME_DIR=str(run), WLR_BACKENDS="headless", WLR_RENDERER="pixman", WLR_LIBINPUT_NO_DEVICES="1")
    env.pop("WAYLAND_DISPLAY", None), env.pop("DISPLAY", None)
    p = subprocess.Popen(["sway", "-c", str(tmp_path / "config"), "--unsupported-gpu"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            socks, ways = list(run.glob("sway-ipc.*.sock")), [f for f in run.glob("wayland-*") if f.suffix != ".lock"]
            if socks and ways:
                break
            time.sleep(.1)
        else:
            pytest.skip("sway does not start here")
        for n, v in dict(XDG_RUNTIME_DIR=str(run), SWAYSOCK=str(socks[0]), WAYLAND_DISPLAY=ways[0].name).items():
            monkeypatch.setenv(n, v)
        got = []
        k = h.Hotkeys(lambda: got.append("down"), lambda: got.append("up"))
        assert k.use() == "ctrl+alt+space" and k.name == "SwayKeys" and "locks the screen" in k.note, (k.note, k.why)
        time.sleep(.3)
        subprocess.run(["wtype", "-M", "ctrl", "-M", "alt", "-P", "space", "-s", "300", "-p", "space", "-m", "alt", "-m", "ctrl"], timeout=10, check=True)
        time.sleep(.4)
        assert got == ["down", "up"]
        k.close()
        got.clear()
        subprocess.run(["wtype", "-M", "ctrl", "-M", "alt", "-k", "space", "-m", "alt", "-m", "ctrl"], timeout=10, check=True)
        time.sleep(.3)
        assert got == []
    finally:
        p.terminate()
        p.wait(5)


def test_long_hold_with_zero_argument_release():
    from types import SimpleNamespace
    from terp.app import Assistant

    calls = []
    voice = SimpleNamespace(start=lambda: calls.append("start"), press=lambda: calls.append("press"),
                            release=lambda: calls.append("release"), stop=lambda: calls.append("stop"))
    app = Assistant(SimpleNamespace(settings={"ready": True}, services=None, pilot=None, voice=voice,
                                    deaf=lambda: "", later=lambda fn: None, brains=SimpleNamespace(warm=lambda: None)))
    source = object()
    app._key_down(source)
    app.pressed -= 1
    app._key_up(source)
    app._key_up(source)
    assert app.settling and calls == ["start", "press", "release"]
    app.released -= 1
    app._tick()
    assert not app.open and calls == ["start", "press", "release", "stop"]
