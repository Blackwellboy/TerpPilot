"""Give the generated shortcuts to Hyprland's own Lua validator, without starting a desktop."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import hotkeys  # noqa: E402


def shortcuts() -> str:
    """Only the socket and IPC are replaced. The config uses the app's exact Lua."""
    calls = []

    def record(*args):
        if args[0] != "eval":
            return False
        calls.append(args[1])
        return True

    keys = hotkeys.HyprKeys(lambda *_: None)
    keys.lua = True
    pair = ["terppilot-talk-0123456789abcdef-" + edge for edge in ("down", "up")]
    with patch.object(keys, "_listen"), patch.object(keys, "_say", record), patch.object(keys, "_ours", side_effect=([], pair, [], pair)), \
            patch.object(hotkeys.secrets, "token_hex", return_value="0123456789abcdef"):
        for _ in range(2):
            keys.bind("talk", "ctrl+alt+l")
            keys.unbind("talk")
    assert len(calls) == 6 and calls[:3] == calls[3:], calls
    down, up, remove = calls[:3]
    return f"""for i = 1, 2 do
    local down = {down}
    local up = {up}
    assert(down.enabled and up.enabled, "disabled key")
    assert(down.handler == "HL.Dispatcher(event)" and up.handler == down.handler, "event dispatcher")
    assert(down.modmask == 12 and down.key:lower() == "l", "wrong key")
    assert(down.description == "{pair[0]}" and up.description == "{pair[1]}", "ownership")
    assert(not down.release and up.release and up.transparent, "release flags")
    {remove}
    assert(down.enabled == nil and up.enabled == nil, "shortcut not removed")
end
"""


def first_lua_shortcuts() -> str:
    """Exercise the 0.55/0.56 callbacks against real bindings, without a desktop."""
    calls = []

    def record(command, chunk):
        assert command == "eval"
        calls.append(chunk)
        return True

    keys = hotkeys.HyprKeys(lambda *_: None)
    keys.lua = keys.early_lua = True
    events = ["terppilot-talk-0123456789abcdef-" + edge for edge in ("down", "up")]
    with patch.object(keys, "_listen"), patch.object(keys, "_say", record), patch.object(keys, "_ours", side_effect=([], events)), \
            patch.object(hotkeys.secrets, "token_hex", return_value="0123456789abcdef"):
        keys.bind("talk", "ctrl+alt+l")
        keys.unbind("talk")
    pair, remove = calls
    return f"""for i = 1, 2 do
    local sent = {{}}
    local hl = setmetatable({{ dispatch = function(event) sent[#sent + 1] = event end }}, {{ __index = hl }})
    {pair}
    assert(down.enabled and not up.enabled, "only the exact press starts armed")
    assert(up.release and up.ignore_mods and up.transparent and up.non_consuming, "modifier release flags")
    assert(down.modmask == 12 and down.key:lower() == "l", "wrong press combination")
    assert(down.description == "{events[0]}" and up.description == "{events[1]}", "ownership")
    on_release()
    assert(#sent == 0, "unrelated release")
    on_press()
    assert(#sent == 1 and up.enabled, "down must arm the release")
    on_release()
    on_release()
    assert(#sent == 2 and not up.enabled, "expected one release")
    {remove}
    assert(down.enabled == nil and up.enabled == nil, "callback shortcut not removed")
end
"""


def verify():
    with tempfile.TemporaryDirectory(prefix="terppilot-hypr-") as name:
        home = Path(name)
        (home / "run").mkdir(mode=0o700)
        (home / ".config").mkdir(mode=0o700)
        env = dict(HOME=name, USER=os.environ.get("USER", "nobody"), PATH="/usr/bin:/bin",
                   XDG_RUNTIME_DIR=str(home / "run"), XDG_CONFIG_HOME=str(home / ".config"))
        cfg = home / "hyprland.lua"
        good = shortcuts() + first_lua_shortcuts()
        for expected, text in [(0, good), (1, good + 'assert(false, "negative control")\n')]:
            cfg.write_text(text, encoding="utf-8")
            result = subprocess.run(["Hyprland", "--verify-config", "--config", str(cfg)], env=env, cwd=home,
                                    stdin=subprocess.DEVNULL, timeout=15, capture_output=True, text=True)
            print(f"Hyprland returned {result.returncode}, expected {expected}")
            if result.returncode != expected:
                raise RuntimeError((result.stdout + result.stderr)[-3000:])


if __name__ == "__main__":
    verify()
