"""install.sh, remove.sh, update.sh and the launcher, with a home of their own. No package manager and no download is ever really started: stand-ins write down what they were told."""
import errno
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

TOP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOP))
OS = {"apt": 'ID=ubuntu\nID_LIKE=debian\nPRETTY_NAME="Ubuntu 24.04"\n', "dnf": 'ID=fedora\nPRETTY_NAME="Fedora Linux 43"\n', "pacman": 'ID=endeavouros\nID_LIKE=arch\nPRETTY_NAME="EndeavourOS"\n',
      "zypper": 'ID="opensuse-tumbleweed"\nID_LIKE="opensuse suse"\nPRETTY_NAME="openSUSE Tumbleweed"\n', "apk": 'ID=alpine\nPRETTY_NAME="Alpine Linux"\n', "nix": 'ID=nixos\nPRETTY_NAME="NixOS 25.11"\n', "": 'ID=mystery\nPRETTY_NAME="Mystery OS"\n'}
KNOWN = {"apt": 'case "$1 $2" in "apt-cache policy") echo "$3:"; echo "  Candidate: 1.0";; esac'}


@pytest.fixture
def pc(tmp_path):
    """A PC with nothing on it but a shell and Python without the desktop's libraries. pc(manager, *words) runs install.sh there."""
    root, bin_, home = tmp_path / "root", tmp_path / "bin", tmp_path / "home with a space"
    for d in (root / "etc", root / "run", root / "usr/bin", bin_, home):
        d.mkdir(parents=True)
    log = tmp_path / "log"
    for x in "bash sh sed grep head tail cat tr sort uname readlink dirname basename timeout mkdir chmod cp rm ln mv env id printf diff touch find sleep".split():
        if at := shutil.which(x):
            (bin_ / x).symlink_to(at)

    def stand_in(name, body=":"):
        f = bin_ / name
        f.write_text(f'#!/bin/bash\necho "{name} $*" >>{str(log)!r}\n{body}\n')
        f.chmod(0o755)

    def run(manager, *words, desktop="GNOME", wayland=True, script="install.sh", say="", extra=None, before=None):
        (root / "etc/os-release").write_text(OS[manager])
        for name, body in dict(apt={"apt-get": ":", "apt-cache": 'echo "$2:"; echo "  Candidate: 1.0"; sleep .03; echo "  Version table:" || exit 141'}, dnf={"dnf": '[[ "$*" == *repoquery* ]] && echo x; true'}, pacman={"pacman": ":"}, zypper={"zypper": ":"},
                               apk={"apk": '[[ $1 == search ]] && echo x; true'}).get(manager, {}).items():
            stand_in(name, body)
        stand_in("sudo", '[[ $1 != -n ]] || shift; "$@"')
        if before:
            before(root, stand_in)
        env = {"PATH": str(bin_), "HOME": str(home), "TERPPILOT_SYSROOT": str(root), "LANG": "C.UTF-8", "XDG_CURRENT_DESKTOP": desktop, "XDG_SESSION_TYPE": "wayland" if wayland else "x11", **({"WAYLAND_DISPLAY": "wayland-9"} if wayland else {"DISPLAY": ":99"}), **(extra or {})}
        r = subprocess.run([str(bin_ / "bash"), str(TOP / script), *words], env=env, input=say, capture_output=True, text=True, timeout=60)
        r.log = log.read_text() if log.exists() else ""
        r.home, r.all = home, r.stdout + r.stderr
        return r
    return run


@pytest.mark.parametrize("manager,line", [("apt", "apt-get install -y --no-install-recommends"), ("dnf", "dnf install -y"), ("pacman", "pacman -S --needed --noconfirm"), ("zypper", "zypper --non-interactive install --no-recommends"), ("apk", "apk add")])
def test_dry_run_shows_the_packages_and_changes_nothing(pc, manager, line):
    r = pc(manager, "--dry-run", "--brain", "none", "--voice", "local")
    assert r.returncode == 0, r.all
    assert "does not have" not in r.stdout and "not found" not in r.stderr, r.all      # apt-cache writes in several goes, and nobody may hang up on it
    assert line in r.stdout and "at-spi2-core" in r.stdout and "reading and pressing the controls" in r.stdout
    assert not re.search(r"^\S+ (?:.* )?(?:install|add|-S) ", r.log, re.M), r.log             # only looked things up
    assert not list(r.home.iterdir())


def test_setup_refuses_a_zip_without_execute_permission(tmp_path):
    home = tmp_path / "private home"
    folder = tmp_path / "unpacked"
    home.mkdir()
    folder.mkdir()
    for name in ("install.sh", "packages.txt", "VERSION", "terppilot"):
        shutil.copyfile(TOP / name, folder / name)
    launcher = folder / "terppilot"
    launcher.chmod(0o644)
    r = subprocess.run(["bash", "install.sh", "--no-system", "--brain", "none", "--voice", "none", "--yes"],
                       cwd=folder, env=dict(HOME=str(home), PATH="/usr/bin:/bin", LANG="C"),
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15)
    assert r.returncode == 1 and "terppilot launcher" in r.stderr and "unzip" in r.stderr, r
    assert not list(home.iterdir())
    assert stat.S_IMODE(launcher.stat().st_mode) == 0o644


def test_the_list_fits_the_desktop(pc):
    gnome = pc("dnf", "--dry-run", "--brain", "none", "--voice", "none").stdout
    sway = pc("dnf", "--dry-run", "--brain", "none", "--voice", "none", desktop="sway").stdout
    x11 = pc("dnf", "--dry-run", "--brain", "none", "--voice", "none", desktop="XFCE", wayland=False).stdout
    assert "grim" in sway and "grim" not in gnome and "grim" not in x11
    assert "python3-xlib" in x11 and "python3-xlib" not in gnome
    assert "espeak-ng" not in gnome                                                            # who types needs no voice


@pytest.mark.parametrize("voice, wheel", [("none", False), ("local", False), ("local", True)])
def test_speech_download_requires_a_compatible_package(pc, tmp_path, voice, wheel):
    venv = tmp_path / "venv"
    py = venv / "bin/python"
    py.parent.mkdir(parents=True)
    py.write_text('''#!/bin/bash
echo "$*" >>"$CALLS"
case "$*" in
    -V) echo "Python 3.12" ;;
    *"-m pip install"*) if [[ $WHEEL == no ]]; then echo "ERROR: No matching distribution found for sherpa-onnx"; exit 1; fi ;;
    *"--speech list"*) echo "Speech model" ;;
esac
''')
    py.chmod(0o755)
    calls = tmp_path / "calls"
    def python(root, _):
        (root / "usr/bin/python3").symlink_to(py)
    r = pc("pacman", "--yes", "--no-system", "--brain", "none", "--voice", voice, desktop="Hyprland", before=python,
           extra=dict(TERPPILOT_VENV=str(venv), CALLS=str(calls), WHEEL="yes" if wheel else "no"))
    assert r.returncode == 0 and "type your first request" in r.stdout, r.all
    assert ("-m pip install" in calls.read_text()) == (voice == "local")
    assert ("--speech get" in calls.read_text()) == wheel
    assert ("no compatible speech package for Python 3.12" in r.stdout) == (voice == "local" and not wheel)


def test_nobody_there_is_a_no(pc):
    r = pc("dnf", "--brain", "none", "--voice", "none")
    assert "nobody is here to answer, so no" in r.stdout and " install -y " not in r.log.replace("repoquery", "")
    assert r.returncode == 1 and "Install the packages above" in r.stderr


def test_a_no_is_a_no(pc):
    r = pc("pacman", "--brain", "none", "--voice", "none", say="n\n")
    assert "Left out" in r.stdout and "pacman -S --needed" not in r.log


def test_yes_uses_sudo_once_and_says_so(pc):
    r = pc("dnf", "--brain", "none", "--voice", "none", "--yes")
    if os.geteuid():
        assert "sudo dnf install -y" in r.stdout and r.log.count("sudo dnf install") == 1
    assert r.log.count("\ndnf install -y") + r.log.startswith("dnf install -y") == 1
    assert "packages dnf" in (r.home / ".local/share/terppilot/installed").read_text()


def test_immutable_systems(pc):
    def ostree(root, stand_in):
        (root / "run/ostree-booted").touch()
        stand_in("rpm-ostree")
    r = pc("dnf", "--brain", "none", "--voice", "none", "--yes", before=ostree)
    assert r.returncode == 0 and "rpm-ostree install" in r.log and "Restart this PC" in r.stdout and "dnf install" not in r.log

    def steam(root, stand_in):
        (root / "run/ostree-booted").unlink()
        stand_in("steamos-readonly")
    r = pc("pacman", "--brain", "none", "--voice", "none", "--yes", before=steam)
    assert "SteamOS" in r.stdout and "pacman -S --needed" not in r.log


def test_nixos_only_tells(pc):
    r = pc("nix", "--yes")
    assert r.returncode == 0 and "nix-shell" in r.stdout and not r.log and not list(r.home.iterdir())


def test_unknown_linux(pc):
    r = pc("", "--brain", "none", "--voice", "none", "--yes")
    assert "does not know the package manager" in r.stdout and "gi:Atspi-2.0" in r.stdout


@pytest.mark.parametrize("words,said", [(["--brain", "gemini"], "--brain is"), (["--voice", "chatgpt"], "only in the Windows version"), (["--key", "sk-" "abcdefghijklmnopqrstuvwx"], "the name of an environment variable"),
                                        (["--key", "sk_abcdefghijklmnopqrstuvwx"], "the name of an environment variable"), (["--what"], "does not know --what"), (["--brain"], "needs a word"), (["--brain", "api", "--voice", "none", "--dry-run"], "needs --address")])
def test_wrong_words(pc, words, said):
    r = pc("apt", *words)
    assert r.returncode == 1 and said in r.stderr and "abcdefghij" not in r.all


def test_not_with_sudo(pc):
    if os.geteuid():
        pytest.skip("needs root")
    r = pc("apt", "--dry-run", extra={"SUDO_USER": "ada"})
    assert r.returncode == 1 and "without sudo" in r.stderr


def test_fresh_setup_without_a_cli_saves_short_commands_only(pc):
    auto = pc("dnf", "--dry-run", "--yes", "--voice", "none")
    assert auto.returncode == 0 and "It would save: brain none, voice none" in auto.stdout
    assert "--brain chatgpt" in auto.stdout and "pip install" not in auto.stdout
    assert "--brain claude" in auto.stdout


@pytest.mark.parametrize("cli,brain", [("claude", "claude"), ("codex", "chatgpt")])
@pytest.mark.parametrize("folder", ["PATH", ".local/bin", ".claude/local", ".npm-global/bin", ".bun/bin", ".volta/bin",
                                     ".local/share/pnpm", "bin", ".nvm/versions/node/v22.1.0/bin", "/snap/bin", "/usr/local/bin"])
def test_setup_finds_installed_cli_without_starting_it(pc, tmp_path, monkeypatch, cli, brain, folder):
    from terp.brains import program
    home = tmp_path / "home with a space"
    monkeypatch.setenv("HOME", str(home))

    def installed(root, stand_in):
        if folder == "PATH":
            stand_in(cli)
        else:
            at = root / folder.lstrip("/") if folder.startswith("/") else home / folder
            at.mkdir(parents=True, exist_ok=True)
            stand_in("fake-cli")
            (at / cli).symlink_to(tmp_path / "bin/fake-cli")
            assert (folder if folder.startswith("/") else str(at)) in program.folders()

    r = pc("dnf", "--dry-run", "--no-system", "--yes", "--voice", "none", before=installed)
    assert r.returncode == 0 and f"It would save: brain {brain}, voice none" in r.stdout, r.all
    assert "offer the maker's own installer" not in r.stdout and not re.search(r"^(?:claude|codex|fake-cli) ", r.log, re.M)


def test_setup_ignores_unusable_cli_files(pc, tmp_path):
    home = tmp_path / "home with a space"
    for folder in (".local/bin", ".npm-global/bin"):
        (home / folder).mkdir(parents=True)
    (home / ".local/bin/claude").mkdir()
    (home / ".local/bin/codex").write_text("not executable")
    (home / ".npm-global/bin/claude").symlink_to(home / "missing")
    r = pc("dnf", "--dry-run", "--yes", "--voice", "none")
    assert r.returncode == 0 and "It would save: brain none, voice none" in r.stdout, r.all


def test_explicit_none_differs_from_no_brain_option(pc, tmp_path):
    saved = tmp_path / "home with a space/.config/terppilot/settings.json"
    saved.parent.mkdir(parents=True)
    saved.write_text('{"brain":"server"}')
    auto = pc("dnf", "--dry-run", "--yes", "--voice", "none")
    off = pc("dnf", "--dry-run", "--yes", "--voice", "none", "--brain", "none")
    assert auto.returncode == off.returncode == 0
    assert "It would save: brain unchanged" in auto.stdout
    assert "It would save: brain none" in off.stdout


@pytest.mark.parametrize("options", [
    ["--model", "private-name"], ["--maker=openai"], ["--address=https://private.example/v1?token=hidden"], ["--key", "PRIVATE_KEY"],
])
def test_voice_only_setup_requires_a_brain_for_model_options(pc, tmp_path, options):
    saved = tmp_path / "home with a space/.config/terppilot/settings.json"
    saved.parent.mkdir(parents=True)
    old = '{"brain":"none","ears":"off"}'
    saved.write_text(old)
    for mode in ([], ["--yes"], ["--dry-run"]):
        r = pc("dnf", "--voice", "local", *options, *mode, before=lambda _, fake: fake("claude"))
        assert r.returncode == 1 and "explicit --brain" in r.stderr
        assert not any(x in r.all for x in ("private-name", "private.example", "token=hidden", "PRIVATE_KEY"))
        assert not r.log and saved.read_text() == old


def test_setup_preview_keeps_the_address_and_key_private(pc):
    r = pc("dnf", "--dry-run", "--brain", "api", "--voice", "none", "--model", "m",
           "--address", "https://private.example/v1?token=hidden", "--key", "PRIVATE_KEY")
    assert r.returncode == 0 and "It would save: brain api" in r.stdout
    assert not any(x in r.all for x in ("private.example", "token=hidden", "PRIVATE_KEY"))


@pytest.mark.parametrize("saved, cli, args, answers, path, expected, ears", [
    ("server", "", [], "\nlocal\n", "home", "server", ""),
    ("server", "claude", ["--voice", "local"], "", "xdg", "server", ""),
    ("none", "codex", ["--yes"], "", "external", "none", ""),
    ("none", "claude", ["--yes", "--voice", "none"], "", "home", "none", "off"),
    ("none", ".local/bin/claude", ["--yes", "--voice", "none"], "", "home", "none", "off"),
    ("server", ".local/bin/codex", [], "\nnone\n", "home", "server", "off"),
    ("none", "claude", ["--yes", "--keep", "--voice", "local"], "", "home", "none", "off"),
    ("server", "", [], "5\nnone\n", "home", "none", "off"),
    ("none", "codex", ["--yes", "--brain", "chatgpt", "--voice", "none"], "", "xdg", "chatgpt", "off"),
    (None, "codex", ["--yes", "--voice", "none"], "", "home", "chatgpt", "off"),
    (None, ".local/bin/claude", ["--yes", "--voice", "none"], "", "home", "claude", "off"),
    (None, ".nvm/versions/node/v22.1.0/bin/codex", [], "\nnone\n", "home", "chatgpt", "off"),
    (None, ".local/bin/codex", ["--yes", "--brain", "none", "--voice", "none"], "", "home", "none", "off"),
    (None, "", ["--yes", "--voice", "none"], "", "home", "none", "off"),
    (None, "", [], "\nnone\n", "home", "none", "off"),
    (None, "claude", ["--yes", "--brain", "none", "--voice", "none"], "", "external", "none", "off"),
])
def test_installer_brain_choice(pc, tmp_path, saved, cli, args, answers, path, expected, ears):
    """Run the real settings writer. Leave package installation, health probes and speech downloads to stand-ins."""
    venv = tmp_path / "external venv"
    py = venv / "bin/python"
    py.parent.mkdir(parents=True)
    py.write_text('''#!/bin/bash
if [[ $1 == -I && $2 == -m && $3 == terp.doctor && $4 == --set ]]; then
    exec "$PYTHON" -I -B -c 'import sys; sys.path.insert(0, sys.argv[1]); from terp import doctor; sys.exit(doctor.main(sys.argv[2:]))' "$SOURCE" "${@:4}"
fi
exit 0
''')
    py.chmod(0o755)

    def python(root, stand_in):
        (root / "usr/bin/python3").symlink_to(py)
        if "/" in cli:
            path = tmp_path / "home with a space" / cli
            path.parent.mkdir(parents=True)
            stand_in("fake-cli")
            path.symlink_to(tmp_path / "bin/fake-cli")
        elif cli:
            stand_in(cli)

    env = dict(TERPPILOT_VENV=str(venv), PYTHON=sys.executable, SOURCE=str(TOP))
    config = tmp_path / "home with a space/.config/terppilot"
    if path == "xdg":
        config = tmp_path / "custom config/terppilot"
        env["XDG_CONFIG_HOME"] = str(config.parent)
    elif path == "external":
        config = tmp_path / "other home/config"
        env["TERPPILOT_HOME"] = str(config.parent)
    file = config / "settings.json"
    old = {}
    if saved:
        old = dict(brain=saved, ears="off", server_model="saved", server_address="http://127.0.0.1:11434/v1", server_key="MY_KEY", thinker="server")
        config.mkdir(parents=True)
        file.write_text(json.dumps(old))
    r = pc("pacman", "--no-system", *args, say=answers, desktop="XFCE", wayland=False, before=python, extra=env)
    assert r.returncode == 0, r.all
    assert not re.search(r"^(?:claude|codex|fake-cli) ", r.log, re.M) and "maker's page" not in r.stdout
    want = dict(old, ears=ears, brain=expected)
    assert json.loads(file.read_text()) == want, r.all


def test_help_and_list(pc):
    help_text = pc("apt", "--help").stdout
    assert all(x in help_text for x in ("--dry-run", "--brain none", "--brain chatgpt", "--brain claude", "keep your choice"))
    for m in ("apt", "dnf", "pacman", "zypper", "apk"):
        names = pc(m, "--list").stdout.split()
        assert len(names) > 15 and len(names) == len(set(names)) and "-" not in names


# ---- a whole setup, with the packages that are here ----

def real(script, home, *words, say=""):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("XDG_", "TERPPILOT_")) and k not in ("DISPLAY", "WAYLAND_DISPLAY", "SUDO_USER")}
    run = home / "run"
    run.mkdir(mode=0o700, exist_ok=True)
    return subprocess.run([str(TOP / script), *words], env={**env, "HOME": str(home), "XDG_RUNTIME_DIR": str(run)}, input=say, capture_output=True, text=True, timeout=200)


def ready():
    r = subprocess.run(["/usr/bin/python3", "-I", "-c", "import gi, cairo, dbus, numpy, ensurepip, venv; gi.require_version('Atspi', '2.0')"], capture_output=True, timeout=30)
    return r.returncode == 0


@pytest.mark.skipif(not ready(), reason="the distribution's packages are not here")
def test_in_and_out_again(tmp_path, monkeypatch):
    from terp.services.timers import Later
    r = real("install.sh", tmp_path, "--brain", "local", "--address", "http://127.0.0.1:9/v1", "--model", "m", "--voice", "none", "--yes", "--no-system")
    assert "Health check" in r.stdout, r.stdout + r.stderr
    share = tmp_path / ".local/share"
    entry = share / "applications/org.onlyterp.TerpPilot.desktop"
    text = entry.read_text()
    assert "X-KDE-DBUS-Restricted-Interfaces=org.kde.KWin.ScreenShot2\n" in text and f'Exec="{share}/terppilot/venv/bin/python" -I -m terp\n' in text
    if shutil.which("desktop-file-validate"):
        assert not subprocess.run(["desktop-file-validate", str(entry)], capture_output=True, text=True, timeout=20).stdout
    settings = (tmp_path / ".config/terppilot/settings.json").read_text()
    assert '"brain": "server"' in settings and '"server_model": "m"' in settings and '"ears": "off"' in settings
    assert stat.S_IMODE((tmp_path / ".config/terppilot").stat().st_mode) == 0o700
    link = tmp_path / ".local/bin/terppilot"
    env_file = tmp_path / ".config/environment.d/60-terppilot-accessibility.conf"
    icon = share / "icons/hicolor/scalable/apps/org.onlyterp.TerpPilot.svg"
    assert env_file.is_file() and icon.is_file()
    v = subprocess.run([str(link), "version"], env={**os.environ, "HOME": str(tmp_path)}, cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert v.returncode == 0 and re.match(r"\d+\.\d+", v.stdout), v.stderr
    again = real("install.sh", tmp_path, "--keep", "--yes", "--no-system")
    assert "A Python of its own" not in again.stdout and (tmp_path / ".config/terppilot/settings.json").read_text() == settings
    assert link.readlink() == TOP / "terppilot"

    kept = real("remove.sh", tmp_path)                                  # nobody there
    assert "Nothing was removed" in kept.stdout and entry.exists()
    (share / "applications/other.desktop").write_text("[Desktop Entry]\n")
    units = tmp_path / ".config/systemd/user"                           # as services/timers.py leaves them while a timer is set
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / ".config"))
    assert Later(share / "terppilot").lasts(True)
    (units / "other.service").write_text("[Service]\n")
    gone = real("remove.sh", tmp_path, "--yes")
    assert gone.returncode == 0, gone.stderr
    assert not entry.exists() and not link.is_symlink() and not (share / "terppilot/venv").exists() and (share / "applications/other.desktop").exists()
    assert not env_file.exists() and not icon.exists()
    assert (tmp_path / ".config/terppilot/settings.json").exists()      # what is theirs stays
    assert sorted(p.name for p in units.rglob("*") if not p.is_dir()) == ["other.service"]
    real("remove.sh", tmp_path, "--yes", "--mine")
    assert not (tmp_path / ".config/terppilot").exists() and not (share / "terppilot").exists()


@pytest.mark.parametrize("answers,extension,notes", [("y\ny\nn\nn\n", False, True), ("y\nn\nn\nn\n", True, True), ("y\nn\nn\ny\n", True, False), ("n\n", True, True)])
def test_each_answer_goes_to_its_own_question(tmp_path, answers, extension, notes):
    """What was installed is read from a file, and the answers must not come from there."""
    share = tmp_path / ".local/share"
    ext, mine = share / "gnome-shell/extensions/terppilot@onlyterp.github.io", share / "terppilot"
    ext.mkdir(parents=True)
    mine.mkdir()
    (ext / "metadata.json").write_text("{}")
    (mine / "installed").write_text("extension terppilot@onlyterp.github.io\ngsettings org.gnome.desktop.interface toolkit-accessibility false\npackages apt grim\n")
    (mine / "notes.json").write_text("[]")
    r = real("remove.sh", tmp_path, say=answers)
    assert r.returncode == 0 and ext.exists() == extension and (mine / "notes.json").exists() == notes, r.stdout


@pytest.mark.parametrize("case", ["moved", "unrecorded", "lookalike", "live", "changed", "ambiguous", "newline"])
def test_keep_repairs_only_a_recorded_missing_launcher(pc, tmp_path, case):
    """No desktop libraries needed. The stand-in rewrites the .pth at the same step as the real venv."""
    home = tmp_path / "home with a space"
    old, other = home / "TerpPilot/linux", home / "other/TerpPilot/linux"
    link, venv = home / ".local/bin/terppilot", home / ".local/share/terppilot/venv"
    record = venv / "lib/python3.11/site-packages/terppilot.pth"
    record.parent.mkdir(parents=True)
    (venv / "pyvenv.cfg").write_text("home = /usr/bin\n")
    if case != "unrecorded":
        record.write_text(f"{old}\n")
    if case == "ambiguous":
        extra = venv / "lib/python3.10/site-packages/terppilot.pth"
        extra.parent.mkdir(parents=True)
        extra.write_text(f"{other}\n")
    if case == "live":
        old.mkdir(parents=True)
        (old / "terppilot").write_text("still in use")
    link.parent.mkdir(parents=True)
    target = str((other if case == "lookalike" else old) / "terppilot") + ("\n" if case == "newline" else "")
    link.symlink_to(target)
    inode = link.lstat().st_ino
    py = venv / "bin/python"
    py.parent.mkdir()
    py.write_text('''#!/bin/bash
if [[ $1 == -I && $2 == - ]]; then
    echo "$3" >"$RECORD"
    if [[ -n $CHANGE ]]; then ln -sfnT "$CHANGE" "$HOME/.local/bin/terppilot"; fi
fi
exit 0
''')
    py.chmod(0o755)

    def python(root, _):
        (root / "usr/bin/python3").symlink_to(py)

    change = str(other / "terppilot") if case == "changed" else ""
    r = pc("apt", "--keep", "--yes", "--no-system", "--voice", "none", desktop="XFCE", wayland=False,
           before=python, extra=dict(RECORD=str(record), CHANGE=change))
    assert r.returncode == 0 and record.read_text() == f"{TOP}\n", r.all
    if case == "moved":
        assert link.readlink() == TOP / "terppilot"
    else:
        assert os.readlink(link) == (change or target) and "not ours" in r.stdout
        if not change:
            assert link.lstat().st_ino == inode


@pytest.mark.skipif(not ready(), reason="the distribution's packages are not here")
def test_foreign_install_paths(tmp_path):
    command = tmp_path / ".local/bin/terppilot"
    menu = tmp_path / ".local/share/applications/org.onlyterp.TerpPilot.desktop"
    login = tmp_path / ".config/autostart" / menu.name
    icon = tmp_path / ".local/share/icons/hicolor/scalable/apps/org.onlyterp.TerpPilot.svg"
    env = tmp_path / ".config/environment.d/60-terppilot-accessibility.conf"
    for path in (command, menu, login, icon, env):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(tmp_path / ("other-" + path.parent.name))
    menu.write_text("X-TerpPilot=yes\nExec=somebody-else\n")
    icon.write_text("my icon")
    for installed in (False, True):
        if installed:
            command.write_text("my launcher")
        r = real("install.sh", tmp_path, "--brain", "none", "--voice", "none", "--yes", "--no-system", "--autostart")
        assert "Health check" in r.stdout, r.stdout + r.stderr
        assert '"brain": "none"' in (tmp_path / ".config/terppilot/settings.json").read_text()
        assert command.readlink() == tmp_path / "other-bin" and command.exists() == installed
        assert "not ours" in r.stdout and not env.exists() and not login.exists()
    assert real("remove.sh", tmp_path, "--yes").returncode == 0
    assert all(p.is_symlink() for p in (command, menu, login, icon, env))
    assert command.read_text() == "my launcher" and menu.read_text() == "X-TerpPilot=yes\nExec=somebody-else\n" and icon.read_text() == "my icon"


def test_remove_only_our_timer_units(pc, tmp_path, monkeypatch):
    from terp.services.timers import Later
    home = tmp_path / "home with a space"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / ".config"))
    bell = Later(home / "timers")
    assert bell.lasts(True)
    service, wants = bell.files()
    units = service.parent
    other = units / "terppilot-project.service"
    other.write_text("[Service]\n")
    impostor = units / "terppilot-bell-12345678.service"
    impostor.write_text(service.read_text().replace("terp.services.timers arm", "other"))
    alias = units / "terppilot-bell-87654321.service"
    alias.symlink_to(service)
    wants.unlink()
    wants.symlink_to(other)
    own, theirs = (f"{bell.name}-123-{suffix}" for suffix in ("abcd", "aabb"))

    def mock(_, stand_in):
        stand_in("systemctl", f'''case "$2 $3" in
        list-units*) echo "{own}.timer loaded"; echo "{theirs}.timer loaded" ;;
        "show {own}.service") echo "Transient=yes"; echo "ExecStart={{ path=/python ; argv[]=/python -m terp.services.timers ring ; }}" ;;
        "show {theirs}.service") echo "Transient=yes"; echo "ExecStart={{ path=/other ; }}" ;;
        esac''')

    r = pc("apt", "--yes", script="remove.sh", before=mock)
    assert r.returncode == 0 and not service.exists() and wants.readlink() == other
    assert other.exists() and impostor.exists() and alias.is_symlink()
    assert [line for line in r.log.splitlines() if " stop " in line or "disable" in line] == [f"systemctl --user stop {own}.timer"]


@pytest.mark.parametrize("record", ["missing", "checkout", "linked"])
def test_remove_checks_an_overridden_python(pc, tmp_path, record):
    """A generic Python environment is not proof that TerpPilot installed it."""
    env = tmp_path / "custom python"
    subprocess.run([sys.executable, "-I", "-m", "venv", "--without-pip", str(env)], check=True, timeout=30)
    marker = env / "keep.txt"
    marker.write_text("untouched")
    if record == "linked":
        other = tmp_path / "elsewhere"
        other.write_text("Created by TerpPilot\n")
        (env / ".terppilot-owned").symlink_to(other)
    elif record == "checkout":
        package, = env.glob("lib/python*/site-packages")
        (package / "terppilot.pth").write_text(f"{TOP}\n")
    r = pc("pacman", "--yes", "--mine", script="remove.sh", extra={"TERPPILOT_VENV": str(env)})
    assert marker.read_text() == "untouched"
    assert r.returncode != 0 and "TERPPILOT_VENV" in r.stderr, r.all


@pytest.mark.parametrize("location", ["default", "custom", "trailing", "dot"])
@pytest.mark.parametrize("script", ["install.sh", "remove.sh"])
def test_no_repair_or_removal_through_a_link(pc, tmp_path, location, script):
    home = tmp_path / "home with a space"
    env = home / ".local/share/terppilot/venv" if location == "default" else home / "custom"
    env.parent.mkdir(parents=True, exist_ok=True)
    target = tmp_path / "other venv"
    target.mkdir()
    (target / "pyvenv.cfg").write_text("home = /usr/bin\n")
    (target / ".terppilot-owned").write_text("Created by TerpPilot\n")
    (target / "unfinished").touch()
    env.symlink_to(target)
    suffix = {"trailing": "/", "dot": "/./"}.get(location, "")
    extra = {} if location == "default" else {"TERPPILOT_VENV": str(env) + suffix}
    calls = tmp_path / "calls"
    def python(root, _):
        py = root / "usr/bin/python3"
        py.write_text(f'#!/bin/bash\nif [[ $* == *"-m venv --clear"* ]]; then echo clear >>"{calls}"; exit 1; fi\nexit 0\n')
        py.chmod(0o755)

    args = ["--keep", "--no-system", "--voice", "none"] if script == "install.sh" else ["--mine"]
    r = pc("pacman", "--yes", *args, script=script, before=python, desktop="Hyprland", extra=extra)
    assert not calls.exists() and env.is_symlink() and (target / "unfinished").exists(), r.all
    assert r.returncode != 0 and "link" in r.stderr, r.all


@pytest.mark.parametrize("existing", [None, "directory", "partial"])
def test_keep_rebuilds_only_a_custom_environment_it_created(pc, tmp_path, existing):
    env = tmp_path / "custom python"
    if existing:
        env.mkdir()
        (env / "keep.txt").write_text("untouched")
        if existing == "partial":
            (env / "pyvenv.cfg").write_text("home = /usr/bin\n")
    def python(root, _):
        py = root / "usr/bin/python3"
        py.write_text('''#!/bin/bash
if [[ $* == *"-m venv --clear"* ]]; then
    echo clear >>"$CALLS"
    rm -f "$TERPPILOT_VENV/.terppilot-owned"
    mkdir -p "$TERPPILOT_VENV/bin"
    echo "home = /usr/bin" >"$TERPPILOT_VENV/pyvenv.cfg"
    cp "$0" "$TERPPILOT_VENV/bin/python"
fi
exit 0
''')
        py.chmod(0o755)

    calls = tmp_path / "calls"
    extra = {"TERPPILOT_VENV": str(env), "CALLS": str(calls)}
    args = ["pacman", "--no-system", "--yes", "--keep", "--voice", "none"]
    r = pc(*args, before=python, desktop="Hyprland", extra=extra)
    if existing:
        assert r.returncode != 0 and "TERPPILOT_VENV" in r.stderr and not calls.exists(), r.all
        r = pc("pacman", "--yes", "--mine", script="remove.sh", extra=extra)
        assert r.returncode != 0 and (env / "keep.txt").read_text() == "untouched", r.all
    else:
        assert r.returncode == 0 and calls.read_text() == "clear\n", r.all
        (env / "unfinished").touch()
        r = pc(*args, before=python, desktop="Hyprland", extra=extra)
        assert r.returncode == 0 and calls.read_text() == "clear\nclear\n", r.all
        r = pc("pacman", "--yes", script="remove.sh", extra=extra)
        assert r.returncode == 0 and not env.exists(), r.all


def test_somebody_elses_files_stay(tmp_path):
    from terp import login
    os.environ.pop("XDG_CONFIG_HOME", None)
    d = tmp_path / ".config/autostart"
    d.mkdir(parents=True)
    (d / login.NAME).write_text("[Desktop Entry]\nExec=other\n")
    env = tmp_path / ".config/environment.d/60-terppilot-accessibility.conf"
    env.parent.mkdir()
    text = "# From TerpPilot, so that apps let their controls be read. remove.sh takes it away.\nMY_SETTING=1\n"
    env.write_text(text)
    icon = tmp_path / ".local/share/icons/hicolor/32x32/apps/org.onlyterp.TerpPilot.png"
    icon.parent.mkdir(parents=True)
    icon.write_bytes(b"mine")
    r = real("remove.sh", tmp_path, "--yes")
    assert r.returncode == 0 and (d / login.NAME).exists()
    assert env.read_text() == text and icon.read_bytes() == b"mine"


def test_login(tmp_path, monkeypatch):
    from terp import core, login
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "d"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "c"))
    monkeypatch.setattr(login, "PACKAGED", tmp_path / "all")
    with pytest.raises(core.Trouble):
        login.set_on(True)
    login.menu().parent.mkdir(parents=True)
    login.menu().write_text('[Desktop Entry]\nExec="/a b/python" -I -m terp\nX-TerpPilot=yes\n')
    login.set_on(True)
    login.set_on(True)
    assert login.is_on() and login.file().read_text().count("--quiet") == 1
    login.menu().write_text('[Desktop Entry]\nExec="/new location/python" -I -m terp\nX-TerpPilot=yes\n')
    login.set_on(True)
    assert login.file().read_text() == '[Desktop Entry]\nExec="/new location/python" -I -m terp --quiet\nX-TerpPilot=yes\n'
    login.set_on(False)
    login.set_on(False)
    assert not login.is_on() and not login.file().exists()


@pytest.mark.parametrize("source", [True, False], ids=["menu", "login"])
@pytest.mark.parametrize("case", ["unmarked", "comment", "suffix", "link", "dangling", "disabled", "gnome", "no-command"])
def test_login_leaves_unowned_entries_alone(tmp_path, monkeypatch, source, case):
    from terp import core, login
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setattr(login, "PACKAGED", tmp_path)
    owned = "[Desktop Entry]\nExec=terppilot\nX-TerpPilot=yes\n"
    menu = tmp_path / "share/applications" / login.NAME
    dest = login.file()
    for at in (menu, dest):
        at.parent.mkdir(parents=True)
    if source:
        (tmp_path / login.NAME).write_text(owned)  # don't sidestep a local override
    else:
        menu.write_text(owned)
    other = menu if source else dest
    target = tmp_path / "elsewhere"
    if case in ("link", "dangling"):
        if case == "link":
            target.write_text(owned)
        other.symlink_to(target)
    else:
        marker = {"unmarked": "", "comment": "Comment=X-TerpPilot=yes", "suffix": "X-TerpPilot=yesterday",
                  "disabled": "X-TerpPilot=yes\nHidden=true", "gnome": "X-TerpPilot=yes\nX-GNOME-Autostart-enabled=false",
                  "no-command": "X-TerpPilot=yes"}[case]
        command = "" if case == "no-command" else "Exec=another\n"
        before = f"[Desktop Entry]\n{command}{marker}\n"
        other.write_text(before)
    assert not login.is_on()
    with pytest.raises(core.Trouble):
        login.set_on(True)
    login.set_on(False)
    assert not login.is_on()
    if source:
        assert not dest.exists()
    if case in ("link", "dangling"):
        assert other.is_symlink()
        if case == "link":
            assert target.read_text() == owned
        else:
            assert not target.exists()
    else:
        assert other.read_text() == before


@pytest.mark.parametrize("swap", ["link", "replace", "edit", "hardlink"])
def test_login_rechecks_before_refresh(tmp_path, monkeypatch, swap):
    from terp import core, login
    menu, dest, moved = (tmp_path / f"{part}.desktop" for part in ("menu", "login", "moved"))
    monkeypatch.setattr(login, "menu", lambda: menu)
    monkeypatch.setattr(login, "file", lambda: dest)
    old = "[Desktop Entry]\nExec=terppilot --quiet\nX-TerpPilot=yes\n"
    dest.write_text(old)
    menu.write_text(old.replace("terppilot", "/new/terppilot"))
    before = login._open_entry

    def change(path, flags):
        if flags & os.O_RDWR:
            if swap == "hardlink":
                moved.hardlink_to(dest)
            elif swap != "edit":
                dest.rename(moved)
            if swap == "link":
                dest.symlink_to(moved)
            elif swap != "hardlink":
                dest.write_text("another app")
        return before(path, flags)

    monkeypatch.setattr(login, "_open_entry", change)
    with pytest.raises(core.Trouble):
        login.set_on(True)
    assert dest.read_text() == (old if swap in ("link", "hardlink") else "another app")
    if swap != "edit":
        assert moved.read_text() == old


@pytest.fixture
def plain_login(tmp_path, monkeypatch):
    from terp import login
    menu, dest = (tmp_path / part / login.NAME for part in ("menu", "autostart"))
    monkeypatch.setattr(login, "menu", lambda: menu)
    monkeypatch.setattr(login, "file", lambda: dest)
    menu.parent.mkdir()
    dest.parent.mkdir()
    menu.write_text("[Desktop Entry]\nExec=terppilot\nX-TerpPilot=yes\n")
    return menu, dest


@pytest.mark.parametrize("failure", ["menu changed", "destination appeared", "publication failed"])
def test_login_first_enable_can_retry(plain_login, monkeypatch, failure):
    from terp import core, login
    menu, dest = plain_login
    opened = login._open_entry

    def race(at, flags):
        fd = opened(at, flags)
        if flags & os.O_CREAT:
            if failure == "menu changed":
                menu.rename(menu.with_suffix(".old"))
                menu.write_text("[Desktop Entry]\nExec=/updated/terppilot\nX-TerpPilot=yes\n")
            elif failure == "destination appeared" and not dest.exists():
                dest.write_text("someone else's entry")
        return fd

    def denied(*args, **kwargs):
        raise PermissionError("cannot publish")

    with monkeypatch.context() as m:
        m.setattr(login, "_open_entry", race)
        if failure == "publication failed":
            m.setattr(os, "link", denied)
        with pytest.raises(core.Trouble):
            login.set_on(True)
    if failure == "destination appeared":
        assert dest.read_text() == "someone else's entry"
        dest.unlink()
    assert not list(dest.parent.iterdir())
    login.set_on(True)
    assert login.is_on() and list(dest.parent.iterdir()) == [dest]
    assert dest.read_text() == menu.read_text().replace("terppilot", "terppilot --quiet")


@pytest.mark.skipif(sys.platform != "linux", reason="uses the real Linux renameat2")
@pytest.mark.parametrize("competing", [False, True])
def test_login_without_hardlinks(plain_login, monkeypatch, competing):
    from terp import core, login
    menu, dest = plain_login
    prepared = []

    def unsupported(src, dst, *, src_dir_fd, dst_dir_fd, follow_symlinks):
        assert src_dir_fd == dst_dir_fd and src_dir_fd is not None and not follow_symlinks
        prepared.append(os.stat(src, dir_fd=src_dir_fd, follow_symlinks=False))
        if competing:
            dest.write_text("another app")
        raise OSError(errno.EPERM, "no hard links")

    monkeypatch.setattr(os, "link", unsupported)
    if competing:
        with pytest.raises(core.Trouble) as failure:
            login.set_on(True)
        assert os.strerror(errno.EEXIST) in str(failure.value)
        assert dest.read_text() == "another app"
    else:
        login.set_on(True)
        assert login.is_on() and dest.read_text() == menu.read_text().replace("terppilot", "terppilot --quiet")
        assert os.path.samestat(dest.stat(), prepared[0]) and stat.S_IMODE(dest.stat().st_mode) == 0o644
    assert len(prepared) == 1 and list(dest.parent.iterdir()) == [dest]


@pytest.mark.skipif(sys.platform != "linux", reason="Linux publication fallback")
@pytest.mark.parametrize("change", ["menu", "pending", "directory"])
def test_login_rechecks_after_unsupported_link(plain_login, monkeypatch, change):
    from terp import core, login
    menu, dest = plain_login
    moved = dest.parent.with_name("moved")

    def swap(src, *args, **kwargs):
        at = {"menu": menu, "pending": dest.parent / src, "directory": dest.parent}[change]
        at.rename(moved)
        if change == "directory":
            at.mkdir()
        else:
            at.write_text("someone else's file")
        raise OSError(errno.EOPNOTSUPP, "no hard links")

    monkeypatch.setattr(os, "link", swap)
    with pytest.raises(core.Trouble, match="changed"):
        login.set_on(True)
    assert not dest.exists()
    if change == "pending":
        other, = dest.parent.iterdir()
        assert other.read_text() == "someone else's file"
    else:
        assert not list(dest.parent.iterdir())
        if change == "directory":
            assert not list(moved.iterdir())


@pytest.mark.skipif(sys.platform != "linux", reason="Linux publication fallback")
@pytest.mark.parametrize("case", ["denied", "unbound", "missing libc symbol", "unsupported filesystem"])
def test_login_requires_atomic_publication(plain_login, monkeypatch, case):
    from types import SimpleNamespace
    from terp import core, login
    _, dest = plain_login
    error = errno.EACCES if case == "denied" else errno.EOPNOTSUPP

    def fail(*args, **kwargs):
        raise OSError(error, os.strerror(error))

    def refused(src_fd, src, dst_fd, dst, flags):
        assert src_fd == dst_fd and os.path.samestat(os.fstat(src_fd), dest.parent.stat())
        assert src.startswith(b".terppilot-") and dst == os.fsencode(dest.name) and flags == 1
        return -1

    def library(name, *, use_errno):
        assert name is None and use_errno and case not in ("denied", "unbound")
        return object() if case == "missing libc symbol" else SimpleNamespace(renameat2=refused)

    if case == "unbound":
        monkeypatch.setattr(login, "_DIR_FD", False)
    monkeypatch.setattr(os, "link", fail)
    monkeypatch.setattr(login.ctypes, "CDLL", library)
    monkeypatch.setattr(login.ctypes, "get_errno", lambda: errno.EINVAL)
    with pytest.raises(core.Trouble) as failure:
        login.set_on(True)
    expected = {"missing libc symbol": "renameat2", "unsupported filesystem": os.strerror(errno.EINVAL)}
    assert expected.get(case, os.strerror(error)) in str(failure.value)
    assert not list(dest.parent.iterdir())


def test_login_can_disable_a_backed_up_entry_without_changing_the_backup(plain_login, tmp_path):
    from terp import core, login
    menu, dest = plain_login
    old = menu.read_text().replace("terppilot", "/old/terppilot --quiet")
    dest.write_text(old)
    backup = tmp_path / "backup"
    backup.hardlink_to(dest)
    assert login.is_on()
    with pytest.raises(core.Trouble):
        login.set_on(True)
    assert dest.samefile(backup) and dest.read_text() == old
    login.set_on(False)
    assert not login.is_on() and not dest.exists() and backup.read_text() == old


def test_login_disable_rechecks_link_count(plain_login, tmp_path, monkeypatch):
    from terp import core, login
    menu, dest = plain_login
    dest.write_text(menu.read_text())
    backup, read = tmp_path / "backup", login._entry

    def link_after_read(at):
        entry = read(at)
        backup.hardlink_to(dest)
        return entry

    monkeypatch.setattr(login, "_entry", link_after_read)
    with pytest.raises(core.Trouble):
        login.set_on(False)
    assert dest.samefile(backup) and dest.read_text() == menu.read_text()


@pytest.fixture
def linked_login(tmp_path, monkeypatch):
    from terp import login
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setattr(login, "PACKAGED", tmp_path / "system")
    menu, dest = tmp_path / "share/applications" / login.NAME, login.file()
    for at in (menu, dest):
        at.parent.parent.mkdir()
        real = tmp_path / "my dotfiles" / at.parent.name
        real.mkdir(parents=True)
        at.parent.symlink_to(os.path.relpath(real, at.parent.parent), target_is_directory=True)
    menu.write_text("[Desktop Entry]\nExec=terppilot\nX-TerpPilot=yes\n")
    return menu, dest


def test_login_in_linked_user_directories(linked_login):
    from terp import login
    menu, dest = linked_login
    login.set_on(True)
    assert login.is_on() and "Exec=terppilot --quiet" in dest.read_text()
    menu.write_text(menu.read_text().replace("terppilot", "/updated/terppilot"))
    login.set_on(True)
    assert "Exec=/updated/terppilot --quiet" in dest.read_text()
    menu.unlink()  # switching off only needs the user's enabled login entry
    login.set_on(False)
    assert not login.is_on() and not dest.exists() and dest.parent.is_symlink()


@pytest.mark.parametrize("source", [True, False], ids=["menu", "login"])
@pytest.mark.parametrize("unsafe", ["hardlink", "linked file", "world writable"])
def test_login_linked_parent_still_protects_other_files(linked_login, tmp_path, source, unsafe):
    from terp import login, core
    menu, dest = linked_login
    owned = menu.read_text()
    at = menu if source else dest
    at.write_text(owned)
    other = tmp_path / "other"
    if unsafe == "hardlink":
        other.hardlink_to(at)
    elif unsafe == "linked file":
        at.rename(other)
        at.symlink_to(other)
    else:
        at.parent.chmod(0o777)
    backed_up = unsafe == "hardlink" and not source
    assert login.is_on() == backed_up
    with pytest.raises(core.Trouble):
        login.set_on(True)
    assert at.read_text() == owned
    if not source and unsafe != "world writable":
        login.set_on(False)
    if backed_up:
        assert not at.exists() and not login.is_on()
    else:
        assert at.read_text() == owned and (not source or not dest.exists())
    if unsafe != "world writable":
        assert other.read_text() == owned


@pytest.mark.parametrize("change", ["disable", "refresh", "menu", "replace file"])
def test_login_link_retargeted_after_read(linked_login, tmp_path, monkeypatch, change):
    from terp import login, core
    menu, dest = linked_login
    dest.write_text(menu.read_text().replace("terppilot", "/previous/terppilot"))
    at = menu if change == "menu" else dest
    old, original = at.read_text(), dest.read_text()
    first = at.resolve()
    second = tmp_path / "replacement" / at.name
    second.parent.mkdir()
    second.write_text(old)
    read = login._entry

    def retarget(*args):
        entry = read(*args)
        if entry and entry[1] == old:
            if change == "replace file":
                second.replace(at)
            else:
                at.parent.unlink()
                at.parent.symlink_to(second.parent, target_is_directory=True)
        return entry

    monkeypatch.setattr(login, "_entry", retarget)
    with pytest.raises(core.Trouble):
        login.set_on(change in ("refresh", "menu"))
    assert dest.read_text() == original
    if change != "replace file":
        assert at.resolve() == second and first.read_text() == second.read_text() == old


@pytest.mark.parametrize("mismatch", ["link", "directory", "entry"])
def test_login_rejects_mixed_owners(linked_login, monkeypatch, mismatch):
    from terp import login, core
    menu, dest = linked_login
    old = menu.read_text()
    dest.write_text(old)
    real = os.stat
    injected = False

    def mixed(path, *args, **kwargs):
        nonlocal injected
        info = real(path, *args, **kwargs)
        if ((mismatch == "entry" and path == login.NAME and kwargs.get("dir_fd") is not None)
                or (path == dest.parent and mismatch == ("link" if stat.S_ISLNK(info.st_mode) else "directory"))):
            injected = True
            fields = list(info)
            fields[stat.ST_UID] += 1
            return os.stat_result(fields)
        return info

    if mismatch == "link":
        monkeypatch.setattr(Path, "lstat", lambda path: mixed(path, follow_symlinks=False))
    elif mismatch == "directory":
        # On Python 3.10 pathlib keeps its own reference to os.stat.
        monkeypatch.setattr(Path, "stat", mixed)
    else:
        monkeypatch.setattr(os, "stat", mixed)
    assert not login.is_on() and injected
    with pytest.raises(core.Trouble):
        login.set_on(True)
    assert dest.read_text() == old


@pytest.mark.parametrize("stage", ["program", "personal"])
def test_remove_reports_unfinished_cleanup(pc, tmp_path, stage):
    home = tmp_path / "home with a space"
    venv = home / ".local/share/terppilot/venv"
    venv.mkdir(parents=True)
    (venv / "pyvenv.cfg").write_text("home = /usr/bin\n")
    profile = home / ".config/terppilot"
    profile.mkdir(parents=True)
    settings = profile / "settings.json"
    settings.write_text("{}")

    def denied(_, stand_in):
        (tmp_path / "bin/rm").unlink()
        stand_in("rm", 'for path; do [[ $path != "$DENIED" ]] || exit 1; done\nexec /bin/rm "$@"')

    blocked = venv if stage == "program" else profile
    r = pc("pacman", "--yes", "--mine", script="remove.sh", before=denied, extra={"DENIED": str(blocked)})
    assert r.returncode != 0 and "Removal did not finish" in r.stderr and "TerpPilot is off" not in r.stdout, r.all
    assert blocked.exists() and settings.read_text() == "{}"
    retry = pc("pacman", "--yes", "--mine", script="remove.sh")
    assert retry.returncode == 0 and not settings.exists() and not venv.exists(), retry.all


@pytest.mark.skipif(os.geteuid() == 0, reason="root can remove read-only files")
def test_remove_read_only_menu(pc, tmp_path):
    menu = tmp_path / "home with a space/.local/share/applications/org.onlyterp.TerpPilot.desktop"
    menu.parent.mkdir(parents=True)
    menu.write_text("X-TerpPilot=yes\n")
    menu.parent.chmod(0o500)
    try:
        r = pc("pacman", "--yes", script="remove.sh")
        assert r.returncode != 0 and menu.exists() and "TerpPilot is off" not in r.stdout, r.all
    finally:
        menu.parent.chmod(0o700)
    retry = pc("pacman", "--yes", script="remove.sh")
    assert retry.returncode == 0 and not menu.exists(), retry.all


@pytest.mark.parametrize("interrupted", [False, True])
def test_update(tmp_path, interrupted):
    """A copy made with git gets what is new, and one with changes of its own is left alone."""
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main"]
    env = {**os.environ, "HOME": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}

    def g(at, *a):
        return subprocess.run([*git, *a], cwd=at, env=env, capture_output=True, text=True, timeout=30, check=True)
    far, near = tmp_path / "far", tmp_path / "near"
    (far / "linux").mkdir(parents=True)
    shutil.copy(TOP / "update.sh", far / "linux")
    (far / "linux/VERSION").write_text("1.0\n")
    ran = tmp_path / "ran"
    (far / "linux/install.sh").write_text(f'#!/bin/sh\necho "$@" >>"{ran}"\ntest ! -f "$HOME/fail"\n')
    (far / "linux/install.sh").chmod(0o755)
    g(far, "init")
    g(far, "add", ".")
    g(far, "commit", "-m", "one")
    subprocess.run([*git, "clone", "-q", str(far), str(near)], env=env, check=True, timeout=30)

    def update():
        return subprocess.run([str(near / "linux/update.sh")], env=env, capture_output=True, text=True, timeout=30)
    assert "newest version already" in update().stdout and not ran.exists()
    (far / "linux/VERSION").write_text("1.1\n")
    (far / "linux/new").write_text("x")
    g(far, "add", ".")
    g(far, "commit", "-m", "Something new")
    (near / "linux/VERSION").write_text("mine\n")
    r = update()
    assert r.returncode == 1 and "You changed files" in r.stderr and (near / "linux/VERSION").read_text() == "mine\n"
    (near / "linux/VERSION").write_text("1.0\n")
    fail = tmp_path / "fail"
    if interrupted:
        fail.touch()
    r = update()
    assert r.returncode == int(interrupted) and "Something new" in r.stdout and (near / "linux/new").exists()
    assert ran.read_text().splitlines() == ["--keep"]
    if interrupted:
        fail.unlink()
        (near / "linux/new").write_text("mine")
        assert update().returncode == 1 and ran.read_text().splitlines() == ["--keep"]
        (near / "linux/new").write_text("x")
        r = update()
        assert r.returncode == 0 and ran.read_text().splitlines() == ["--keep", "--keep"], r.stdout + r.stderr
    assert "newest version already" in update().stdout and len(ran.read_text().splitlines()) == 1 + interrupted
    if not interrupted:
        # An older updater could be killed after the pull and before recording anything in .git.
        venv = tmp_path / "data/terppilot/venv"
        env.update(XDG_DATA_HOME=str(tmp_path / "data"), TERPPILOT_VENV="")
        record = venv / "lib/python3.12/site-packages/terppilot.pth"
        record.parent.mkdir(parents=True)
        (venv / "pyvenv.cfg").touch()
        (venv / "unfinished").touch()
        link = tmp_path / ".local/bin/terppilot"
        link.parent.mkdir(parents=True)
        link.symlink_to(near / "linux/terppilot")
        record.write_text(f"{far}/linux\n")
        assert update().returncode == 0 and ran.read_text().splitlines() == ["--keep"]
        record.write_text(f"{near}/linux\n")
        r = update()
        assert r.returncode == 0 and "Retrying unfinished" in r.stdout
        assert ran.read_text().splitlines() == ["--keep", "--keep"]
        (venv / "unfinished").unlink()  # The stand-in installer does not clear it.
        assert "newest version already" in update().stdout and len(ran.read_text().splitlines()) == 2


def test_a_word_for_the_running_program_is_not_held_up(tmp_path):
    """`terppilot talk` may be what a key starts, so Python is started once for it, not also to look what is there."""
    mine, log = tmp_path / "venv/bin/python", tmp_path / "log"
    mine.parent.mkdir(parents=True)
    mine.write_text(f'#!/bin/sh\necho x >>{log}\nexec {sys.executable} "$@"\n')
    mine.chmod(0o755)
    env = {**os.environ, "HOME": str(tmp_path), "TERPPILOT_VENV": str(tmp_path / "venv"), "TERPPILOT_HOME": str(tmp_path), "XDG_RUNTIME_DIR": str(tmp_path)}
    r = subprocess.run([str(TOP / "terppilot"), "talk"], env=env, capture_output=True, text=True, timeout=30)
    assert "is not running" in r.stderr and log.read_text() == "x\n"
    mine.write_text("#!/bin/sh\nexit 1\n")                             # broken: another Python takes over where it can, and says what is wrong where not
    r = subprocess.run([str(TOP / "terppilot"), "version"], env={**env, "TERPPILOT_PYTHON": sys.executable}, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and r.stdout.strip()


def test_login_from_a_package(tmp_path, monkeypatch):
    """With a .deb the entry of the menu is there for everybody, until the user's own setup writes one."""
    from terp import login
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "d"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "c"))
    monkeypatch.setattr(login, "PACKAGED", tmp_path)
    (tmp_path / login.NAME).write_text("[Desktop Entry]\nExec=/usr/bin/terppilot\nX-TerpPilot=yes\n")
    login.set_on(True)
    assert login.is_on() and "Exec=/usr/bin/terppilot --quiet" in login.file().read_text()
    (tmp_path / "d/applications").mkdir(parents=True)
    (tmp_path / "d/applications" / login.NAME).write_text("x")
    assert login.menu() == tmp_path / "d/applications" / login.NAME


def test_one_version_everywhere():
    """What is in linux/VERSION, and not that of the Windows program."""
    version = (TOP / "VERSION").read_text().strip()
    assert re.fullmatch(r"\d+\.\d+\.\d+", version)
    r = subprocess.run([str(TOP / "terppilot"), "version"], env={**os.environ, "TERPPILOT_PYTHON": sys.executable}, capture_output=True, text=True, timeout=30)
    assert r.stdout.strip() == version
    r = subprocess.run(["bash", "-c", '. "$1"; echo "$pkgver"', "-", str(TOP / "packaging/PKGBUILD")], capture_output=True, text=True, timeout=30)
    assert r.stdout.strip() == version
    if shutil.which("rpmspec"):
        r = subprocess.run(["rpmspec", "--define", f"_specdir {TOP / 'packaging'}", "-q", "--srpm", "--qf", "%{version}", str(TOP / "packaging/terppilot.spec")], capture_output=True, text=True, timeout=30)
        assert r.stdout.strip() == version, r.stderr


@pytest.mark.skipif(not shutil.which("dpkg-deb"), reason="no dpkg-deb")
def test_deb(tmp_path):
    """The package holds the program and nothing of whoever built it, runs no script of its own, and the launcher in it starts."""
    r = subprocess.run([str(TOP / "packaging/build_deb.sh"), str(tmp_path)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    deb = r.stdout.strip()
    root = tmp_path / "root"
    subprocess.run(["dpkg-deb", "-R", deb, str(root)], check=True, timeout=60)
    assert {f.name for f in (root / "DEBIAN").iterdir()} == {"control", "md5sums"}
    control = (root / "DEBIAN/control").read_text()
    assert f"Version: {(TOP / 'VERSION').read_text().strip()}\n" in control
    must = re.search(r"^Depends: (.*)$", control, re.M)[1]
    assert "python3-gi" in must and "python3-xlib" in must and "tesseract-ocr" not in must and "tesseract-ocr" in re.search(r"^Recommends: (.*)$", control, re.M)[1]
    here = root / "usr/share/terppilot"
    assert not list(here.rglob("__pycache__")) and not (here / "tests").exists() and not (here / "data").exists() and all(not f.stat().st_mode & 0o022 for f in root.rglob("*") if not f.is_symlink())
    assert os.readlink(root / "usr/bin/terppilot") == "../share/terppilot/terppilot"
    env = {**os.environ, "HOME": str(tmp_path), "TERPPILOT_PYTHON": sys.executable, "TERPPILOT_VENV": str(tmp_path / "none"), "PYTHONDONTWRITEBYTECODE": "1"}
    r = subprocess.run([str(root / "usr/bin/terppilot"), "setup", "--help"], env=env, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and "--brain" in r.stdout
