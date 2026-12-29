"""The first ten minutes, on PCs that are not this one: no Python, no winget, no internet, a full folder name, somebody who stops halfway. All with stand-ins:
nothing is downloaded or installed, no window opens, and nothing outside the temp folder is written.

    python lab/install_test.py            everything, about three minutes
    python lab/install_test.py getting    only the parts with that word in their name
"""
import builtins
import contextlib
import functools
import hashlib
import http.server
import importlib.util
import io
import json
import msvcrt
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import types
import zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
PUBLIC = Path(__file__).resolve().parents[1]                    # the public tree, or release/public in the project itself
FLAT = PUBLIC.parents[1] if PUBLIC.name == "public" else None
HOME = Path(os.path.realpath(tempfile.mkdtemp(prefix="install-", dir=os.environ.get("INSTALL_TEST"))))         # by its long name: on GitHub's machines the temp folder is given as RUNNER~1, and the setup says it in full
NOTES = "OnlyTerp.TerpPilot.Lab." + HOME.name         # the name in Windows' notifications, never the real one
WINDOWS = os.environ["SystemRoot"]
SYSTEM = WINDOWS + r"\System32"
POWERSHELL = SYSTEM + r"\WindowsPowerShell\v1.0\powershell.exe"
HIDDEN = dict(capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=0x08000000)
LOCAL = ("-Brain", "claude", "-Voice", "none")
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen}"[-1800:], flush=True)


def tree(name, venv=None, needs="# nothing to install in a test\n"):
    """A fresh copy, as somebody has it who just unpacked the ZIP. venv: take the Python from that other copy."""
    to = HOME / name
    to.mkdir(parents=True, exist_ok=True)
    shutil.copyfile((FLAT or PUBLIC) / "VERSION", to / "VERSION")
    for f in ("install.cmd", "start.cmd", "update.cmd", "remove.cmd", "get.ps1", "README.md", "CHANGELOG.md"):
        if (PUBLIC / f).is_file():
            shutil.copyfile(PUBLIC / f, to / f)
    shutil.copytree(PUBLIC / "src", to / "src", ignore=shutil.ignore_patterns("node_modules", "__pycache__"))
    for f in ("parts.py", "accounts.py", "swap.py") if FLAT else ():
        (to / "src" / f).write_text((FLAT / f).read_text("utf-8").replace('or HERE / "data" / "setup.toml"', 'or HERE.parent / "data" / "setup.toml"'), "utf-8")
    script = (to / "src/install.ps1").read_text("utf-8")            # it would find the programs of this PC again
    script = re.sub(r"(?s)function Ask-Card\(.*?\n\}", "function Ask-Card { nvidia-smi }", script, count=1)          # started as a program it would be the real one
    (to / "src/install.ps1").write_text(re.sub(r"(?s)function Update-Path \{.*?\n\}", "function Update-Path {}", script, count=1), "utf-8")
    for f in "install.ps1", "remove.ps1":           # and not the Start menu and desktop of whoever runs this
        script = (to / "src" / f).read_text("utf-8")
        for name in "Programs", "Desktop":
            script = script.replace(f"[Environment]::GetFolderPath('{name}')", f'"$env:USERPROFILE\\{name}"')
        script = script.replace("[Environment]::GetFolderPath($where)", '"$env:USERPROFILE\\$where"').replace(r"AppUserModelId\OnlyTerp.TerpPilot", rf"AppUserModelId\{NOTES}")
        (to / "src" / f).write_text(script, "utf-8")
    (to / "src/shell").mkdir(exist_ok=True)
    (to / "src/shell/package.json").write_text('{"devDependencies": {"electron": "44.13.3"}}', "utf-8")
    (to / "src/app.py").write_text('import sys, pathlib; pathlib.Path(__file__).with_name("started").write_text(sys.argv[0], "utf-8")\n', "utf-8")
    (to / "src/doctor.py").write_text('import os, sys; print("    PASS  stand-in"); sys.exit(int(os.environ.get("DOCTOR", 0)))\n', "utf-8")
    (to / "requirements.txt").write_text(needs, "utf-8")
    if venv:
        shutil.copytree(venv / ".venv", to / ".venv")
    return to


# Everything that could reach the internet or change this PC, as a function that only writes down that it was called. Functions win over programs.
STAND = r"""
function global:Log($t) { [IO.File]::AppendAllText($env:STAND_LOG, "$t`n") }
function global:winget { Log "winget $args"; $global:LASTEXITCODE = 1 }
function global:npm { Log "npm $args"; $global:LASTEXITCODE = 1 }
function global:npm.cmd { Log "npm $args"; $global:LASTEXITCODE = 1 }
function global:cmd { Log "cmd $args"; $global:LASTEXITCODE = 1 }
function global:powershell { Log "powershell $args$(if ($env:CUA_DRIVER_RS_VERSION) { " [driver $env:CUA_DRIVER_RS_VERSION]" })"; $global:LASTEXITCODE = 1 }
function global:nvidia-smi { $env:STAND_CARD }
function global:Start-Process { Log "start $args" }
function global:Invoke-RestMethod { throw 'nothing answers here' }
function global:Invoke-WebRequest { param([switch]$UseBasicParsing, $Uri, $OutFile, $ErrorAction)
    if ("$Uri" -like 'http://127.0.0.1:*') { return Microsoft.PowerShell.Utility\Invoke-WebRequest -UseBasicParsing $Uri -OutFile $OutFile -ErrorAction Stop }
    Log "web $Uri"
    if ($env:STAND_OFFLINE) { throw 'The remote name could not be resolved' }
    if ($env:STAND_HUB) {       # GitHub is a small server on this PC then
        $there = "$Uri" -replace '^https://github\.com/OnlyTerp/TerpPilot/', "$env:STAND_HUB/" -replace '^https://api\.github\.com/repos/OnlyTerp/TerpPilot/', "$env:STAND_HUB/api/"
        return Microsoft.PowerShell.Utility\Invoke-WebRequest -UseBasicParsing $there -OutFile $OutFile -ErrorAction Stop }
    if ("$Uri" -like '*.zip') { Copy-Item -LiteralPath $env:STAND_ZIP $OutFile } else { [IO.File]::WriteAllText($OutFile, "# $Uri`nparam([switch]`$NoAutoStart, [switch]`$NoConnect)") } }
function global:New-Object { param($TypeName, $ArgumentList, $ComObject)
    if (-not $ComObject) { if ($null -ne $ArgumentList) { return Microsoft.PowerShell.Utility\New-Object $TypeName -ArgumentList $ArgumentList } else { return Microsoft.PowerShell.Utility\New-Object $TypeName } }
    [pscustomobject]@{} | Add-Member ScriptMethod CreateShortcut { param($p)
        if (-not "$p".StartsWith("$env:USERPROFILE\", 'OrdinalIgnoreCase')) { throw "an icon outside this test: $p" }
        Log "icon $([IO.Path]::GetFileName([IO.Path]::GetDirectoryName($p)))\$([IO.Path]::GetFileName($p))"
        (Microsoft.PowerShell.Utility\New-Object -ComObject WScript.Shell).CreateShortcut($p) } -PassThru }
function global:Get-Command { param($Name, $ErrorAction)
    if ($env:STAND_AWAY -and $Name -in ($env:STAND_AWAY -split ',')) { return }
    Microsoft.PowerShell.Core\Get-Command $Name -ErrorAction SilentlyContinue }
"""


def quoted(path):
    return "'" + str(path).replace("'", "''") + "'"


def run(script, *args, more="", answers="", home="home", **env):
    """(what it said, exit code, which programs it called)."""
    log, me, file = HOME / "log.txt", HOME / home, HOME / "run.ps1"
    log.write_text("", "utf-8")
    for d in ("AppData/Local/Temp", "AppData/Roaming", "Programs", "Desktop"):
        (me / d).mkdir(parents=True, exist_ok=True)
    env = {**dict(SystemRoot=WINDOWS, SystemDrive="C:", ComSpec=SYSTEM + r"\cmd.exe", PATHEXT=".COM;.EXE;.BAT;.CMD", ProgramFiles=str(me / "programs"), ProgramData=str(me / "all"),
                  PATH=f"{SYSTEM};{WINDOWS};{SYSTEM}\\WindowsPowerShell\\v1.0", USERNAME=os.environ["USERNAME"], USERPROFILE=str(me), HOMEDRIVE="Z:", HOMEPATH="\\",
                  LOCALAPPDATA=str(me / "AppData/Local"), APPDATA=str(me / "AppData/Roaming"), TEMP=str(me / "AppData/Local/Temp"), TMP=str(me / "AppData/Local/Temp"),
                  STAND_LOG=str(log), STAND_CARD="0", STAND_ZIP=str(HOME / "main.zip"),
                  # and should something real be started after all, it reaches nothing
                  HTTPS_PROXY="http://127.0.0.1:9", HTTP_PROXY="http://127.0.0.1:9", NO_PROXY="127.0.0.1,localhost", PIP_RETRIES="1", PIP_DEFAULT_TIMEOUT="3", ELECTRON_MIRROR="http://127.0.0.1:9"), **env}
    file.write_text(f"{STAND}\n{more}\n& {quoted(script)} {' '.join(args)}\nexit $LASTEXITCODE", "utf-8-sig")
    r = subprocess.run([POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(file)], input=answers, env=env, timeout=300, cwd=HOME, **HIDDEN)
    return r.stdout + r.stderr, r.returncode, log.read_text("utf-8")


def icon(at, starts=None):
    """(program, arguments) of an icon. starts: makes one for that program first."""
    do = "$l=(New-Object -ComObject WScript.Shell).CreateShortcut($env:L); if ($env:T) { $l.TargetPath=$env:T; $l.Save() }; $l.TargetPath; $l.Arguments"
    r = subprocess.run([POWERSHELL, "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + do], env=dict(os.environ, L=str(at), T=str(starts or "")), **HIDDEN)
    return (r.stdout.splitlines() + ["", ""])[:2]


def setup(root, *args, **more):
    return run(root / "src/install.ps1", *args, **more)


def cmd(file, *args, answers="", **more):
    """One of the .cmd files, as a double-click starts it."""
    line = f'"{SYSTEM}\\cmd.exe" /c ""{file}" {" ".join(args)}"'
    return subprocess.run(line, input=answers, **more, **HIDDEN)


def clean_install():
    """A folder with everything in its name that a name can have."""
    global first
    first = tree("Zoë & José [new] (1) 100% don't!")
    said, code, called = setup(first, *LOCAL, "-Yes", "-Shortcut", home="Zoë Müller")
    check("a folder with spaces, accents, brackets, & and an apostrophe", code == 0 and "Ready." in said, said)
    check("  the voice is off: the last line says how to type", "press Ctrl+Alt+K and type: Open YouTube" in said and "Ctrl+Alt+L" not in said, said[-400:])
    check("  the settings are there", 'use = "claude"' in (first / "data/setup.toml").read_text("utf-8"))
    check("  Cua Driver: its maker's script, saved first and run from the file, without starting with Windows",
          "web https://cua.ai/driver/install.ps1" in called and re.search(r"powershell .*-File .*cua-driver\.ps1 -NoAutoStart", called) and (first / "data/installers/cua-driver.ps1").is_file(), called)
    check("  and without adding it to other programs. A switch that the script does not have is left out", "-NoConnect" in called and "-NoTest" not in called, called)
    asked = re.findall(r"cua-driver\.ps1.*?(?: \[driver ([\d.]+)\])?$", called, re.M); told = re.findall(r"CUA_DRIVER_RS_VERSION = '([\d.]+)'", (PUBLIC / "docs/PROBLEMS.md").read_text("utf-8"))
    check("  the version of it that this one was tested with, as PROBLEMS.md says too, and only when that does not arrive the newest", len(told) == 1 and asked == [told[0], ""] and "Trying the newest one" in said, (asked, told))
    check("  Claude Code: its maker's package first, its script only after that", 0 < called.find("Anthropic.ClaudeCode") < called.find("claude.ai/install.ps1"), called)
    check("  nothing is downloaded and run in one line", not re.search(r"(?i)-Command|\biex\b|Invoke-Expression", called), called)
    check("  what did not arrive is said, with another way", "It is not there yet" in said and "https://code.claude.com/docs/en/setup" in said, said)
    me = HOME / "Zoë Müller"
    for where in "Programs", "Desktop":
        out = icon(me / where / "TerpPilot.lnk")
        check(f"  the icon starts this copy: {where}", out[0] == str(first / ".venv/Scripts/pythonw.exe") and str(first / "src/start.py") in out[1] and "-E " in out[1], out)
    check("  and it says how to find it", "press the Windows key, type TerpPilot and press Enter" in said, said)
    check("  and that it put one there, with the way to take it away", "an icon in your Start menu now. remove.cmd" in said and "an icon on your desktop now" in said, said)
    (me / "Programs/TerpPilot.lnk").unlink()
    icon(me / "Desktop/TerpPilot.lnk", HOME / "moved away/.venv/Scripts/pythonw.exe")
    said, code, called = setup(first, "-Keep", home="Zoë Müller")
    check("-Keep: an icon that is gone from the Start menu, or that starts nothing any more, is put right", all(icon(me / w / "TerpPilot.lnk")[0] == str(first / ".venv/Scripts/pythonw.exe") for w in ("Programs", "Desktop")), said + called)
    other = HOME / "another copy.exe"
    other.write_text("x")
    for where in "Programs", "Desktop":
        icon(me / where / "TerpPilot.lnk", other)
    setup(first, "-Keep", home="Zoë Müller")
    check("  the icons of a second copy that is still there stay its own", all(icon(me / w / "TerpPilot.lnk")[0] == str(other) for w in ("Programs", "Desktop")))
    (me / "Desktop/TerpPilot.lnk").unlink()
    setup(first, "-Keep", home="Zoë Müller")
    check("  and one that he took off his desktop does not come back", not (me / "Desktop/TerpPilot.lnk").exists())
    said, code, called = setup(first, "-Keep")
    check("twice: only what is missing is asked for, and it ends well", code == 0 and "Making a Python" not in said, said)
    check("  without -Yes and with nobody there, nothing is installed", not re.search("winget|npm|powershell|web", called) and "nobody is here to answer" in said, called + said)


def by_hand():
    """Somebody who double-clicks install.cmd and answers."""
    root = tree("by hand", first)
    said, code, called = setup(root, *LOCAL, answers="n\nn\ny\n", DOCTOR="2")
    check("every question comes before the long wait", 0 < said.rfind("official installer") < said.find("Python packages"), said)
    check("  it says what Cua Driver is for before it asks, and after the last question that it was the last, and how long it takes",
          said.find("To click and type in your apps, TerpPilot needs Cua Driver") < said.find("https://cua.ai/driver/install.ps1?") and said.rfind("official installer") < said.find("No more questions until it is done.") < said.find("Python packages") and "than the 3 minutes" in said, said)
    check("  one question for both ways to Claude Code", "Install it with winget, Anthropic.ClaudeCode, or if that fails with its official installer, https://claude.ai/install.ps1?" in said, said)
    check("a no is taken, and it says what that costs", "Left out. Without it" in said and "Left out. TerpPilot cannot start" in said and "web" not in called, said + called)
    check("only the sign-in missing: ready, an icon, and it starts when you say so", code == 0 and "Ready, except for signing in" in said and "icon Programs\\TerpPilot.lnk" in called and "desktop?" not in said and "start " in called and "start.py" in called, said + called)
    check("  without -WorkingDirectory, where Windows PowerShell takes [ ] in the name of the folder for a pattern", "-WorkingDirectory" not in called, called)
    check("  after the long wait there is one question, and then what comes next", re.findall(r"(.+\?) \[Y/n\]", said[said.find("Python packages"):]) == ["    Start it now?"] and "It is starting" in said and "click Sign in on it, then press Ctrl+Alt+K and type: Open YouTube" in said, said)
    said, code, called = setup(root, *LOCAL, answers="stop\nnyet\nJA\n\nn\nn\nn\n", STAND_AWAY="winget,npm.cmd")
    check("a word that is neither yes nor no is no yes: it asks again", said.count("Run its official installer, https://cua.ai") == 2 and "type y for yes" in said and "Left out. Without it" in said, said)
    check("  a yes in another language is one", "Left out. TerpPilot cannot start" not in said and "web https://claude.ai/install.ps1" in called and "cua.ai" not in called, said + called)
    said, code, called = setup(root, *LOCAL, answers=".\n ! \n \n" + "n\n" * 4)
    check("  punctuation and spaces alone never agree to install the driver", said.count("Run its official installer, https://cua.ai") == 3 and "Left out. Without it" in said and "cua.ai" not in called, said + called)
    said, code, called = setup(root, *LOCAL, answers="stop\n" * 6)
    check("  the third time it is a no", said.count("counts as a no") == 2 and "web" not in called and "winget" not in called, said + called)
    (root / "data/setup.toml").write_text('[brain]\nuse = "claude"\n[voice]\nuse = "local"\n[ears]\nuse = "off"\n', "utf-8")
    said, code, called = setup(root, "-Keep", answers="n\nn\nn\n")
    check("  not started: how to do that later, and what to say", code == 0 and "start " not in called and "To start it, press the Windows key" in said and "Ctrl+Alt+L and say: Open YouTube" in said, said + called)
    said, code, called = setup(root, "-Keep", answers="n\nn\ny\n", TERPPILOT_STARTS="1")
    check("  run by update.cmd or start.cmd, which start it themselves: not asked here as well, and still told what to say", code == 0 and "Start it now?" not in said and "start " not in called and "Ctrl+Alt+L and say: Open YouTube" in said, said + called)
    # doctor.py, once for each look: what it says and how it ends
    looks = """import pathlib, sys
assert sys.argv[1:] == ["--patience", "720"], sys.argv
seen = pathlib.Path(__file__).with_name("looks")
n = seen.stat().st_size if seen.exists() else 0
seen.write_text("x" * (n + 1))
print("    FIX   Signed in to Claude\\n          Run start.cmd")
said = {}
print(*("    " + s for s in said[min(n, len(said) - 1)]), sep="\\n")
sys.exit(int(len(said[min(n, len(said) - 1)]) > 1))
"""

    def ends(*said, answers="", args=("-Keep",)):
        (root / "src/looks").unlink(missing_ok=True)
        (root / "src/doctor.py").write_text(looks.replace("said = {}", f"said = {said!r}"), "utf-8")
        return setup(root, *args, answers=answers)
    fine, sound, driver = ("PASS  all",), ("FIX   Voice on this PC", "      Windows Settings, Speech: add a voice"), ("FIX   Cua Driver", "      Run in the TerpPilot folder: .\\install.cmd -Keep")
    said, code, _ = ends(sound, fine, answers="n\nn\ny\nn\n")
    after = said[said.find("Almost"):]
    check("something is missing: the one thing to do, not the sign-in, and it looks again when that is done", code == 0 and "Windows Settings, Speech: add a voice" in after and "Signed in" not in after[:after.find("Health check")] and "Ready." in after, said)
    said, code, _ = ends(sound, answers="n\nn\nn\n")
    check("  a no: it ends there, and says how to look again", code == 1 and said.count("Health check") == 1 and "Later: install.cmd -Keep" in said and "--report" in said, said)
    said, code, _ = ends(driver, fine, answers="n\nn\ny\n" + "n\n" * 3)
    check("  what setup itself can put back, it does at once, and keeps the settings", code == 0 and "Do that now?" in said and said.count("Python packages.") == 2 and "What it runs on" not in said and "Ready." in said, said)
    said, code, _ = ends(("FIX   Python packages: numpy", "      Install Microsoft's runtime", "FIX   Settings: first line", "second line", "      Correct it", "", "Do this first, for: Settings, Voice", "  Correct data/setup.toml", "Then open a new window and run this check again."), answers="n\nn\nn\n")
    after = said[said.find("Almost"):]
    check("  doctor.py knows what comes first: that one is shown, once", code == 1 and "Settings, Voice" in after and "Correct data/setup.toml" in after and "runtime" not in after and "Do this first" not in said and "open a new window" not in said, said)
    said, code, _ = ends(driver, args=("-Keep", "-Yes"))
    check("  with -Yes it never goes round in circles", code == 1 and said.count("Health check") == 1 and "[Y/n]" not in said, said)


def cut_off():
    root = tree("cut off", first)
    (root / ".venv/unfinished").write_text("")
    said, code, _ = setup(root, *LOCAL, "-Yes")
    check("stopped while packages went in: a fresh Python, then on", code == 0 and "cut off halfway" in said and not (root / ".venv/unfinished").exists(), said)
    shutil.rmtree(root / ".venv/Lib/site-packages/pip")
    said, code, _ = setup(root, "-Keep", "-Yes")
    check("stopped while its Python was made: made again", code == 0 and "cut off halfway" in said, said)
    cfg = root / ".venv/pyvenv.cfg"
    cfg.write_text(re.sub(r"(?m)^(home|executable|command) = .*", r"\1 = nowhere", cfg.read_text("utf-8")), "utf-8")
    said, code, _ = setup(root, "-Keep", "-Yes")
    check("the Python it came from was uninstalled: made again", code == 0 and "is gone" in said, said)
    check("  the settings are still there", (root / "data/setup.toml").is_file())


def the_ears():
    """-Gpu, as PROBLEMS.md says to somebody whom it mishears. Without the network there is no model to fetch, but the setting is written first."""
    root = tree("the ears", first)
    said, _, _ = setup(root, "-Brain", "claude", "-Voice", "local", "-Gpu", "off", "-Yes")
    s = tomllib.loads((root / "data/setup.toml").read_text("utf-8"))
    check("-Gpu off gets as far as the settings", s["ears"].get("device") == "cpu" and "unrecognized" not in said, f"{s} {said}")
    check("  with a voice the last line says how to talk", "press Ctrl+Alt+L and say: Open YouTube" in said, said[-400:])


def the_runtime():
    """A new Windows has no Visual C++ runtime, and one of the packages does not load without it, whether he talks or types."""
    root, away = tree("the runtime", first), "function global:Test-Path { if (\"$args\" -like '*msvcp140_1.dll*') { return $false }; Microsoft.PowerShell.Management\\Test-Path @args }"
    for voice in "none", "local":
        said, _, called = setup(root, "-Brain", "claude", "-Voice", voice, "-Gpu", "off", "-Yes", more=away)
        check(f"without Microsoft's runtime, voice {voice}: setup gets it", "winget install -e --id Microsoft.VCRedist.2015+.x64" in called and "Not there yet" in said, called)
    check("  with it: not asked about", "VCRedist" not in setup(root, *LOCAL, "-Yes")[2])


def no_python():
    root = tree("no python")
    said, code, called = setup(root, *LOCAL, "-Yes", STAND_AWAY="py,python,winget")
    check("no Python and no winget: says exactly which one to get", code == 1 and "python-3119" in said and "winget" not in called, said)
    said, code, called = setup(root, *LOCAL, "-Yes", STAND_AWAY="py,python")
    exe = "https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe"
    check("no Python, winget fails: for this user, for Intel and AMD, not through the Store", re.search(r"winget .*Python\.Python\.3\.11 --source winget --scope user --architecture x64", called) and code == 1, called)
    check("  without the launcher, which goes in for everybody and would ask for an administrator", "--custom Include_launcher=0" in called, called)
    check("  then python.org itself. What is not signed by its makers is never started", f"web {exe}" in called and "not signed by" in said and "start " not in called and not list((HOME / "home/AppData/Local/Temp").rglob("python-*.exe")), said + called)
    signed = """function global:Get-AuthenticodeSignature { [pscustomobject]@{ Status = '%s'; SignerCertificate = [pscustomobject]@{ Subject = 'CN=%s, O=x' } } }
function global:Start-Process { Log "start $args"; %s }"""
    for status, who in ("Valid", "Somebody Else"), ("HashMismatch", "Python Software Foundation"):
        said, code, called = setup(root, *LOCAL, "-Yes", more=signed % (status, who, "[pscustomobject]@{ ExitCode = 0 }"), STAND_AWAY="py,python,winget")
        check(f"  {status}, signed by {who}: not started", "not signed by" in said and "start " not in called and code == 1, said + called)
    said, code, called = setup(root, *LOCAL, "-Yes", more=signed % ("Valid", "Python Software Foundation", "[pscustomobject]@{ ExitCode = 1603 }"), STAND_AWAY="py,python,winget")
    check("  the real one: for this user alone, without the part that wants an administrator", "InstallAllUsers=0 Include_launcher=0" in called and "PrependPath=0" in called and "1603" in said and code == 1, said + called)
    check("  out of a new folder of its own, which is gone afterwards", re.search(r"start .*[\\/]terppilot-[0-9a-f]{32}[\\/]python-3\.11\.9-amd64\.exe ", called) and not list((HOME / "home/AppData/Local/Temp").glob("terppilot-*")), called)
    said, code, called = setup(root, *LOCAL, "-Yes", more=signed % ("Valid", "Python Software Foundation", "[pscustomobject]@{ ExitCode = 1625 }"), STAND_AWAY="py,python,winget")
    check("  a rule forbids it: says who can help, and not to click Install Now, which ends the same way", code == 1 and "Ask whoever manages this PC" in said and "Install Now" not in said, said)
    said, code, called = setup(root, *LOCAL, "-Yes", more=signed % ("Valid", "Python Software Foundation", "throw (New-Object ComponentModel.Win32Exception 225).Message"), STAND_AWAY="py,python,winget")
    check("  security software stops it: said, and no other way is shown", code == 1 and "security software on this PC stopped" in said and "python-3119" not in said, said)
    for number, want in (-1978335174, "Whoever manages this PC"), (-1978335187, "security software on this PC stopped"):
        said, code, called = setup(root, *LOCAL, "-Yes", more=f"function global:winget {{ $global:LASTEXITCODE = {number} }}", STAND_AWAY="py,python")
        check(f"  winget was not allowed to ({number}): not tried another way", code == 1 and want in said and "web " not in called, said + called)
    check("  each time the one for Intel and AMD, which an ARM PC runs as well", len(re.findall("Python\\.Python\\.3\\.11 .*--architecture x64", called)) == 2, called)
    said, code, called = setup(root, *LOCAL, answers="n\n", STAND_AWAY="py,python")
    check("no Python and a no: asked once, and nothing is fetched", said.count("Python 3.11 is missing") == 1 and "winget" not in called and "web" not in called and code == 1, said + called)
    said, code, called = setup(root, *LOCAL, "-Yes", more="function global:py { $global:LASTEXITCODE = 0; '' }", STAND_AWAY="python,winget")          # what it says for one that does not fit
    check("only a Python that does not fit: not taken", code == 1 and "next to any other Python" in said and not (root / ".venv").exists(), said)


def no_way_through():
    root = tree("offline", first, "a-package-that-is-not-there==1.0\n")
    said, code, _ = setup(root, *LOCAL, "-Yes")
    check("no way to the packages: in plain words, and it stops there", code == 1 and ("HTTPS_PROXY" in said or "internet connection" in said) and "Health check" not in said, said)
    check("  that does not count as cut off", not (root / ".venv/unfinished").exists())
    script = (PUBLIC / "src/install.ps1").read_text("utf-8")
    body = script[script.index("$Stopped ="):script.index("$env:PYTHONUTF8")] + script[script.index("function Get-Why"):script.index("function Update-Path")]
    for text, want in [("ERROR: Could not install packages due to an OSError: [WinError 5] Access is denied", "Another program holds"), ("OSError: [Errno 28] No space left on device", "disk is full"),
                       ("ProxyError('Cannot connect to proxy.', OSError('Tunnel connection failed: 407 Proxy Authentication Required'))", "wants a sign-in"), ("The remote server returned an error: (407) Proxy Authentication Required.", "wants a sign-in"),
                       ("  Downloading x-1.0-py3-none-any.whl (407 kB)\nProxyError('Cannot connect to proxy.', NewConnectionError())", "HTTPS_PROXY to its address"),
                       ("SSLError(SSLCertVerificationError(1, 'CERTIFICATE_VERIFY_FAILED", "encrypted"), ("NewConnectionError: getaddrinfo failed\nERROR: No matching distribution found for x", "internet"),
                       ("ERROR: No matching distribution found for x", "Python 3.11"), ("(from versions: none)\nERROR: No matching distribution", "pypi.org did not answer"), ("NameResolutionFailure Der Remotename", "internet"), ("SendFailure Die zugrunde liegende Verbindung", "internet"),
                       ("ERROR: Could not install packages due to an OSError: [Errno 13] Permission denied: 'x'", "Another program holds"),
                       ("Dieses Skript wurde blockiert.\n    + FullyQualifiedErrorId : ScriptContainedMaliciousContent", "security software"), ("OSError: [WinError 4551] Eine Richtlinie hat diese Datei blockiert", "security software"), ("[WinError 225] the file contains a virus", "security software"), ("what is this", "lines above")]:
        r = subprocess.run([POWERSHELL, "-NoProfile", "-Command", body + "\nGet-Why $env:SAID"], env=dict(os.environ, SAID=text), **HIDDEN)
        check(f"  {text[:46]!r}: {want}", want in r.stdout, r.stdout + r.stderr)
    for number, want in (0x80070070, "disk is full"), (0x800700E1, "security software"), (0x80070020, "Another program holds"):          # what .NET says is in the language of the PC, its number is not
        r = subprocess.run([POWERSHELL, "-NoProfile", "-Command", f"{body}\nGet-Why (@(Get-Codes (New-Object Exception 'Fehler', (New-Object IO.IOException 'Das ging nicht.', ({number - 2 ** 32})))) -join ' ')"], **HIDDEN)
        check(f"  0x{number:X} in another language: {want}", want in r.stdout, r.stdout + r.stderr)
    r = subprocess.run([POWERSHELL, "-NoProfile", "-Command", body + "\nGet-Why (@(Get-Codes (New-Object Exception ('Fehler: ' + (New-Object ComponentModel.Win32Exception 225).Message))) -join ' ')"], **HIDDEN)
    check("  only Windows' own words for a virus, whatever the language", "security software" in r.stdout, r.stdout + r.stderr)
    said, _, _ = setup(first, "-Keep", "-Yes", more="function global:powershell { 'Dieses Skript wurde blockiert.'; '    + FullyQualifiedErrorId : ScriptContainedMaliciousContent'; $global:LASTEXITCODE = 1 }")
    check("a scanner that stops the script and leaves the file: said, on a German Windows too, and not tried again", "security software on this PC stopped" in said and "Trying the newest one" not in said, said)
    said, _, _ = setup(first, "-Keep", "-Yes", more="function global:powershell { Remove-Item -LiteralPath $args[[array]::IndexOf($args, '-File') + 1]; 'gone' }")          # what it looks like when a virus scanner takes the script
    check("security software stops a step: said, with the maker's own page", "security software on this PC stopped" in said and "https://cua.ai/docs/cua-driver" in said, said)
    check("  and no other version is tried after that", "Trying the newest one" not in said, said)
    root = tree("taken away", first)
    said, code, called = setup(root, "-Keep", "-Yes", more="function global:powershell { Log \"powershell $args\"; Remove-Item -LiteralPath $env:TAKEN }", TAKEN=str(root / ".venv/Scripts/python.exe"))
    check("a scanner takes its Python halfway: the check at the end cannot start, and that is no Ready", code == 1 and "Ready" not in said and "Almost" in said and not (root / ".venv/Scripts/python.exe").exists(), said)
    check("  somebody else's installer cannot wait for an answer to a question that nobody sees", "-NonInteractive" in called, called)
    root = tree("held back", first)
    (root / "src/doctor.py").write_text(r'print("    FIX   Cua Driver\n          Run in the TerpPilot folder: .\\install.cmd -Keep"); raise SystemExit(1)', "utf-8")
    said, code, _ = setup(root, "-Keep", answers="y\n" * 6, more="function global:powershell { Remove-Item -LiteralPath $args[[array]::IndexOf($args, '-File') + 1]; 'gone' }")
    check("  nor does the end of setup offer to try it once more", code == 1 and "Do that now?" not in said and "security software" in said[said.find("Almost"):], said)
    every = "\n".join(p.read_text("utf-8") for p in [*PUBLIC.glob("*.cmd"), PUBLIC / "get.ps1", *(PUBLIC / "src").glob("*.ps1"), PUBLIC / "src/doctor.py", PUBLIC / "src/configure.py"])
    check("  and nowhere is anybody told to weaken it", not re.search(r"(?i)exclusion|whitelist|allow ?list|(?:turn|switch) off (?:your |the )?(?:antivirus|defender|security)|allow what", every))


def behind_a_company():
    """A network that opens the encrypted connection, or wants a sign-in. Parts of the installer, with programs that only talk."""
    script = (PUBLIC / "src/install.ps1").read_text("utf-8")
    body = script[script.index("$Stopped ="):script.index("$env:PYTHONUTF8")] + script[script.index("function Say"):script.index("Write-Host ''\nWrite-Host \"  TerpPilot")]

    def go(name, do):
        root = HOME / f"company {name} [x]"
        root.mkdir()
        file = root / "do.ps1"
        file.write_text(f"$Root = {quoted(root)}\n$Venv = Join-Path $Root '.venv'; $Half = Join-Path $Venv 'unfinished'; $Py = 'stand-pip'\n{body}\n{do}", "utf-8-sig")
        r = subprocess.run([POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(file)], **HIDDEN)
        return r.stdout + r.stderr
    for version, own, twice in ("24.0", True, True), ("24.2", True, False), ("26.3", True, False), ("23.2.1", False, False):
        said = go("pip " + version, f"""$site = Join-Path $Venv 'Lib/site-packages'; $null = New-Item -ItemType Directory -Force (Join-Path $site 'pip-{version}.dist-info'){", (Join-Path $site 'pip/_vendor/truststore')" if own else ""}
function stand-pip {{ "pip was told: $args"; "pip was told: $args" | Out-Host; if ("$args" -like '*truststore*') {{ $global:LASTEXITCODE = 0 }} else {{ "SSLError(1, '[SSL: CERTIFICATE_VERIFY_FAILED]')"; $global:LASTEXITCODE = 1 }} }}
"worked: $(Install-Packages @('-r', 'x.txt'))"; $Why""")
        check(f"a company opens the encrypted connection, pip {version}: " + ("once more with the certificates of Windows" if twice else "it has done what it can, so it is said"),
              said.count("pip was told") == 1 + twice and ("--use-feature=truststore -r x.txt" in said) == twice and ("worked: True" if twice else "worked: False") in said and "trusted-host" not in said, said)

    start = (PUBLIC / "install.cmd").read_text("utf-8")
    look = re.sub(r"exit ([0-9])", r"return 'ends with \1'", re.search(r'(?m)^"%SystemRoot%\\System32\\WindowsPowerShell\\v1\.0\\powershell\.exe" -NoProfile -Command "(.+)"$', start)[1])
    for machine, user, zone, want in (("RemoteSigned", "Undefined", 3, 8), ("RemoteSigned", "Undefined", None, 0), ("Undefined", "RemoteSigned", 3, 8), ("Undefined", "Undefined", 3, 0), ("AllSigned", "Undefined", None, 9),
                                      ("RemoteSigned", "Restricted", None, 0), ("Undefined", "Restricted", None, 9), ("Unrestricted", "Undefined", 3, 0)):
        said = go(f"rule {machine} {user} {zone}", f"""function Get-ExecutionPolicy($Scope) {{ if ($Scope -eq 'MachinePolicy') {{ '{machine}' }} else {{ '{user}' }} }}
function Get-Content {{ {f"'[ZoneTransfer]'; 'ZoneId={zone}'" if zone else ""} }}
$ErrorActionPreference = 'Continue'; & {{ trap {{ $_ }}; & ([scriptblock]::Create({quoted(look)})) }}""")
        check(f"a rule of the company, {machine} and {user}, {'from the internet' if zone else 'not marked'}: {want}", f"ends with {want}" in said, said)
    told = start[start.index("if %errorlevel%==8"):start.index("if %errorlevel%==9")]
    check("  it says what the rule is and who can change it, and shows no way round it", "RemoteSigned" in told and "Only they can change" in told and not re.search("(?i)unblock|bypass|by hand", told), told)

    theirs = script[script.index("if ($cua) {\n    Step"):script.index("$env:CODEX_NON_INTERACTIVE")]
    for name, proxied, says, want, times in (("wants a sign-in", True, "The remote server returned an error: (407) Proxy Authentication Required.", "wants a sign-in", 1), ("has no such version", False, "The remote server returned an error: (404) Not Found.", "not there any more. Trying the newest one", 2),
                                             ("does not say why", False, "Something else.", "did not go in. Trying the newest one", 2)):
        root = HOME / f"company {name} [x]"
        said = go(name, f"""function Step($t) {{ $t }}
function Get-File($url, $to) {{ [IO.File]::WriteAllText($to, "# No [switch]`$NoTest here`nparam([Switch] `$NoAutoStart, [switch]`n `$NoConnect, [switch]`$NoTestOnly)`nif (`$NoTestOnly) {{ throw 'Wrong switch' }}`n'ran: ' + `$NoAutoStart + `$NoConnect + (`$null -ne [Net.WebRequest]::DefaultWebProxy.Credentials); '{says}'"); $true }}
function powershell {{ "started: $($args | Where-Object {{ $_ -like '*.ps1' }} | Split-Path -Leaf)" | Out-Host; & {quoted(POWERSHELL)} @args }}
$cua = $true; $Proxied = ${str(proxied).lower()}; $driver = Join-Path $Root 'nowhere.exe'
{theirs}""")
        check(f"its maker's installer {name}: said as it is, and tried again only where that can help", said.count("started: ") == times and want in said and "not to be had" not in said, said)
        ran = f"ran: TrueTrue{'True' if proxied else ''}"
        check("  through a proxy it is started with the Windows sign-in, and with the same switches" if proxied else "  without a proxy it is started directly", ran in said and ("through-proxy.ps1 cua-driver.ps1" in said) == proxied and (root / "data/installers/through-proxy.ps1").exists() == proxied, said)


def wrong_places():
    long = tree("a" * 60 + "/" + "b" * 60)
    said, code, _ = setup(long, *LOCAL, "-Yes", more="function global:Get-ItemProperty { [pscustomobject]@{ LongPathsEnabled = 0 } }")
    check("a folder name that is too long: said before anything is loaded", code == 1 and "too long for Windows" in said and not (long / ".venv").exists(), said)
    root = tree("chip")
    for chip, want in ("x86", "32-bit Windows"), ("ARM64", "ARM processor"):
        said, code, called = setup(root, *LOCAL, answers="", more=f"function global:Get-ItemProperty {{ [pscustomobject]@{{ PROCESSOR_ARCHITECTURE = '{chip}' }} }}", STAND_AWAY="py,python,winget")
        check(f"a PC with {chip}: said at the start", code == 1 and want in said and ("Python 3.11 is missing" in said) == (chip == "ARM64"), said)
    root, me = tree("read only"), os.environ["USERNAME"]
    subprocess.run(["icacls", str(root), "/deny", f"{me}:(WD,AD)"], **HIDDEN)
    try:
        said, code, _ = setup(root, *LOCAL, "-Yes")
        check("no right to write there: where to put it instead", code == 1 and "Nothing can be written" in said, said)
    finally:
        subprocess.run(["icacls", str(root), "/remove:d", me], **HIDDEN)
    said, _, _ = setup(tree("cloud/TerpPilot", first), *LOCAL, "-Yes", OneDrive=str(HOME / "cloud"))
    check("inside OneDrive: a word about it", "OneDrive copies" in said, said)
    alone = HOME / "Temp1_TerpPilot-main.zip"
    alone.mkdir()
    shutil.copyfile(PUBLIC / "install.cmd", alone / "install.cmd")
    r = cmd(alone / "install.cmd", "-Yes")
    check("run from inside the ZIP: unpack it first", r.returncode == 1 and "Extract All" in r.stdout, r.stdout + r.stderr)
    root = tree("R&D (2)")
    (root / "src/install.ps1").write_text('param($A) "got $A in $PSScriptRoot"; exit 7', "utf-8-sig")
    r = cmd(root / "install.cmd", "hello", env=dict(os.environ, PSModulePath=r"C:\Program Files\PowerShell\7\Modules"))
    check("install.cmd in a folder with & and brackets: runs, and hands the result on", r.returncode == 7 and f"got hello in {root}" in r.stdout and "recognized" not in r.stderr, (r.returncode, r.stdout, r.stderr))
    mess = HOME / "Downloads"           # where somebody stands who types the whole way to these files
    mess.mkdir(exist_ok=True)
    for name in "powershell", "choice":
        (mess / f"{name}.cmd").write_text("@echo TAKEN\n@exit /b 1\n", "utf-8")
    r = cmd(root / "install.cmd", "hello", cwd=mess)
    check("  a powershell.cmd in the folder he stands in is not started instead", r.returncode == 7 and "TAKEN" not in r.stdout, r.stdout + r.stderr)
    r = cmd(root / "start.cmd", cwd=mess)
    check("  nor a choice.cmd by start.cmd, before it is set up", r.returncode == 1 and "Run it now" in r.stdout and "TAKEN" not in r.stdout, r.stdout + r.stderr)
    for name, script in ("update.cmd", "get.ps1"), ("remove.cmd", "src/remove.ps1"):            # remove.cmd goes to TEMP by itself, and that is such a folder too
        (root / script).write_text("'it is me'; exit 7", "utf-8-sig")
        r = cmd(root / name, cwd=mess, env=dict(os.environ, TEMP=str(mess)))
        check(f"  nor a powershell.cmd by {name}", r.returncode == 7 and "it is me" in r.stdout and "TAKEN" not in r.stdout, (r.returncode, r.stdout, r.stderr))
    r = cmd(root / "install.cmd", "hello", env={**{k: v for k, v in os.environ.items() if k.upper() != "PATH"}, "PATH": str(HOME / "Tools (x86) & more")})
    check("  also where the PATH has lost Windows' own folders, instead of blaming whoever manages the PC", r.returncode == 7 and "manages this PC" not in r.stdout, (r.returncode, r.stdout, r.stderr))


def running():
    root = tree("running", first)
    for name, words, want in ("the app", [], "choose Quit"), ("an agent's connection", ["terppilot.py", "mcp"], "Close that app"), ("another setup", [r"src\configure.py"], "in another window"):
        p = subprocess.Popen([str(root / ".venv/Scripts/python.exe"), "-c", "import time; time.sleep(60)", *words], creationflags=0x08000000)
        try:
            said, code, _ = setup(root, "-Keep", "-Yes")
            check(f"while {name} is running: says what to close", code == 1 and want in said, said)
        finally:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], **HIDDEN)


def the_room():
    """Hearing with the card needs 2.8 GB more, and Microsoft's runtime an administrator: both are said before the question."""
    script = (PUBLIC / "src/install.ps1").read_text("utf-8")
    body = script[script.index("function Say"):script.index("function Get-Why")] + script[script.index("function Get-Program"):script.index("function Get-File")] + script[script.index("function Test-Room"):script.index("# ---- and now everything that takes time")]
    root, cut = HOME / "room [x]", body.index("function Test-Room")
    root.mkdir()
    file = root / "do.ps1"
    for gpu, free, good_, two, want in (("auto", 5, False, False, "needs about 5.8 GB"), ("auto", 6, False, False, ""), ("auto", 2.5, True, False, "needs about 2.8 GB"), ("auto", 3, True, False, ""), ("on", 5, False, False, "needs about 5.8 GB"), ("on", 6, False, False, ""),
                                        ("auto", 4.4, False, True, "needs about 4.5 GB"), ("auto", 4.6, False, True, "")):
        drives = "'C:\\'" + (", 'D:\\'" if two else "")
        file.write_text(f"""$Root = 'C:\\TerpPilot'; $Venv = {quoted(root)}; $Gpu = '{gpu}'; $good = ${str(good_).lower()}; $drives = @({drives}); $uses = @('ears'); $Keep = $false; $Yes = $false; $env:SystemRoot = 'nowhere'
{body[:cut]}
function nvidia-smi {{ '24576' }}
function winget {{ 'the installer starts' | Out-Host }}
function Update-Path {{}}
function Ask-Yes($t) {{ Write-Host "asked: $t"; $true }}
function New-Object {{ [pscustomobject]@{{ AvailableFreeSpace = {free} * 1GB }} }}
{body[cut:]}
"card: $card"
""", "utf-8-sig")
        r = subprocess.run([POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(file)], **HIDDEN)
        said = r.stdout + r.stderr
        check(f"-Gpu {gpu}, {free} GB free{', two drives' if two else ''}{', the rest is here' if good_ else ''}: " + (want or "it fits"), (want in said and "card: False" in said and "Hear with" not in said) if want else ("card: True" in said and "needs about" not in said), said)
    check("  the administrator is announced before the question", -1 < said.find("Windows asks for an administrator") < said.find("asked: Microsoft's Visual C++ runtime is missing") < said.find("the installer starts"), said)


def the_card():
    root = tree("card", first)
    said, _, _ = setup(root, "-Brain", "claude", "-Voice", "local", answers="n\n" * 9, STAND_CARD="8192")
    check("8 GB card, brain elsewhere: it asks about hearing with it", "Hear with your NVIDIA card?" in said, said)
    (root / "data/setup.toml").write_text('[brain]\nuse = "local"\nmodel = "m"\n[voice]\nuse = "local"\n', "utf-8")
    said, _, _ = setup(root, "-Voice", "local", answers="n\n" * 9, STAND_CARD="8192")
    check("8 GB card with the model on it: the processor hears, without a question", "the model needs all of it" in said and "Hear with" not in said, said)
    said, _, _ = setup(root, "-Keep", "-Yes", STAND_CARD="24576")
    check("an update does not switch the card on by itself", "NVIDIA card (about" not in said, said)
    said, _, _ = setup(root, "-Brain", "claude", "-Voice", "local", "-Yes", STAND_CARD="")
    check("no NVIDIA card: not a word about one", "NVIDIA" not in said, said)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


class Choppy(Quiet):
    """Sends the part that is asked for, and may break off, fall silent or know no parts."""
    asked, cut, mute, parts = [], 0, 0, True

    def do_GET(self):
        data = Path(self.translate_path(self.path)).read_bytes()
        at, big = 0, self.path.endswith(".zip")
        if big:
            Choppy.asked.append(self.headers.get("Range") or "all")
        if self.parts and self.headers.get("Range"):
            at = int(re.search(r"\d+", self.headers["Range"])[0])
        self.send_response(416 if at >= len(data) else 206 if at else 200)
        if at:
            self.send_header("Content-Range", f"bytes */{len(data)}" if at >= len(data) else f"bytes {at}-{len(data) - 1}/{len(data)}")
        self.send_header("Content-Length", str(max(0, len(data) - at)))
        self.end_headers()
        cut, Choppy.cut = (self.cut, 0) if big else (0, self.cut)
        self.wfile.write(data[at:at + cut] if cut else data[at:])
        if cut and self.mute:
            self.wfile.flush()
            time.sleep(self.mute)
        self.close_connection = True


def the_long_wait():
    """The part of the installer that takes time, alone and with a pip that only talks: one thing beside the other, how far it is, and what a broken connection costs."""
    script = (PUBLIC / "src/install.ps1").read_text("utf-8")
    body = script[script.index("$Stopped ="):script.index("$env:PYTHONUTF8")] + script[script.index("function Say"):script.index("Write-Host ''\nWrite-Host \"  TerpPilot")]
    body += script[script.index("# ---- and now everything that takes time"):script.index("# ---- the icon ----")]
    site, name = HOME / "slow/v44.13.3", "electron-v44.13.3-win32-x64.zip"
    site.mkdir(parents=True)
    with zipfile.ZipFile(site / name, "w") as z:
        z.writestr("electron.exe", os.urandom(3_000_000))
        z.writestr("version", "44.13.3")
    whole = (site / name).read_bytes()
    (site / "SHASUMS256.txt").write_text(f"{hashlib.sha256(whole).hexdigest()} *{name}\n")
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Choppy, directory=str(site.parent)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    pip = r"""function global:stand-python { "Collecting numpy"; "  Downloading numpy-2.2.0-cp311-cp311-win_amd64.whl (12.9 MB)"; "Installing collected packages: numpy, pillow, mcp"
        for ($i = 0; $i -lt 150 -and -not (Get-ChildItem -LiteralPath $env:PARTS -Filter '*.part' | Where-Object { [IO.FileInfo]::new($_.FullName).Length -ge [int]$env:ENOUGH }); $i++) { Start-Sleep -Milliseconds 100 }
        if ($i -lt 150) { Log 'pip: the window is coming' }
        if ($env:NO_PIP) { 'ERROR: getaddrinfo failed' }; $global:LASTEXITCODE = [int][bool]$env:NO_PIP }"""

    def go(name, part=None, more="", cut=0, mute=0, parts=True, enough=len(whole), **env):
        root = HOME / f"wait {name} [x]"
        shell = root / "src/shell/node_modules/electron"
        for d in shell, root / ".venv":
            d.mkdir(parents=True)
        (root / "src/shell/package.json").write_text('{"devDependencies": {"electron": "^44.13.3"}}')
        half = shell / "electron-v44.13.3-win32-x64.zip.part"
        if part is not None:
            half.write_bytes(part)
        (shell / "electron-v43.0.0-win32-x64.zip.part").write_bytes(b"old")
        Choppy.asked, Choppy.cut, Choppy.mute, Choppy.parts = [], cut, mute, parts
        file = root / "wait.ps1"
        file.write_text(f"$Root = {quoted(root)}\n$Venv = Join-Path $Root '.venv'; $Half = Join-Path $Venv 'unfinished'; $Py = 'stand-python'; $uses = @(); $get = @(); $cua = $card = $false\n{body}\n'the end'; exit 0\n", "utf-8-sig")
        t = time.time()
        said, code, called = run(file, more=pip + "\n" + more, ELECTRON_MIRROR=f"http://127.0.0.1:{server.server_port}", PARTS=str(shell), ENOUGH=str(enough), **env)
        return types.SimpleNamespace(said=said, code=code, called=called, asked=Choppy.asked, took=time.time() - t, half=half, left=[p.name for p in shell.glob("*.part")],
                                     ok=(shell / "dist/version").is_file() and (shell / "dist/electron.exe").stat().st_size == 3_000_000 and not (shell / "new").exists())
    a = go("fine")
    check("the window comes while the packages go in", a.ok and "pip: the window is coming" in a.called and a.asked == ["all"], (a.said, a.called, a.asked))
    check("  and nothing half is left, also not of an older one", a.left == [], a.left)
    check("  which step it is, of how many", 0 <= a.said.find("1 of 2. Python packages") < a.said.find("2 of 2. The window"), a.said)
    check("  the quiet part of the packages is announced", "gets unpacked now (3 in all)" in a.said, a.said)
    a = go("cut", cut=1_000_000, mute=3, enough=1)
    check("the connection breaks once: it goes on from there", a.ok and a.asked == ["all", "bytes=1000000-"], (a.said, a.asked))
    check("  and meanwhile it says how far it is", "1 of 3 MB" in a.said, a.said)
    a = go("last time", whole[:2_000_000])
    check("cut off last time: only the rest is fetched", a.ok and a.asked == ["bytes=2000000-"], (a.said, a.asked))
    a = go("all there", whole)
    check("  all of it was here: nothing more is fetched", a.ok and a.asked == [f"bytes={len(whole)}-"], (a.said, a.asked))
    a = go("no parts", whole[:2_000_000], parts=False)
    check("  a server that knows no parts: all of it, and it fits", a.ok, (a.said, a.asked))
    a = go("rubbish", b"x" * 2_000_000)
    check("  the first half is broken: the checksum sees it, and all of it comes again", a.ok and a.asked == ["bytes=2000000-", "all"] and "Getting all of it again" in a.said, (a.said, a.asked))
    a = go("no pip", cut=1_000_000, mute=40, enough=1, NO_PIP="1")
    check("the packages fail while the window hangs: said at once, and what came of it stays", a.code == 1 and "internet connection" in a.said and "the end" not in a.said and a.took < 30 and a.half.is_file() and a.half.stat().st_size > 0, (a.took, a.said))
    a = go("no sum", more="function global:Get-FileHash { }")
    check("a file without a sum, because another program holds it: not used", not a.ok and "not what Electron published" in a.said and a.code == 0, a.said)
    (site / "SHASUMS256.txt").write_text(f"{'1' * 64} *{name}\n")
    a = go("another")
    check("another file than published: not used, not kept, and the rest goes on", not a.ok and not a.left and "not what Electron published" in a.said and "Edge instead" in a.said and "the end" in a.said, (a.said, a.left))
    server.shutdown()


def the_window():
    """Electron, from a server on this PC that has a very small one."""
    site, name = HOME / "mirror/v44.13.3", "electron-v44.13.3-win32-x64.zip"
    site.mkdir(parents=True)
    with zipfile.ZipFile(site / name, "w") as z:
        z.writestr("electron.exe", "x")
        z.writestr("version", "44.13.3")
        for f in ("en-US", "de", "fr"): z.writestr(f"locales/{f}.pak", "x")
    right = hashlib.sha256((site / name).read_bytes()).hexdigest()
    sums = "0" * 64 + " *electron-v44.13.3-win32-arm64.zip\n{} *" + name + "\n"
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(site.parent)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    root, at = tree("window [x]", first), f"http://127.0.0.1:{server.server_port}/"
    dist = root / "src/shell/node_modules/electron/dist"
    (site / "SHASUMS256.txt").write_text(sums.format("1" * 64))
    said, _, _ = setup(root, *LOCAL, "-Yes", ELECTRON_MIRROR=at)
    check("a window that is not what was published: not used", "not what Electron published" in said and not dist.exists(), said)
    (site / "SHASUMS256.txt").write_text(sums.format(right))
    said, _, _ = setup(root, *LOCAL, "-Yes", ELECTRON_MIRROR=at)
    check("the window, without Node", (dist / "electron.exe").is_file() and not (dist.parent / "new").exists(), said)
    check("  without the languages that none of its windows has", [f.name for f in (dist / "locales").iterdir()] == ["en-US.pak"], said)
    check("  and what it runs is compiled", any((root / "src/__pycache__").glob("hands.*.pyc")), said)
    said, _, _ = setup(root, "-Keep", "-Yes", ELECTRON_MIRROR=at)
    check("  the second time it is not fetched", "The window" not in said, said)
    (dist / "version").write_text("44.0.0")
    said, _, _ = setup(root, "-Keep", "-Yes", ELECTRON_MIRROR=at)
    check("  an update brings the newer one", (dist / "version").read_text() == "44.13.3" and not (root / ".venv/old window").exists(), said)
    (dist / "version").write_text("44.0.0")
    said, _, _ = setup(root, "-Keep", "-Yes")
    check("  and without internet the old one stays", (dist / "electron.exe").is_file() and "Not there" not in said and "The one from before stays" in said, said)
    check("  and get.ps1 is told, so that it does not call this set up to the end", (root / ".venv/old window").exists(), said)
    setup(root, "-Keep", "-Yes", ELECTRON_MIRROR=at)
    check("  until the next try brings the new one", (dist / "version").read_text() == "44.13.3" and not (root / ".venv/old window").exists())
    server.shutdown()


def starting():
    root = tree("start me & go", first)
    r, end = cmd(root / "start.cmd"), root / "src/started"
    for _ in range(100):
        if end.exists() and end.read_text("utf-8"):
            break
        time.sleep(.1)
    check("start.cmd starts the app", r.returncode == 0 and end.exists() and end.read_text("utf-8").endswith("app.py"), r.stdout + r.stderr)
    end.unlink()
    app = (root / "src/app.py").read_text("utf-8")
    (root / "src/app.py").write_text(app + "import time; time.sleep(9)\n", "utf-8")
    began = time.perf_counter()
    r = cmd(root / "start.cmd")
    took = time.perf_counter() - began
    check("  a script that reads its output does not wait until TerpPilot is closed", r.returncode == 0 and took < 7, took)
    (root / "src/app.py").write_text(app, "utf-8")
    for _ in range(100):
        if end.exists() and end.read_text("utf-8"):
            break
        time.sleep(.1)
    end.unlink()
    old = dict(PYTHONHOME=str(HOME / "an old Python"), PYTHONPATH=str(HOME / "an old Python/Lib"))
    os.environ.update(old)
    r = cmd(root / "start.cmd")
    for _ in range(100):
        if end.exists() and end.read_text("utf-8"):
            break
        time.sleep(.1)
    check("  also where an old Python has set itself up for all of them", r.returncode == 0 and end.exists() and end.read_text("utf-8").endswith("app.py"), r.stdout + r.stderr)
    end.unlink(missing_ok=True)
    r = subprocess.run([str(root / ".venv/Scripts/python.exe"), "-E", str(root / "src/start.py")], **HIDDEN)          # the way the icon does
    check("  and with the icon", end.exists() and end.read_text("utf-8").endswith("app.py"), r.stdout + r.stderr)
    for name in old:
        del os.environ[name]
    (root / ".venv/unfinished").write_text("")
    r = cmd(root / "start.cmd")
    check("start.cmd after a cut-off setup: says what to run", r.returncode == 1 and "Run install.cmd" in r.stdout, r.stdout)
    (root / "src/install.ps1").write_text("Set-Content -LiteralPath \"$PSScriptRoot\\asked\" \"args: $args$(if ($env:TERPPILOT_STARTS) { ' no question' })\"\nRemove-Item -LiteralPath \"$PSScriptRoot\\..\\.venv\\unfinished\" -ErrorAction SilentlyContinue\nexit [int](Test-Path -LiteralPath \"$PSScriptRoot\\fails\")\n", "utf-8")
    asked = lambda: (root / "src/asked").read_text("utf-8").strip() if (root / "src/asked").exists() else None
    check("  nobody there to answer: nothing is run", asked() is None, r.stdout)
    (root / "data").mkdir(exist_ok=True)
    (root / "data/setup.toml").write_text('[brain]\nuse = "claude"\n', "utf-8")
    end.unlink(missing_ok=True)
    r = cmd(root / "start.cmd", answers="Y")
    for _ in range(100):
        if end.exists() and end.read_text("utf-8"):
            break
        time.sleep(.1)
    check("  Y: it is repaired with the settings as they are, and starts", r.returncode == 0 and asked() == "args: -Keep no question" and end.exists(), (asked(), r.stdout + r.stderr))
    end.unlink(missing_ok=True)
    (root / "src/fails").write_text("")
    odd = tree("100% ^ off", first)
    (odd / "data").mkdir(exist_ok=True)
    for f in "src/install.ps1", "src/fails", "data/setup.toml":
        shutil.copyfile(root / f, odd / f)
    r = cmd(odd / "start.cmd", "-Repair")
    check("  also in a folder with a % and a ^ in its name", (odd / "src/asked").exists(), r.stdout + r.stderr)
    r = cmd(root / "start.cmd", "-Repair")
    check("  the box's Yes runs it without asking again. One that fails stays open and starts nothing", r.returncode == 1 and "Run it now" not in r.stdout and asked() == "args: -Keep no question" and not end.exists(), r.stdout + r.stderr)
    r = subprocess.run(f'"{SYSTEM}\\cmd.exe" /d /s /c "call "{root / "start.cmd"}" -Repair & set TERPPILOT_"', input="", **HIDDEN)
    check("  and the window it was typed in does not remember a repair", asked() == "args: -Keep no question" and "TERPPILOT_REPAIRED" not in r.stdout, r.stdout + r.stderr)
    (root / "data/setup.toml").unlink()
    r = cmd(root / "start.cmd", "-Repair")
    check("  no settings yet: the whole setup, which asks", r.returncode == 1 and asked() == "args:", (asked(), r.stdout + r.stderr))
    (root / "src/app.py").write_text("import a_package_that_is_missing\n", "utf-8")
    code = "import ctypes, runpy, sys; ctypes.windll.user32.MessageBoxW = lambda *a: print(a[1]); runpy.run_path(sys.argv[1], run_name='__main__')"
    r = subprocess.run([sys.executable, "-c", code, str(root / "src/start.py")], **HIDDEN)
    check("a missing package is said, not swallowed", "a_package_that_is_missing" in r.stdout and "install.cmd" in r.stdout, r.stdout + r.stderr)


def broke_off():
    """What an update from 0.4.22 leaves when one file is held: CHANGELOG.md and most files are new, VERSION still names the old one. Setup must not call that ready."""
    root = tree("half new", first)
    (root / "data").mkdir(exist_ok=True)
    (root / "data/setup.toml").write_text('[brain]\nuse = "claude"\n\n[voice]\nuse = "none"\n', "utf-8")
    (root / "get.ps1").write_text("Set-Content -LiteralPath \"$PSScriptRoot\\fetched\" \"$env:TERPPILOT_INSTALL\"\nif (Test-Path -LiteralPath \"$PSScriptRoot\\helps\") { Copy-Item -LiteralPath \"$PSScriptRoot\\helps\" \"$PSScriptRoot\\VERSION\" }\n"
                                  "& \"$PSScriptRoot\\src\\install.ps1\" -Keep -Yes\nexit $LASTEXITCODE\n", "utf-8")
    fetched, version = root / "fetched", (root / "VERSION").read_text("utf-8")
    runs = "function global:powershell { if (\"$($args[-1])\" -like '*\\get.ps1') { & $args[-1] } else { $global:LASTEXITCODE = 1 } }"         # that one for real, and still nobody else's installer
    said, code, _ = setup(root, "-Keep", "-Yes")
    check("a whole copy: no word of it", code == 0 and "Ready" in said and "broke off" not in said and not fetched.exists(), said)
    (root / "VERSION").write_text("0.4.22\n")
    said, code, _ = setup(root, "-Keep")
    check("files of two versions, and nobody there to answer: said, not ready, and nothing is fetched", code == 1 and "are of TerpPilot 0.4.22" in said and "run update.cmd" in said and "Ready" not in said and not fetched.exists(), said)
    said, code, _ = setup(root, "-Keep", "-Yes", more=runs)
    check("  the update does not help: it is tried once and not for ever", code == 1 and fetched.exists() and "Ready" not in said and said.count("An update broke off") == 2, said)
    (root / "helps").write_text(version)
    said, code, _ = setup(root, "-Keep", "-Yes", more=runs)
    check("  with a yes the update is finished, then setup is", code == 0 and "Ready" in said and (root / "VERSION").read_text() == version, said)
    (root / ".update").mkdir()
    (root / ".update/half").write_text(version)
    said, code, _ = setup(root, "-Keep")
    check("the mark of a copy that was cut off: the same", code == 1 and "run update.cmd" in said and "Ready" not in said, said)
    (root / ".git").mkdir()
    said, code, _ = setup(root, "-Keep", "-Yes")
    check("  a clone is left to git", code == 0 and "broke off" not in said, said)


def own_powershell():
    """cmd looks in the folder it stands in before anywhere else, and remove.cmd stands in the temp folder. What lies there under the name of PowerShell is not started."""
    for f in ("install.cmd", "update.cmd", "remove.cmd", "start.cmd"):
        text = (PUBLIC / f).read_text("utf-8")
        calls = [line for line in re.split(r"[\n&]", text) if re.search(r"(?i)powershell(?:\.exe)?\"? +-", line)]
        check(f"{f}: PowerShell by its whole path", (calls or f == "start.cmd") and all(line.strip().startswith('"%SystemRoot%\\System32\\WindowsPowerShell\\v1.0\\powershell.exe" -') for line in calls), calls)
    if not os.path.isfile(SYSTEM + r"\cmd.exe"):
        return print("LOOK  no cmd here, so it was only read")
    root, trap = tree("whose powershell"), HOME / "a trap"
    trap.mkdir()
    (trap / "powershell.cmd").write_text(f'@echo x>"{trap}\\sprung"\n', "utf-8")
    for file, script in ("install.cmd", "src/install.ps1"), ("update.cmd", "get.ps1"), ("remove.cmd", "src/remove.ps1"):
        (root / script).write_text('"the right one"', "utf-8-sig")
        r = cmd(root / file, answers="\n", cwd=trap, env=dict(os.environ, TEMP=str(trap)))
        check(f"  {file}, started in a folder with another powershell in it", "the right one" in r.stdout and not (trap / "sprung").exists(), r.stdout + r.stderr)
    # remove.ps1 takes the running wrapper away before returning. Simulate only that last step.
    wrapper = root / "remove.cmd"
    for code in (7, 0):
        if not wrapper.exists():
            shutil.copyfile(PUBLIC / "remove.cmd", wrapper)
        (root / "src/remove.ps1").write_text(
            f"Rename-Item -LiteralPath (Join-Path (Split-Path $PSScriptRoot) 'remove.cmd') -NewName 'gone-{code}.txt' -ErrorAction Stop\nexit {code}\n",
            "utf-8-sig")
        r = cmd(wrapper, answers="\n", cwd=trap, env=dict(os.environ, TEMP=str(trap), ERRORLEVEL="93"))
        check(f"  remove.cmd returns {code} even when the file is gone",
              r.returncode == code and not r.stderr.strip() and (root / f"gone-{code}.txt").is_file(), (r.returncode, r.stdout, r.stderr))


def getting():
    """The one line from the README, and update.cmd. GitHub is a small server on this PC, with real releases made by lab/release.py."""
    git = shutil.which("git")
    if not git:
        return print("LOOK  no git here, so getting and updating were not tried")
    sys.path.insert(0, str((FLAT or PUBLIC) / "lab"))
    import release
    os.environ.update(GIT_CONFIG_GLOBAL=str(HOME / "gitconfig"), GIT_CONFIG_NOSYSTEM="1")
    (HOME / "gitconfig").write_text("[user]\nname = t\nemail = t@example.com\n[core]\nautocrlf = false\n[safe]\ndirectory = *\n", "utf-8")
    here, site = HOME / "github/TerpPilot-main", HOME / "hub"
    shutil.copytree(first, here, ignore=shutil.ignore_patterns(".venv", "data", "node_modules", "__pycache__"))
    (here / "LICENSE").write_text("x")

    def commit(text, version, new=""):
        (here / "README.md").write_text(text, "utf-8")
        (here / "VERSION").write_text(version + "\n")
        was = (here / "CHANGELOG.md").read_text("utf-8") if new else ""
        (here / "CHANGELOG.md").write_text(f'## {version}\n\n### New\n\n- **{new or "The start."}** It is there. Try this: "{version}, hello."\n\n### Known gaps\n\n- Some.\n\n{was}', "utf-8")
        for a in (["add", "."], ["commit", "-qm", text]):
            subprocess.run([git, *a], cwd=here, check=True, **HIDDEN)

    def publish(version):
        for to in site / f"releases/download/v{version}", site / "releases/latest/download":
            shutil.rmtree(to, ignore_errors=True)
            release.make(here, to)
        subprocess.run([git, "tag", f"v{version}"], cwd=here, check=True, **HIDDEN)

    def main_zip():
        (site / "archive/refs/heads").mkdir(parents=True, exist_ok=True)
        subprocess.run([git, "archive", "--format=zip", "--prefix=TerpPilot-main/", "-o", str(site / "archive/refs/heads/main.zip"), "HEAD"], cwd=here, check=True, **HIDDEN)
    subprocess.run([git, "init", "-qb", "main"], cwd=here, check=True, **HIDDEN)
    commit("one", "1.2.0")
    main_zip()
    (site / "api").mkdir()
    (site / "api/releases").write_text("[]")
    mood = []           # what goes wrong with the next downloads: a number that GitHub answers with, "cut" for one that breaks off, or "drop" for no answer at all

    class Moody(Quiet):
        def do_GET(self):
            now = mood.pop(0) if mood else None
            if isinstance(now, int):
                return self.send_error(now)
            if now == "drop":
                self.close_connection = True
                return
            if now == "cut":
                data = Path(self.translate_path(self.path)).read_bytes()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data[:len(data) // 2])
                self.close_connection = True
                return
            super().do_GET()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Moody, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    hub = dict(STAND_HUB=f"http://127.0.0.1:{server.server_port}")
    text = lambda p: p.read_text("utf-8") if p.is_file() else ""

    line = HOME / "line/get.ps1"            # alone, as from the internet: inside a whole TerpPilot, and this test may lie in one, it would bring that one up to date
    line.parent.mkdir()
    shutil.copyfile(PUBLIC / "get.ps1", line)

    def get(me, script=line, **more):
        return run(script, home=me, **{**hub, **more})
    me, to = "someone new", HOME / "someone new/TerpPilot"
    said, code, called = get(me, STAND_OFFLINE="1")
    check("no internet: says so, and leaves nothing half behind", code == 1 and "internet connection" in said and not to.exists() and not to.with_name("TerpPilot.part").exists(), said)
    said, code, called = get("the very first")
    check("before the first release: the newest state of the project, and it says that nobody checked it", text(HOME / "the very first/TerpPilot/README.md") == "one" and "not a release and has no checksum" in said, said)
    publish("1.2.0")
    (site / "api/releases").write_text('[{"id": 1}]')
    commit("a bad push", "1.2.0")
    main_zip()
    to.with_name("TerpPilot.part").mkdir(parents=True)
    said, code, called = get(me)
    check("the newest release, into the user folder, then the installer", text(to / "README.md") == "one" and "-Shortcut" in called and str(to) in called, said + called)
    check("  it says which one, before and after", "Getting TerpPilot 1.2.0 into" in said and "TerpPilot 1.2.0 is in " in said, said)
    check("  no leftovers", not to.with_name("TerpPilot.part").exists() and not list((HOME / me / "AppData/Local/Temp").glob("terppilot-*")))
    check("  a setup that failed ends as failed, and the last line says what to run", code == 1 and "did not finish" in said and "run install.cmd in there" in said, said)
    check("a broken push to main reaches nobody", "main.zip" not in called and "a bad push" not in text(to / "README.md"), called)
    mood[:] = [503, None, "cut"]
    said, code, called = get("a bad line")
    check("GitHub stumbles once, and the download breaks off once: it tries again by itself", text(HOME / "a bad line/TerpPilot/README.md") == "one" and "install.ps1" in called, said + called)
    mood[:] = [503, 503] + ["drop"] * 20           # Windows tries some of these again by itself
    said, code, called = get("github down")
    check("GitHub is down: says so, and that it is not this PC", code == 1 and "GitHub has trouble" in said and "internet connection" not in said and not (HOME / "github down/TerpPilot").exists(), said)
    mood[:] = [429] * 5
    said, code, called = get("too many")
    check("too many downloads from one network: says so, and does not ask for more", code == 1 and "too many downloads" in said and called.count("web ") == 1, said + called)
    mood.clear()
    whole, zipped = site / "releases/latest/download/SHA256SUMS.txt", site / "releases/download/v1.2.0/TerpPilot-1.2.0.zip"
    right = zipped.read_bytes()
    zipped.write_bytes(right[:5000] + bytes([right[5000] ^ 1]) + right[5001:])
    said, code, called = get("one byte")
    check("one byte is wrong: it stops, and nothing was unpacked", code == 1 and "its checksum is another one" in said and "powershell" not in called and not list((HOME / "one byte").glob("TerpPilot*")), said + called)
    (to / "README.md").write_text("old", "utf-8")
    said, code, called = get(me, to / "get.ps1")
    check("  the same in an update: the copy stays as it was", code == 1 and text(to / "README.md") == "old" and "powershell" not in called, said + called)
    zipped.write_bytes(right)
    sums = whole.read_bytes()
    whole.unlink()
    said, code, called = get("no sums")
    check("a release without its checksum: not taken, and not main instead", code == 1 and "has no checksum" in said and "zip" not in called and not (HOME / "no sums/TerpPilot").exists(), said + called)
    listed = lambda *tags, **more: (site / "api/releases").write_text(json.dumps([dict(tag_name=t, draft=False, prerelease=False, **more) for t in tags]))
    listed("mac-v9.0.0", "v1.0.0", "v1.2.0", "v1.10")
    said, code, called = get("no sums")
    check("  nor an older one, when the newest in the list has none", code == 1 and "has no checksum" in said and "zip" not in called, said + called)
    listed("mac-v9.0.0", "v1.0.0", "v1.2.0", "v1.1.9")
    said, code, called = get("just released")
    check("GitHub's short way to the newest one leads nowhere for a moment: the list says which it is, and the Mac's is not meant", "Getting TerpPilot 1.2.0 into" in said and text(HOME / "just released/TerpPilot/README.md") == "one", said + called)
    (site / "api/releases").write_text("<html>please sign in to this network</html>")
    said, code, called = get("no sums")
    check("  a list that is none: the connection is what he hears about", code == 1 and "internet connection" in said and "zip" not in called, said)
    (site / "api/releases").write_text('[{"id": 1}]')
    whole.write_text("<html>please sign in to this network</html>")
    said, code, called = get("no sums")
    check("  nor when something else comes back", code == 1 and "cannot be read" in said and "zip" not in called, said)
    whole.write_bytes(sums)
    (to / "data").mkdir()
    (to / "data/setup.toml").write_text('[brain]\nuse = "claude"\n', "utf-8")
    commit("three", "1.3.0", "Wings.")
    publish("1.3.0")
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(to / ".venv")], check=True, **HIDDEN)
    for f, now in ("src/mine.txt", "half new"), (".update/old/src/mine.txt", "whole old"), (".update/plan.json", json.dumps(dict(state="switching", files=["src/mine.txt"], gone=[], fresh=[], to="1.3.0"))):
        (to / f).parent.mkdir(parents=True, exist_ok=True)
        (to / f).write_text(now, "utf-8")
    shutil.copyfile(FLAT / "swap.py" if FLAT else PUBLIC / "src/swap.py", to / ".update/swap.py")
    lock = open(to / ".update/lock", "a+b")
    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    said, code, called = get(me, to / "get.ps1")
    check("it is updating itself this minute: hands off", code == 1 and "may need recovery" in said and text(to / "src/mine.txt") == "half new" and "zip" not in called, said)
    lock.close()
    said, code, called = get(me, to / "get.ps1")
    check("  that one was cut off: the app puts its files back, not this", code == 1 and "Start the installed TerpPilot" in said and text(to / "src/mine.txt") == "half new" and text(to / ".update/old/src/mine.txt") == "whole old" and "zip" not in called, said)
    shutil.rmtree(to / ".update")
    said, code, called = get(me, to / "get.ps1")
    check("an update: new files, same settings", text(to / "README.md") == "three" and (to / "data/setup.toml").is_file(), said)
    check("  it keeps the settings and does not say yes for anybody", "-Keep" in called and "-Yes" not in called, called)
    check("  it says from what to what, and what to try, only of what is new", "This is TerpPilot 1.3.0. Before, it was 1.2.0." in said and 'Wings. Try this: "1.3.0, hello."' in said and "The start." not in said, said)
    check("  setup did not finish: it says so at the end", said.rstrip().endswith("run this again.") and "did not finish" in said, said)
    said, code, called = get(me, to / "get.ps1")
    check("  once more: the same version, and no news", "This is TerpPilot 1.3.0." in said and "Before" not in said and "Wings" not in said, said)
    said, code, called = get(me, to / "get.ps1", TERPPILOT_VERSION="1.2.0")
    check("back to an older one, when asked for by its number", text(to / "VERSION") == "1.2.0\n" and "This is TerpPilot 1.2.0. Before, it was 1.3.0." in said, said)
    said, code, called = get(me, to / "get.ps1", TERPPILOT_VERSION="9.9.9")
    check("  one that does not exist: says where all of them are", code == 1 and "There is no release 9.9.9" in said and text(to / "VERSION") == "1.2.0\n", said)
    said, code, called = get(me, to / "get.ps1", TERPPILOT_VERSION="../../x")
    check("  something that is no version: nothing is asked for", code == 1 and "It has to be a release" in said and "web" not in called, said + called)
    if not (to / ".venv/Scripts/python.exe").is_file():
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(to / ".venv")], check=True, **HIDDEN)
    for name, words, want in ("the app", [], "choose Quit"), ("an agent's connection", ["terppilot.py", "mcp"], "Close that app"), ("a setup", [r"src\configure.py"], "in another window"):
        p = subprocess.Popen([str(to / ".venv/Scripts/python.exe"), "-c", "import time; time.sleep(12)", *words], creationflags=0x08000000)
        said, code, called = get(me, to / "get.ps1", TERPPILOT_VERSION="1.2.0")
        check(f"{name} is open: it says what to close, waits, and goes on by itself", want in said and p.poll() == 0 and "install.ps1" in called, (p.poll(), said, called))
    p = subprocess.Popen([str(to / ".venv/Scripts/python.exe"), "-c", "import time; time.sleep(120)"], creationflags=0x08000000)
    try:
        said, code, called = get(me, to / "get.ps1", TERPPILOT_VERSION="1.2.0")
        check("  it stays open: nothing is closed and nothing changed, and a script does not hang", code == 1 and "still open" in said and p.poll() is None and "powershell" not in called and "zip" not in called, (p.poll(), said, called))
    finally:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], **HIDDEN)
    (to / "VERSION").write_text("2.0.0\n")
    said, code, called = get(me, to / "get.ps1")
    check("a copy that is newer than the newest release: not taken back", text(to / "VERSION") == "2.0.0\n" and "It stays as it is" in said and ".zip" not in called, said + called)
    (to / "VERSION").unlink()
    said, code, called = get(me, to / "get.ps1")
    check("a copy from before there were numbers", "one without a number" in said and text(to / "VERSION") == "1.3.0\n" and "Wings" in said, said)
    with open(to / "CHANGELOG.md", "rb"), open(to / "README.md", "rb") as held:
        msvcrt.locking(held.fileno(), msvcrt.LK_NBLCK, 1)
        said, code, called = get(me, to / "get.ps1", TERPPILOT_VERSION="1.2.0")
    check("a file that another program holds: says so, and the copy does not call itself the other version", code == 1 and "could not be written" in said and text(to / "VERSION") == "1.3.0\n" and "powershell" not in called, said + called)
    with open(to / "CHANGELOG.md", "rb"), open(to / "src/start.py", "rb") as held:
        (to / "README.md").write_text("as it was", "utf-8")
        (to / "LICENSE").unlink()
        msvcrt.locking(held.fileno(), msvcrt.LK_NBLCK, 1)
        said, code, called = get(me, to / "get.ps1", TERPPILOT_VERSION="1.2.0")
    check("  the files before it go back too, so all of the old version is there and nothing of the new one", text(to / "README.md") == "as it was" and not (to / "LICENSE").exists() and "Wings" in text(to / "CHANGELOG.md") and "version from before" in said, said)
    # the power goes while the files are put in place: the program ends in the middle, and nothing of it can tidy up
    cut = "$global:n = 0\nfunction global:Copy-Item { if ($args -contains '-Destination' -and ++$global:n -gt 5) { [Diagnostics.Process]::GetCurrentProcess().Kill() }; Microsoft.PowerShell.Management\\Copy-Item @args }"
    get(me, to / "get.ps1", more=cut, TERPPILOT_VERSION="1.2.0")
    check("the power goes while the files are put in place: start.py can see that", (to / ".update/half").is_file() and text(to / "VERSION") == "1.3.0\n")
    said, code, called = get(me, to / "get.ps1", STAND_OFFLINE="1")
    check("  update.cmd without internet: it stays known", code == 1 and (to / ".update/half").is_file(), said)
    (to / "VERSION").write_text("2.0.0\n")
    said, code, called = get(me, to / "get.ps1")
    check("  update.cmd puts all of the release there, also where the number is a higher one", text(to / "VERSION") == "1.3.0\n" and text(to / "README.md") == "three" and not (to / ".update").exists() and "install.ps1" in called, said + called)
    # from here on setup goes well, and somebody sits there who answers with Enter
    (to / ".venv").mkdir(exist_ok=True)
    works, there = 'function global:powershell { Log "powershell $args [starts: $env:TERPPILOT_STARTS]"; $global:LASTEXITCODE = 0 }', HOME / "line/there.ps1"
    there.write_text(text(PUBLIC / "get.ps1").replace("[Console]::IsInputRedirected", "$false"), "utf-8")
    sits = works + "\nfunction global:Read-Host($q) { Log \"asked $q\"; '' }"
    at = dict(more=sits, TERPPILOT_HOME=str(to))
    said, code, called = get(me, there, **at, TERPPILOT_VERSION="1.2.0")
    check("an update that went well offers to start it, and Enter does", code == 0 and called.count("asked   Start TerpPilot now?") == 1 and "[starts: 1]" in called and "pythonw.exe -E" in called and "did not finish" not in said, said + called)
    said, code, called = get("goes well", more=works)
    check("a new one that went well: its last line only says where it is, and not again how to start it", code == 0 and said.rstrip().endswith("remove.cmd takes it away.") and "start.cmd in there" not in said, said)
    said, code, called = get(me, there, **at)
    check("  the next one", text(to / "VERSION") == "1.3.0\n" and "-Keep" in called, said + called)
    said, code, called = get(me, there, **at)
    check("the newest is here and set up: that is all it says, no download and no setup", code == 0 and "the newest there is" in said and ".zip" not in called and "powershell" not in called and "pythonw.exe -E" in called, said + called)
    said, code, called = get(me, to / "get.ps1", more=works)
    check("  a script is not asked anything, and nothing starts", code == 0 and "the newest there is" in said and "start " not in called, said + called)
    said, code, called = get(me, there, more=sits.replace("; ''", "; 'n'"), TERPPILOT_HOME=str(to))
    check("  n: it stays closed", "asked" in called and "start " not in called, called)
    # the number and the mark of a finished setup do not say that every file arrived
    list_, mark, whole_list = to / ".venv/files", to / ".venv/ready", text(to / ".venv/files")
    (to / "README.md").write_text("one", "utf-8")
    (to / "LICENSE").unlink()
    said, code, called = get(me, there, more=sits.replace("; ''", "; 'n'"), TERPPILOT_HOME=str(to))
    check("the newest by its number, and two files are not of it. They may be his own changes: a no leaves them", code == 0 and "    README.md" in said and "Nothing was changed" in said and text(to / "README.md") == "one" and mark.exists() and
          ".zip" not in called and "start " not in called, said + called)
    said, code, called = get(me, there, **at)
    check("  a yes, and it puts them back", code == 0 and "the newest there is" not in said and "    README.md" in said and "    LICENSE" in said and
          text(to / "README.md") == "three" and (to / "LICENSE").is_file() and "-Keep" in called, said + called)
    said, code, called = get(me, there, **at)
    check("  then all of it is right again, and nothing has to be done", "the newest there is" in said and ".zip" not in called and text(list_) == whole_list, said + called)
    (to / "README.md").write_text("one", "utf-8")
    list_.unlink(missing_ok=True)
    mark.write_text("1.3.0\n")
    said, code, called = get(me, there, **at)
    check("  a mark from before there was a list, and mixed files: not taken for finished, and repaired", code == 0 and "the newest there is" not in said and text(to / "README.md") == "three" and text(list_) == whole_list, said + called)
    (to / "README.md").write_text("one", "utf-8")
    with open(to / "CHANGELOG.md", "rb") as held:
        msvcrt.locking(held.fileno(), msvcrt.LK_NBLCK, 1)
        said, code, called = get(me, there, **at)
    check("  a file is held while it repairs: it fails, and is not marked as finished", code == 1 and "could not be written" in said and not mark.exists() and not list_.exists() and "install.ps1" not in called, said + called)
    said, code, called = get(me, there, **at)
    check("  once more without that: repaired", code == 0 and text(to / "README.md") == "three" and mark.exists(), said + called)
    (to / "VERSION").write_text("2.0.0\n")
    mark.write_text("2.0.0\n")
    list_.unlink(missing_ok=True)
    said, code, called = get(me, there, **at)
    check("  one that is newer than the newest release, and set up: left alone as before", "the newest there is" in said and ".zip" not in called and "install.ps1" not in called, said + called)
    # what 0.4.22's own update leaves when a file is held: the new CHANGELOG.md, the old VERSION, and some files of each
    (to / "VERSION").write_text("1.2.0\n")
    (to / "README.md").write_text("one", "utf-8")
    with open(to / "src/start.py", "rb") as held:
        msvcrt.locking(held.fileno(), msvcrt.LK_NBLCK, 1)
        said, code, called = get(me, there, **at)
    check("files of two versions, and one is still held: not called the version from before, and start.py can see it", code == 1 and "still half done" in said and "version from before" not in said and (to / ".update/half").is_file(), said)
    said, code, called = get(me, there, **at)
    check("  once more without that: all of the new one", code == 0 and text(to / "VERSION") == "1.3.0\n" and text(to / "README.md") == "three" and not (to / ".update").exists() and mark.exists(), said + called)
    (to / ".venv/unfinished").write_text("")
    get(me, there, **{**at, "more": sits.replace("$global:LASTEXITCODE = 0", "[IO.File]::WriteAllText(\"$env:TERPPILOT_HOME\\.venv\\old window\", ''); $global:LASTEXITCODE = 0", 1)})
    (to / ".venv/unfinished").unlink()
    said, code, called = get(me, there, **at)
    check("  but its window did not get newer with it: the whole way", (to / ".venv/old window").exists() and "install.ps1" in called and "the newest there is" not in said, said + called)
    (to / ".venv/old window").unlink(missing_ok=True)
    (to / ".venv/unfinished").write_text("")
    said, code, called = get(me, there, **at)
    check("  but its packages were cut off: the whole way", "install.ps1" in called and "the newest there is" not in said, said + called)
    (to / ".venv/unfinished").unlink()
    get(me, to / "get.ps1", TERPPILOT_VERSION="1.3.0")
    said, code, called = get(me, to / "get.ps1", more=works)
    check("  or the last setup failed: the whole way as well", "install.ps1" in called and "the newest there is" not in said, said + called)
    other = HOME / "mine"
    other.mkdir()
    (other / "thesis.txt").write_text("x")
    said, code, called = get(me, TERPPILOT_HOME=str(other))
    check("somebody else's folder is not touched", code == 1 and [p.name for p in other.iterdir()] == ["thesis.txt"], said)
    # copies from before there were releases were made with git, and follow the releases from now on
    source = dict(GIT_CONFIG_GLOBAL=str(HOME / "gitconfig"), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0=f"url.{here.as_uri()}.insteadOf",
                  GIT_CONFIG_VALUE_0="https://github.com/OnlyTerp/TerpPilot.git", PATH=f"{Path(git).parent};{SYSTEM};{WINDOWS}")
    said, code, called = get("with git", **source)
    check("with git on the PC: the checked release all the same", text(HOME / "with git/TerpPilot/README.md") == "three" and not (HOME / "with git/TerpPilot/.git").exists(), said)
    me, to = "a clone", HOME / "a clone/TerpPilot"
    subprocess.run([git, "clone", "-q", "--depth", "1", here.as_uri(), str(to)], check=True, **HIDDEN)
    commit("four", "1.4.0", "Four.")
    publish("1.4.0")
    commit("another bad push", "1.4.0")
    said, code, called = get(me, to / "get.ps1", **source)
    check("a clone: an update brings it to the release, not to what was pushed after it", text(to / "README.md") == "four" and "This is TerpPilot 1.4.0. Before, it was 1.3.0." in said, said)
    said, code, called = get(me, to / "get.ps1", **source, TERPPILOT_VERSION="1.2.0")
    check("  asked for an older one: it says how, and that it is not that", "You asked for 1.2.0" in said and text(to / "README.md") == "four", said)
    ahead = HOME / "ahead/TerpPilot"
    subprocess.run([git, "clone", "-q", "--depth", "1", here.as_uri(), str(ahead)], check=True, **HIDDEN)
    said, code, called = get("ahead", ahead / "get.ps1", **source)
    check("  a clone that is newer than the release: stays, and setup goes on", text(ahead / "README.md") == "another bad push" and "install.ps1" in called and "commits of its own" not in said, said + called)
    commit("five", "1.5.0", "Five.")
    publish("1.5.0")
    (to / "README.md").write_text("my own", "utf-8")
    said, code, called = get(me, to / "get.ps1", **source)
    check("  a file you changed yourself: kept, and it says how to go on", code == 1 and "git stash" in said and text(to / "README.md") == "my own", said)
    source["GIT_CONFIG_KEY_0"] = "url.file:///nowhere/.insteadOf"
    said, code, called = get(me, to / "get.ps1", **source)
    check("  an update without internet: says that, and nothing about your changes", code == 1 and "internet connection" in said and "git stash" not in said, said)
    server.shutdown()


def notes(icon=None):
    """Whose picture Windows' notifications show, under a name of this test's own. icon: writes that first."""
    import winreg
    at = rf"Software\Classes\AppUserModelId\{NOTES}"
    if icon:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, at) as key:
            winreg.SetValueEx(key, "IconUri", 0, winreg.REG_SZ, str(icon))
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, at) as key:
            return winreg.QueryValueEx(key, "IconUri")[0]
    except FileNotFoundError:
        return None


def forget_notes():
    import winreg
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\AppUserModelId\{NOTES}")
    except FileNotFoundError:
        pass


def removing():
    root, me = tree("remove me", first), HOME / "goer"
    hub = me / ".cache/huggingface/hub"
    for p in (root / "data/calls", root / "addons/dice", hub / "models--Systran--faster-whisper-base.en/x", hub / "models--mobiuslabsgmbh--faster-whisper-large-v3-turbo/x", hub / "models--Systran--faster-whisper-small/x", me / "TerpPilot/.tools/python", me / "TerpPilot/Report", hub / "models--someone--else"):
        p.mkdir(parents=True)
    (root / "src/start.py").chmod(0o444)
    (root / "holiday.jpg").write_text("x")
    personal = [root / "android/release.jks", root / "linux/my-project.txt"]
    for path in personal:
        path.parent.mkdir(exist_ok=True)
        path.write_text("keep me")
    keep = HOME / "elsewhere"
    keep.mkdir()
    (keep / "precious.txt").write_text("x")
    subprocess.run([SYSTEM + r"\cmd.exe", "/c", "mklink", "/J", str(root / "lab"), str(keep)], **HIDDEN)
    (me / "OneDrive/Desktop").mkdir(parents=True)
    ours, others = [me / w / "TerpPilot.lnk" for w in ("Programs", "OneDrive/Desktop")], me / "Desktop/TerpPilot.lnk"
    others.parent.mkdir(exist_ok=True), ours[0].parent.mkdir(exist_ok=True)
    for at in ours:
        icon(at, root / ".venv/Scripts/pythonw.exe")
    icon(others, HOME / "remove me too/.venv/Scripts/pythonw.exe")
    said, code, _ = run(root / "src/remove.ps1", home="goer")
    check("nobody there to say yes: nothing is removed", (root / "src/app.py").is_file() and "Nothing was removed" in said, said)
    notes(root / "src/terppilot.ico")
    with open(root / "README.md", "rb"):
        said, code, called = run(root / "src/remove.ps1", home="goer", answers="y\nn\nn\n")
        check("remove: another program holds a file. It says so, and can be run again", code == 1 and "README.md could not be deleted" in said and (root / "src/remove.ps1").is_file() and (root / "remove.cmd").is_file(), said)
    # A sentence that starts with y is not consent to delete anything else.
    answers = " YES \nyes but keep my settings\ny\ny\nyou should keep my project\nyes but save the signing key\n"
    said, code, called = run(root / "src/remove.ps1", home="goer", answers=answers, OneDrive=str(me / "OneDrive"))
    check("remove: the program is gone", not any((root / n).exists() for n in (".venv", "src", "install.cmd")), said)
    check("  mobile signing files and Linux projects stay without separate consent",
          all(path.is_file() and path.read_text() == "keep me" for path in personal), said)
    check("  what is yours stays when you say no", (root / "data/calls").is_dir() and (root / "addons/dice").is_dir() and (root / "holiday.jpg").is_file(), said)
    check("  a link is taken away, not what is behind it", not (root / "lab").exists() and (keep / "precious.txt").is_file())
    check("  its speech models go, others stay", [p.name for p in hub.iterdir()] == ["models--someone--else"], [p.name for p in hub.iterdir()])
    check("  it says how many, those for other languages too", "Delete the 3 speech" in said, said)
    check("  the copies of Python and Node for its agents go, what the agents made stays", [p.name for p in (me / "TerpPilot").iterdir()] == ["Report"] and "What background agents made" in said, said)
    check("  so does its name in Windows' notifications", notes() is None, notes())
    check("  its icons go, from the Start menu and from a desktop that OneDrive has. Another copy's stays", not any(p.exists() for p in ours) and others.is_file(), said)
    # remove.ps1 looks at the desktop, and only reads there: an icon that starts another copy is not its own
    root = tree("remove all")
    (root / "data").mkdir()
    notes(HOME / "another copy/src/terppilot.ico")
    shutil.rmtree(me / "TerpPilot/Report")
    r = cmd(root / "remove.cmd", answers="y\ny\n" + "n\n" * 6, cwd=root, env=dict(os.environ, USERPROFILE=str(me), LOCALAPPDATA=str(me / "nothing"), HF_HOME=str(me / "nothing")))
    check("remove.cmd: everything, itself included", not (root / "remove.cmd").exists() and not (root / "data").exists() and "Done" in r.stdout and "cannot be found" not in r.stderr, r.stdout + r.stderr)
    names = subprocess.run([shutil.which("git") or "git", "-C", str(PUBLIC), "ls-tree", "--name-only", "HEAD"], **HIDDEN).stdout.split() if shutil.which("git") else []
    script = (PUBLIC / "src/remove.ps1").read_text("utf-8-sig")
    check("  a name in the notifications that another copy uses stays, and an empty folder of the agents goes", notes() and not (me / "TerpPilot").exists(), (notes(), r.stdout))
    forget_notes()
    left = [n for n in {"mac", *names} if f"'{n}'" not in script]          # mac: not in the project itself, but in every release
    check("  it knows by name all that a release brings", not left, left)


def choosing():
    """configure.py, in this Python, with servers that are not there."""
    from unittest.mock import patch
    os.environ["TERPPILOT_SETUP"] = str(HOME / "chosen.toml")
    sys.path.insert(0, str(first / "src"))
    import configure
    import parts
    asked, said, file, ollama, models = [], [], parts.FILE, ("Ollama", "http://127.0.0.1:11434/v1"), configure.models

    def go(*args, answer=(), found=(), card=0, sizes=None, signed="in", quick=lambda *a: "", have=None):
        """found: what each look for servers sees. signed: both sign-ins, see accounts.state."""
        configure.look = lambda *a, **k: dict(claude=signed, chatgpt=signed, card=card, keys=[], servers=[])
        answer, found, real = list(answer), list(found), builtins.input
        asked.clear(), said.clear()
        configure.models = models if have is None else lambda address, **k: have
        configure.loaded = lambda *a: None       # no real LM Studio lookup in the installer fixture
        configure.servers, configure.card, configure.quick = lambda: found.pop(0) if found else [], lambda: card, quick
        configure.ollama, configure.sizes, configure.can, configure.roomy = lambda a: "x" if sizes else None, lambda r: sizes, lambda *a: [], lambda r, m: m
        configure.cards, configure.others, configure.program = lambda: [card] if card else [], lambda: [], lambda name: ""
        configure.print = lambda *a, **k: said.append(" ".join(map(str, a)))
        configure.given = lambda key, again=False: key          # Windows' own window for a key: lab/key_test.py

        def ask(question=""):
            asked.append(question)
            if not answer:
                raise EOFError
            return answer.pop(0)
        builtins.input, sys.argv = ask, ["configure.py", *args]
        try:
            # An unset environment variable can still resolve through the Windows registry.
            with patch.object(parts, "key", return_value=""), patch.object(parts, "has", return_value=False):
                configure.main()
                return parts.read()
        except EOFError:
            return SystemExit(1)                # as the program itself does it
        except (SystemExit, parts.Wrong) as e:
            return e
        finally:
            builtins.input = real
    s = go(answer=["", ""])
    check("both signed in, Enter twice: Claude and the live voice", s["brain"]["use"] == "claude" and s["voice"]["use"] == "chatgpt", said)
    had = '[brain]\nuse = "local"\nmodel = "m"\neffort = "none"\n\n[thinker]\nuse = "claude"\n\n[voice]\nuse = "local"\nname = "Zira"\n\n[ears]\nuse = "large"\n\n[addons]\nleave_out = ["media"]\n'
    file.write_text(had, "utf-8")
    go(answer=[""])
    check("run again and just press Enter: nothing changes", file.read_text("utf-8") == had, said)
    s = go("--voice", "none", "--yes")
    check("only another voice: the brain, thinker and add-ons stay", s["brain"]["effort"] == "none" and s["voice"]["use"] == "none" and s["thinker"]["use"] == "claude" and s["addons"]["leave_out"] == ["media"], s)
    file.write_text(had, "utf-8")
    s = go("--brain", "chatgpt", "--yes")
    check("only another brain: the voice does not move to the cloud by itself", s["voice"] == dict(use="local", name="Zira") and s["brain"]["use"] == "chatgpt" and s["ears"]["use"] == "large", s)
    check("  and it says that the thinker went", any("setup.before.toml" in x for x in said) and s["thinker"]["use"] == "chatgpt", said)
    s = go("--brain", "local", "--voice", "local", answer=[""], found=[[], [(*ollama, ["m"])]])
    check("no model server yet: it waits and looks again", isinstance(s, dict) and s["brain"]["use"] == "local" and len(asked) == 1, (s, said))
    s = go("--brain", "local", "--yes")
    check("  with -Yes it stops instead", isinstance(s, SystemExit) and not asked, s)
    s = go("--brain", "local", "--voice", "local", answer=["9", "2"], found=[[(*ollama, ["big:27b", "small:4b"])]], card=8, sizes={"big:27b": 17.0, "small:4b": 3.0})
    check("8 GB card: it says which model is too big, and a wrong number is asked again", s["brain"]["model"] == "small:4b" and any("big:27b, 17 GB. Too big for your 8 GB card" in x for x in said) and len(asked) == 2, said)
    little = lambda address, model: parts.light(model)
    new = lambda model, quick=little, brain=("--brain", "local"), address="http://127.0.0.1:1/v1": go(*brain, "--address", address, "--model", model, "--voice", "none", "--yes", quick=quick, have=[model])["brain"].get("effort")
    wrote = lambda effort: file.write_text(re.sub(r'(?m)^effort = .*\n', "", file.read_text("utf-8")).replace("[brain]\n", f'[brain]\neffort = "{effort}"\n' if effort is not None else "[brain]\n"), "utf-8")
    check("a model that was measured with a little thinking gets it by itself, and it is said", new("muse-glimmer-1.5-30b") == "low" and any("thinks only a little" in x for x in said), said)
    check("  another one that never was does not take it over", new("gemma-12b") == "", file.read_text("utf-8"))
    check("  nor does the same one on a server that does not take it", (new("qwen4-35b-a3b"), new("qwen4-35b-a3b", lambda *a: "")) == ("low", ""), file.read_text("utf-8"))
    probes = []

    def not_ready(address, model):
        probes.append((address, model))
        return parts.less(model, lambda body: dict(choices=[dict(message=dict(content="Ready to go"))]))

    new("qwen4-35b-a3b")
    go("--voice", "local", "--yes")
    check("  changing just the voice leaves automatic effort due for validation", new("qwen4-35b-a3b", not_ready) == "" and len(probes) == 1 and "effort" not in configure.before()["brain"], (probes, file.read_text("utf-8")))
    wrote("low")
    check("  the same low written by hand stays without a probe", new("qwen4-35b-a3b", not_ready) == "low" and len(probes) == 1 and any("stays as you set it" in x for x in said), (probes, said))
    check("  a new server must validate even that same low", new("qwen4-35b-a3b", not_ready, address="http://127.0.0.1:2/v1") == "" and probes[-1] == ("http://127.0.0.1:2/v1", "qwen4-35b-a3b"), (probes, file.read_text("utf-8")))
    for brain in (("--brain", "local"), ()):
        for his in ("low", "medium", "none", ""):
            new("qwen4-35b-a3b"); wrote(his); got = new("qwen4-35b-a3b", brain=brain)
            check(f"  what he wrote there himself stays for that model: {his!r}, set up again {'with' if brain else 'without'} -Brain", got == his and not any("thinks only a little" in x or "plans without thinking" in x for x in said) and any("stays as you set it" in x for x in said), (got, said))
            check("    and another model does not take it over", (new("gemma-12b", brain=brain), new("qwen4-35b-a3b", brain=brain)) == ("", "low"), file.read_text("utf-8"))
    wrote(None); check("  one that was set up before this gets it when it is set up again", new("qwen4-35b-a3b", brain=()) == "low", file.read_text("utf-8"))
    wrote("high"); check("another server with the same model must pass its own probe", new("qwen4-35b-a3b", quick=lambda *a: "", address="http://127.0.0.1:2/v1") == "", file.read_text("utf-8"))
    check("  and a new one that was measured gets what is right for it", new("qwen3.8-27b") == "none", file.read_text("utf-8"))
    file.write_text(file.read_text("utf-8").replace('effort = "none"', 'effort = "high"'), "utf-8")
    check("  editing just the value overrides the automatic choice even with its old comment", new("qwen3.8-27b", not_ready) == "high" and len(probes) == 2, (probes, file.read_text("utf-8")))
    wrote("none")
    check("  an explicit none stays even when recommended", new("qwen3.8-27b", not_ready) == "none" and len(probes) == 2, (probes, file.read_text("utf-8")))
    s = go("--brain", "api", "--voice", "none", answer=["OPENROUTER_API_KEY", "a/b"])
    check("an OpenRouter key goes to OpenRouter", s["brain"].get("address") == "https://openrouter.ai/api/v1" and any("not set on this PC" in x for x in said), (s, said))
    s = go("--brain", "api", "--voice", "none", answer=["AIMLAPI_API_KEY", "a/b"])
    check("an AI/ML API key goes to AI/ML API", (s["brain"].get("address"), s["brain"].get("maker"), s["brain"].get("key")) == ("https://api.aimlapi.com/v1", "openai", "AIMLAPI_API_KEY"), s)
    s = go("--brain", "api", "--voice", "none", answer=["TRUSTEDROUTER_API_KEY", ""])
    check("a TrustedRouter key goes to TrustedRouter", (s["brain"].get("address"), s["brain"].get("maker"), s["brain"].get("key")) == ("https://api.trustedrouter.com/v1", "openai", "TRUSTEDROUTER_API_KEY"), s)
    check("  only its verified route, and Enter keeps pictures here", (s["brain"].get("model"), s["brain"].get("sees")) == ("trustedrouter/verified", False), s)
    check("  he hears of both who get it before he is asked about pictures", "to TrustedRouter, and from there to a company that runs the model" in " ".join(said) and "Send pictures as well?" in asked[-1], (said, asked))
    s = go("--brain", "api", "--voice", "none", answer=["sk-or-v1-0123"])
    check("a key itself is never taken", isinstance(s, SystemExit) and "sk-or" not in file.read_text("utf-8"), s)
    brain = lambda s: tuple(s["brain"].get(k) for k in ("key", "address", "model")) if isinstance(s, dict) else s
    router = '[brain]\nuse = "api"\nmaker = "openai"\nkey = "OPENROUTER_API_KEY"\naddress = "https://openrouter.ai/api/v1"\nmodel = "a/b"\n\n[voice]\nuse = "none"\n'
    for text, args, want in (("another key of a known service goes to that one", ("--key", "GROQ_API_KEY", "--model", "m"), ("GROQ_API_KEY", "https://api.groq.com/openai/v1", "m")),
                             ("another model: key and address stay", ("--model", "m"), ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v1", "m")),
                             ("another address of the same service: its key stays", ("--address", "https://openrouter.ai/api/v2", "--model", "m"), ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v2", "m")),
                             ("the address of another known service: its own key", ("--address", "https://api.groq.com/openai/v1", "--model", "m"), ("GROQ_API_KEY", "https://api.groq.com/openai/v1", "m")),
                             ("both said: as he says", ("--key", "OPENROUTER_API_KEY", "--address", "http://gateway.lan/v1", "--model", "m"), ("OPENROUTER_API_KEY", "http://gateway.lan/v1", "m")),
                             ("a Claude key goes to Anthropic", ("--key", "ANTHROPIC_API_KEY"), ("ANTHROPIC_API_KEY", None, "claude-sonnet-5-6"))):
        file.write_text(router, "utf-8"); s = go(*args, "--yes"); check(f"each key to its own service: {text}", brain(s) == want, (s, said))
    for text, args, want in ("a key nobody knows", ("--key", "TOGETHER_API_KEY"), "-Address"), ("an address nobody knows", ("--address", "https://api.example.com/v1"), "-Key"):
        for start in (), ("--brain", "api", "--voice", "none"):
            file.write_text(router, "utf-8"); s = go(*start, *args, "--model", "m", "--yes")
            check(f"  {text}{', from the start' if start else ''}: asked for what is missing, not guessed", isinstance(s, SystemExit) and file.read_text("utf-8") == router and any(want in x for x in said), (s, said))
    file.write_text(router, "utf-8"); s = go("--key", "TOGETHER_API_KEY", "--model", "m", answer=["api.example.com/v1"]); check("  or by a question", brain(s) == ("TOGETHER_API_KEY", "https://api.example.com/v1", "m"), (s, said))
    known = dict(OPENROUTER_API_KEY="openrouter.ai/api/v1", OTHER_KEY="api.example.com"); s = [go("--brain", "api", "--voice", "none", "--key", k, "--address", at, "--model", "m", "--yes")["brain"]["address"] for k, at in known.items()]
    check("an address without https in front: a key does not go out in the clear", s == ["https://openrouter.ai/api/v1", "https://api.example.com/v1"] and not any("Careful" in x for x in said), (s, said))
    s = go("--brain", "api", "--voice", "none", "--key", "OTHER_KEY", "--address", "http://api.example.com/v1", "--model", "m", "--yes")
    check("  with http in front it is taken, with a warning", s["brain"]["address"] == "http://api.example.com/v1" and any("Careful with api.example.com" in x for x in said), (s, said))
    s = go("--brain", "api", "--voice", "none", "--key", "OTHER_KEY", "--address", "gateway.lan:4000", "--model", "m", "--yes")
    check("  a dotted gateway name without a scheme also defaults to HTTPS", s["brain"]["address"] == "https://gateway.lan:4000/v1" and not any("Careful" in x for x in said), (s, said))
    s = go("--brain", "api", "--voice", "none", "--key", "OTHER_KEY", "--address", "http://gateway.lan:4000", "--model", "m", "--yes")
    check("  explicit HTTP at home keeps its scheme and port without a public address warning", s["brain"]["address"] == "http://gateway.lan:4000/v1" and not any("Careful" in x for x in said), (s, said))
    had, body = file.read_text("utf-8"), "aB3dE5fG7hJ9" * 3
    for named, one in ("Groq", "gs" + "k_" + body), ("Google", "AI" + "za" + body), ("one without a beginning of its own", body[:32]), ("Hugging Face", "h" + "f_" + body):
        s = go("--brain", "api", "--voice", "none", "--key", one, "--address", "https://api.example.com/v1", "--model", "m", "--yes")
        check(f"  nor one of another maker, {named}: not kept and not shown", isinstance(s, SystemExit) and file.read_text("utf-8") == had and any("NAME of an environment variable" in x for x in said) and body[:12] not in " ".join(said), (s, said))
    file.write_text("[brain\n", "utf-8")
    s = go("--yes")
    check("a settings file with a mistake is not written over", isinstance(s, parts.Wrong) and file.read_text("utf-8") == "[brain\n", s)
    file.write_text('[brain]\nuse = "claude"\n\n[voice]\nuse = "local"\n\n[ears]\nuse = "small"\n', "utf-8")
    got = []
    sys.modules["faster_whisper"] = types.SimpleNamespace(download_model=got.append)
    s = go("--ears", "gpu")
    check("the card is switched on: the better model", s["ears"]["use"] == "auto" and got[:1] == ["distil-large-v3"], (s, got))
    s = go("--ears", "cpu", "--device")
    check("-Gpu off really means off", s["ears"]["device"] == "cpu", s)

    def nothing(name):
        raise OSError("We couldn't connect to huggingface.co\nmore")
    sys.modules["faster_whisper"].download_model = nothing
    s = go("--ears", "cpu")
    check("no way to the speech models: in plain words, no traceback", isinstance(s, SystemExit) and any("install.cmd -Keep" in x for x in said), said)

    def unloaded(name):
        raise FileNotFoundError("Could not find module 'ctranslate2.dll' (or one of its dependencies)")
    sys.modules["faster_whisper"].download_model = unloaded
    with patch.dict(os.environ, SystemRoot=str(HOME)):          # a new Windows, without the runtime
        s = go("--ears", "cpu")
    check("  Microsoft's runtime is missing: says so, and not that the internet is", isinstance(s, SystemExit) and any("vc_redist" in x for x in said) and not any("internet" in x for x in said), said)


def the_health_check():
    """doctor.py, with the parts that look at this PC taken out."""
    sys.path[:0] = [str(PUBLIC / "src"), str(first / "src")]
    import parts
    parts.FILE, parts.NOW = HOME / "none.toml", None
    spec = importlib.util.spec_from_file_location("doctor", PUBLIC / "src/doctor.py")           # the stand-in has the same name
    d = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(d)
    d.SHORT, d.ARGS, d.HERE, d.OUT = True, types.SimpleNamespace(json=False, ask=False, report=False, patience=.3), first / "src", sys.stdout
    real = d.importlib.import_module
    d.importlib.import_module = lambda name: (_ for _ in ()).throw(ImportError("x"))
    d.packages()
    check("started with another Python: says which one to use", r".venv\Scripts\python src\doctor.py" in d.rows[-1]["fix"], d.rows[-1])
    d.HERE = HOME
    d.packages()
    d.importlib.import_module = real
    check("packages that stay missing: the way out is not the same again", "delete the folder .venv" in d.rows[-1]["fix"], d.rows[-1])
    import winreg
    had = winreg.OpenKey, winreg.QueryValueEx
    winreg.OpenKey, winreg.QueryValueEx = lambda *a: contextlib.nullcontext(), lambda *a: ("Deny", 1)
    d.microphone(dict(voice=dict(use="chatgpt")))
    check("Windows keeps the microphone from programs: said before the first call", d.rows[-1]["needed"] and not d.rows[-1]["ok"] and "desktop apps" in d.rows[-1]["fix"], d.rows[-1])
    winreg.QueryValueEx = lambda *a: ("Allow", 1)
    n = len(d.rows)
    d.microphone(dict(voice=dict(use="none")))
    check("  typing only: not asked about", len(d.rows) == n)
    d.microphone(dict(voice=dict(use="local")))
    winreg.OpenKey, winreg.QueryValueEx = had
    check("  allowed: fine, and no microphone at all is only a note", d.rows[n]["ok"] and not d.rows[n + 1]["needed"], d.rows[n:])

    s, way, admin = parts.read(HOME / "none.toml"), os.environ.pop("HTTPS_PROXY", None), d.ctypes.windll.shell32.IsUserAnAdmin
    os.environ["HTTPS_PROXY"] = "http://127.0.0.1:9"
    d.the_way(s)
    check("a proxy that is gone: said, and what to do", not d.rows[-1]["ok"] and d.rows[-1]["needed"] and "nothing answers at 127.0.0.1, port 9" in d.rows[-1]["seen"] and "HTTPS_PROXY" in d.rows[-1]["fix"], d.rows[-1])
    with socket.create_server(("127.0.0.1", 0)) as door:
        os.environ["HTTPS_PROXY"] = "http://127.0.0.1:%d" % door.getsockname()[1]
        d.the_way(s)
    check("  one that answers: fine", d.rows[-1]["ok"], d.rows[-1])
    os.environ["HTTPS_PROXY"] = "http://ada:s3cret@proxy.example:port"
    d.the_way(s)
    check("  one without a number for its port: said, and the password is not shown", not d.rows[-1]["ok"] and "not complete" in d.rows[-1]["seen"] and "s3cret" not in str(d.rows[-1]), d.rows[-1])
    for bad in ("http://ada:s3cret/x@proxy.example:8080", "http://ada:s3#cret@proxy.example:8080", "ada:s3?cret@proxy.example:8080", "http://ada:33/s3cret@proxy.example:8080", "http://[bad:1"):
        os.environ["HTTPS_PROXY"] = bad
        d.the_way(s)
        check(f"  an address that ends too early shows no piece of the password either: {bad}", not d.rows[-1]["ok"] and d.rows[-1]["seen"] == f"its address is not complete: {'[bad:1' if 'bad' in bad else 'proxy.example:8080'}", d.rows[-1])
    knocked, real = [], d.socket.create_connection
    d.socket.create_connection = lambda at, *a: knocked.append(at) or types.SimpleNamespace(close=lambda: None)
    for sign in "#/?[":
        for word in f"Tr0ub{sign}4dor", f"4711{sign}dor", f"Tr0ub@4dor{sign}x":
            os.environ["HTTPS_PROXY"] = f"http://ada:{word}@proxy.example:8080"
            d.the_way(s)
            check(f"  {word[4:]} in its password: how to write that, no part of it shown, and nobody asked", not d.rows[-1]["ok"] and "%23" in d.rows[-1]["fix"] and not re.search("Tr0ub|4711|dor", str(d.rows[-1])) and not knocked, (d.rows[-1], knocked))
    d.socket.create_connection = real
    del os.environ["HTTPS_PROXY"]
    if way is not None:
        os.environ["HTTPS_PROXY"] = way
    d.ctypes.windll.shell32.IsUserAnAdmin, had = lambda: 1, d.registry
    for value, want in (0, "User Account Control is off"), (1, "not 'as administrator'"):
        d.registry = lambda *a: (value, 1)
        d.rights()
        check("started with all rights: said, and it works anyway", not d.rows[-1]["needed"] and want in d.rows[-1]["fix"], d.rows[-1])
    d.registry, d.ctypes.windll.shell32.IsUserAnAdmin = had, admin
    check("the report names every screen", re.search(r"[0-9]+ x [0-9]+ at [0-9]+ percent", d.screens()), d.screens())
    d.HERE = HOME / "ears"
    d.HERE.mkdir()
    for device, want in ("auto", "-Gpu off"), ("cpu", "Visual C++"):
        (d.HERE / "ears.py").write_text("import os\ndef load(*a): os._exit(0xC0000409 - 2**32)\n")          # what a graphics driver does: no error, the program is gone
        d.ears(dict(ears=dict(use="auto", device=device), voice=dict(use="chatgpt")))
        check(f"speech recognition takes its program down, {device}: said, with the way around", not d.rows[-1]["ok"] and "it crashed, 0xc0000409" in d.rows[-1]["seen"] and want in d.rows[-1]["fix"], d.rows[-1])
    (d.HERE / "ears.py").write_text("def load(*a): raise OSError('no such model')\n")
    d.ears(dict(ears=dict(use="auto", device="auto"), voice=dict(use="local")))
    check("  an ordinary mistake: its own words", "no such model" in d.rows[-1]["seen"], d.rows[-1])
    (d.HERE / "ears.py").write_text("import types\nprint('a library says hello')\ndef load(*a): return types.SimpleNamespace(model=types.SimpleNamespace(device='cpu'))\n")
    d.ears(dict(ears=dict(use="auto", device="cpu"), voice=dict(use="local")))
    check("  and all well", d.rows[-1]["ok"] and "on the processor, loads in" in d.rows[-1]["seen"], d.rows[-1])

    had, node, users = dict(os.environ), d.platform.node, "C:" + r"\Users"            # in pieces: a finished one in here would be found by the search for private things
    os.environ.update(USERNAME="Zoë Müller", COMPUTERNAME="ZOES-TOWER", USERDOMAIN="ACMECORP", USERPROFILE=users + r"\Zoë Müller", ACME_API_KEY="plain-words-as-a-key")
    d.platform.node, d.HERE = lambda: "zoes-tower", first / "src"
    d.rows.clear()
    private = [f"FileNotFoundError(2, 'No such file', '{users}" + r"\\Zoë Müller\\Secret Plans\\TerpPilot\\setup.toml')", "file:///C:/" + "Users/Zo%C3%AB/x/y.txt", "sk-" + "ant-api03-aaaabbbbccccdddd", "Authorization: Bearer eyJhbGciOi.x.y", "plain-words-as-a-key",
               "a0b1c2d3e4f5a6b7c8d9e0f1a2b3", "write to zoe.mueller@acmecorp.example", r"\\nas-at-home\films\private one\a.gguf", "http://den-pc.fritz.box:8080/v1 refused", "http://127.0.0.1.den-pc.example/v1", "10.1." + "2.3 does not answer", "ZOES-TOWER\\zoë müller"]
    for x in private:
        d.row(x, False, x, "x")
    d.row("Model server at http://127.0.0.1:11434/v1", True, "qwen3-coder-30b-a3b-instruct-q4_K_M, build 26100.1")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        d.report(False)
    d.platform.node = node
    os.environ.clear(), os.environ.update(had)
    out = out.getvalue()
    left = [w for w in ("zoë", "zoe", "müller", "mueller", "zoes", "tower", "acme", "secret", "users", "c:", "sk-ant", "eyj", "plain-words", "a0b1c2", "nas-at", "private one", "den-pc", "fritz", "10.1.", "@", *(os.environ[k].lower() for k in ("COMPUTERNAME",) if k in os.environ)) if w in out.lower()]
    check("the report: no names, folders, addresses or keys in it", not left and len(d.rows) == 13, (left, out))
    check("  what helps is still there", all(w in out for w in ("TerpPilot " + (first / "VERSION").read_text().strip(), "Windows 1", "Processor: ", "AVX2", "Memory: ", "Python 3.", "Not right yet: 12", "PASS  Model server at http://127.0.0.1:11434/v1: qwen3-coder-30b-a3b-instruct-q4_K_M, build 26100.1", "setup.toml")), out)
    os.environ.update(USERNAME="Pat O'Brien", USERPROFILE=users + r"\Pat O'Brien")
    seen = [d.clean(x) for x in (users + r"\Pat O'Brien\Divorce\m.gguf", "Cannot connect to host tower:8080", "tower.local:8080", "fe80::1c2d:3e4f:5a6b:7c8d", "at 12:30:45, qwen3:8b on [::1]:8080")]
    os.environ.clear(), os.environ.update(had)
    check("  an apostrophe in a name, a computer at home, a long address", seen == ["<folder>/m.gguf", "Cannot connect to host <address>:8080", "<address>:8080", "<address>", "at 12:30:45, qwen3:8b on [::1]:8080"], seen)
    bare = "aB3dE5fG7hJ9" * 3; seen = [d.clean(f"Error 401: {x} given") for x in ("gs" + "k_" + bare, "xa" + "i-" + bare, "old_" + bare, "gl" + "pat-" + bare[:20])]
    check("  keys of other makers, and one with a word in front", not any(bare[:12] in x for x in seen) and all(x.endswith(" given") for x in seen), seen)
    seen = [d.clean(f"nothing answers at {x}") for x in ("proxy.acme.example, port 8080", "webproxy, port 3128", "fd00::12, port 8080", "127.0.0.1, port 9", "localhost, port 8080", "http://127.0.0.1:11434/v1")]
    check("  a proxy by its name; one on this PC gives nothing away", seen == ["nothing answers at " + x for x in ("<address>, port 8080", "<address>, port 3128", "<address>, port 8080", "127.0.0.1, port 9", "localhost, port 8080", "http://127.0.0.1:11434/v1")], seen)
    check("  nothing was sent, and the address to go to holds nothing about this PC", "Nothing was sent" in out and re.findall(r"https?://github\S+", out) == ["https://github.com/OnlyTerp/TerpPilot/issues/new?template=problem.yml"], out)
    check("  the form behind it is there", all((PUBLIC / f".github/ISSUE_TEMPLATE/{n}.yml").is_file() for n in ("problem", "worked")))
    d.HERE = HOME

    import configure
    from unittest.mock import patch
    d.rows.clear()
    addresses = ["http://api.example.com/v1", "http://gateway.lan/v1", "https://api.example.com/v1"]
    with patch.dict(os.environ, TERP_TEST_KEY="x"), patch.object(configure, "tried", return_value=(None, "open")) as probes:
        for at in addresses:
            d.mind("brain", dict(use="api", maker="openai", model="m", key="TERP_TEST_KEY", address=at), False)
    seen = [(r["ok"], r["needed"]) for r in d.rows]
    check("a key that goes over the internet in the clear: a note about it, and only then",
          seen == [(True, True), (False, False), (True, True), (True, True)] and "https://" in d.rows[1]["fix"]
          and [call.args[0]["address"] for call in probes.call_args_list] == addresses[1:], d.rows)

    ended, had = [], {n: sys.modules.get(n) for n in ("brain", "configure")}
    slow = types.SimpleNamespace(ask=lambda text: time.sleep(30), kill=lambda: ended.append("kill"), close=lambda: ended.append("close"))
    quick = types.SimpleNamespace(ask=lambda text: dict(final="MANGO", total=900), kill=lambda: ended.append("kill"), close=lambda: ended.append("close"))
    sys.modules["configure"] = types.SimpleNamespace(models=lambda address, wait=2: ["tiny"])
    seen, tiny = [], dict(use="local", address="http://127.0.0.1:9/v1", model="tiny", context=32768)
    for one in slow, quick:
        sys.modules["brain"], t = types.SimpleNamespace(make=lambda *a, one=one, **k: one, Down=RuntimeError, plainly=str), time.time()
        d.mind("brain", tiny, False)
        time.sleep(.2)
        seen.append((d.rows[-1]["ok"], round(time.time() - t) < 5, ended[:]))
        ended.clear()
    check("a model that is there but takes for ever: given up in time, called too slow, and its question ended", seen[0] == (False, True, ["kill"]) and any("too slow for this model" in r["fix"] for r in d.rows), seen)
    check("  a quick one passes", seen[1] == (True, True, ["close"]), seen)
    requests = []
    sys.modules["brain"].make = lambda role, system, **k: requests.append(system) or quick
    for one, two, ok in (("Mango.", "**MANGO**", True), ("MANGOES", "MANGO", False),
                         ("Credentials required for MANGO", "MANGO", False), ("MANGO", "credentials required", False)):
        replies = iter((one, two))
        quick.ask = lambda text: requests.append(text) or dict(final=next(replies), total=1)
        d.mind("brain", tiny, False)
        check(f"  the one word must be there both times ({one}, {two})", d.rows[-1]["ok"] == ok, d.rows[-1])
        if not ok:
            check("  diagnostics omit the model's reply", "credentials" not in str(d.rows[-1]).lower() and "MANGOES" not in str(d.rows[-1]), d.rows[-1])
    check("  the answer is only at the start, before all 700 rows and both questions",
          len(requests) == 12 and all(requests[i].startswith("TEST WORD: MANGO\n") and "Row 699:" in requests[i]
          and "".join(requests[i:i+3]).upper().count("MANGO") == 1 for i in range(0, 12, 3)), len(requests))
    for n, m in had.items():
        sys.modules.pop(n) if m is None else sys.modules.update({n: m})

    def ends(**wrong):
        """How it ends when only this is wrong."""
        d.rows.clear()
        d.packages, d.hands, d.microphone, d.ears, d.mind = lambda: True, lambda: None, lambda s: None, lambda s: None, lambda *a: None
        d.disk, d.window, d.running, d.sound = lambda: None, lambda: None, lambda: False, lambda s: None
        d.its_parts = lambda s: None             # they need the packages, which the Python that runs this may not have
        d.signed_in = lambda use: d.row(f"Signed in to {use}", not wrong.get("sign"))
        d.hands = lambda: d.row("Cua Driver", not wrong.get("hands"))
        out, end = [], os._exit
        os._exit = out.append
        try:
            d.main()
        finally:
            os._exit = end
        return out[0]
    check("it ends with 0, with 2 when only a sign-in is missing, else with 1", (ends(), ends(sign=1), ends(sign=1, hands=1)) == (0, 2, 1), (ends(), ends(sign=1), ends(sign=1, hands=1)))


def the_proxy():
    """A company's proxy: this PC itself is reached directly, everything else is looked for behind it."""
    sys.path.insert(0, str(first / "src"))
    import parts
    names = ("HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY")
    had = {k: os.environ.pop(k, None) for k in names}
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(HOME / "models")))
    (HOME / "models/v1").mkdir(parents=True)
    (HOME / "models/v1/models").write_text(json.dumps(dict(data=[dict(id="m")])))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        os.environ.update(HTTPS_PROXY="http://proxy.example:3128", HTTP_PROXY="http://proxy.example:3128")
        check("the internet is looked for behind the proxy", parts.door("api.anthropic.com", 443) == ("proxy.example", 3128), parts.door("api.anthropic.com", 443))
        check("  a model on this PC is not", parts.door("127.0.0.1", 11434) == ("127.0.0.1", 11434))
        r = subprocess.run([sys.executable, "-c", "import configure, sys; print(configure.models(sys.argv[1]))", f"http://127.0.0.1:{server.server_port}/v1"], cwd=first / "src", **HIDDEN)
        check("  and it is found", "['m']" in r.stdout, r.stdout + r.stderr)
        if FLAT:                    # the way app.py looks, cut out of it, because the whole app would start more
            sys.path.insert(0, str(FLAT)); import line; line.parts = parts
            source, space = (FLAT / "app.py").read_text("utf-8"), dict(parts=parts, line=line, threading=threading)
            exec(source[source.index("def missing("):source.index("def edge(")], space)
            os.environ["HTTPS_PROXY"] = os.environ["HTTP_PROXY"] = "http://127.0.0.1:9"
            real, parts.at_home = parts.at_home, lambda m: False
            check("a proxy that is gone: the direct way counts too", space["missing"]([("here", "127.0.0.1", server.server_port)]) == [])
            parts.at_home = real
        os.environ["HTTPS_PROXY"] = os.environ["HTTP_PROXY"] = ""
        check("no proxy: straight there", parts.door("api.anthropic.com", 443) == ("api.anthropic.com", 443))
    finally:
        server.shutdown()
        for k in names:
            os.environ.pop(k, None)
        os.environ.update({k: v for k, v in had.items() if v is not None})


if __name__ == "__main__":
    want = sys.argv[1:]
    for part in (clean_install, by_hand, cut_off, the_ears, the_runtime, no_python, no_way_through, behind_a_company, wrong_places, running, the_room, the_card, the_long_wait, the_window, starting, broke_off, own_powershell, getting, removing, choosing, the_health_check, the_proxy):
        if part is clean_install or not want or any(w in part.__name__ for w in want):
            print(f"\n{part.__name__.replace('_', ' ')}", flush=True)
            try:
                part()
            except Exception as e:
                check(part.__name__, False, repr(e))
    shutil.rmtree(HOME, onerror=lambda do, path, _: (os.chmod(path, 0o666), do(path)))          # git's files are read-only
    print(f"\n{good} of {good + bad}")
    sys.exit(bool(bad))
