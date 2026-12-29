"""Setting TerpPilot up on PCs that are not like this one: a company's rule against scripts, the Python of the Microsoft Store or Anaconda, a network drive with
a letter, a 32-bit Windows, PowerShell that starts with TLS 1.0, a second OneDrive. Pieces of the real scripts run in PowerShell, with stand-ins for what they
ask Windows. Nothing is downloaded or installed, and nothing outside the temp folder is written.

    python lab/pc_inst_test.py            POWERSHELL_EXE names another PowerShell
"""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
TOP = Path(__file__).resolve().parents[1]; sys.stdout.reconfigure(encoding="utf-8")
PS = os.environ.get("POWERSHELL_EXE") or shutil.which("powershell") or "powershell"
HOME = Path(tempfile.mkdtemp(prefix="pc-inst-"))
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def text(name): return (TOP / name).read_text("utf-8-sig")


def ps(script, **env):
    """(what it said, exit code)"""
    file = HOME / "run.ps1"; file.write_text(script, "utf-8-sig")
    env = {"TEMP": str(HOME), "TMP": str(HOME), "TMPDIR": str(HOME), "PSModulePath": "", **env}         # PowerShell 7 around it would send the older one to the wrong modules
    if os.name == "nt": env = {k.upper(): v for k, v in env.items()}            # as os.environ has them, or a name is there twice
    r = subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(file)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=100, stdin=subprocess.DEVNULL,
                       env={k: v for k, v in {**os.environ, **env}.items() if v or k.upper() != "PSMODULEPATH"}, creationflags=0x08000000 if os.name == "nt" else 0)
    return r.stdout + r.stderr, r.returncode


def piece(name, begin, end):
    """The lines of a script from the one with begin to the one before end."""
    t = text(name); at = t.find(begin)
    return t[at:t.index(end, at)] if at >= 0 else ""


def rules():
    """install.cmd asks before it starts the installer."""
    line = re.search(r'^"%SystemRoot%\\System32\\WindowsPowerShell\\v1\.0\\powershell\.exe" -NoProfile -Command "(.*)"$', text("install.cmd"), re.M)[1]
    stand = """function Get-ExecutionPolicy { param($Scope) if ($Scope -eq $env:WHO) { $env:RULE } else { 'Undefined' } }
function Get-Content { param($LiteralPath, $Stream) if ($env:MARK -and $LiteralPath -eq 'the script' -and $Stream -eq 'Zone.Identifier') { '[ZoneTransfer]', "ZoneId=$env:MARK" } }
"""
    ask = lambda rule, mark="", who="MachinePolicy": ps(stand + line + "\nexit 0", RULE=rule, MARK=mark, WHO=who, TERPPILOT_SCRIPT="the script")[1]
    check("a company that allows no scripts, or only signed ones", [ask("Restricted"), ask("AllSigned", who="UserPolicy")] == [9, 9])
    check("a company whose rule is RemoteSigned, and files out of a downloaded ZIP: said before it fails", [ask("RemoteSigned", "3"), ask("RemoteSigned", "3", "UserPolicy")] == [8, 8])
    check("  the same rule, and files that came another way: goes on", [ask("RemoteSigned"), ask("RemoteSigned", "1")] == [0, 0])
    check("  no rule: goes on, marked or not", [ask("Undefined", "3"), ask("Unrestricted")] == [0, 0])
    check("  it looks at the file that it starts", 'set "TERPPILOT_SCRIPT=%~dp0src\\install.ps1"' in text("install.cmd"))


def pasted():
    """The one line from the README, on a PC with such a rule."""
    stand = """function Get-Process {}
function Invoke-WebRequest { Write-Host 'it went to the internet'; throw 'no' }
function Get-ItemProperty { param($Path) $all = $env:RULE -split ','; if ("$Path" -like "$($all[0]):*PowerShell") { [pscustomobject]@{ EnableScripts = [int]$all[1]; ExecutionPolicy = $all[2] } } }
Invoke-Expression ([IO.File]::ReadAllText($env:IT))
"""
    get = lambda rule: ps(stand, RULE=rule, IT=str(TOP / "get.ps1"), USERPROFILE=str(HOME), TERPPILOT_HOME=str(HOME / "new"))[0]
    for rule in "HKLM,0,", "HKLM,1,AllSigned", "HKCU,1,AllSigned":
        said = get(rule); check(f"the pasted line where scripts are not allowed ({rule}): said, and nothing is downloaded", "does not allow PowerShell scripts" in said and "internet" not in said, said)
    for rule in "HKLM,1,RemoteSigned", "none,1,x":
        said = get(rule); check(f"  where they are ({rule}): goes on", "does not allow" not in said and "it went to the internet" in said, said)


def recovery():
    """The manual updater must leave an interrupted in-app update to the installed app. No installer or web request here."""
    root = HOME / "manual [update]"
    for name in ("src/app.py", "data/setup.toml", ".venv/ready", "VERSION"):
        path = root / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_text("1.0")
    update = root / ".update"
    body = piece("get.ps1", "    function Get-Names", "    function Ask-Start")
    guard = body + piece("get.ps1", "    function Stop-Here", "    $offline =") + """
$ErrorActionPreference = 'Stop'
function Get-Release { throw 'attempted a download' }
function Get-Version { '1.0' }
function Wait-Closed { if ($env:LATE) { Set-Content -LiteralPath (Join-Path $update 'spare.json') 'late' }; return $true }
& {
    $Here = $env:TARGET
    if ($env:HELD) { $held = [IO.File]::Open((Join-Path $Here '.update/spare.json'), 'Open', 'Read', 'None') }
""" + piece("get.ps1", "    $new = -not", "    $had = if") + """
    'proceeded'
}
exit $LASTEXITCODE
"""
    said, code = ps(guard, TARGET=str(root), TERPPILOT_HOME=str(root))
    check("the release lookup can run without a recovery folder", code == 1 and "attempted a download" in said, said)
    plan = '{"state":"switching","to":"2.0","files":[],"fresh":[],"gone":["retired.py"]}'
    for name, files in (("only the spare", {"spare.json": plan, "old/retired.py": "mine"}),
                        ("only the primary", {"plan.json": plan}), ("a damaged primary", {"plan.json": "{", "spare.json": plan}),
                        ("neither valid", {"plan.json": "{}", "spare.json": "[", "old/retired.py": "mine"}),
                        ("locked spare", {"spare.json": plan}),
                        ("only the originals", {"old/retired.py": "mine"}), ("a manual update too", {"half": "1.0", "spare.json": plan})):
        for key, data in files.items():
            path = update / key; path.parent.mkdir(parents=True, exist_ok=True); path.write_text(data)
        said, code = ps(guard, TARGET=str(root), TERPPILOT_HOME=str(root), HELD="1" if name == "locked spare" else "")
        check(f"update.cmd leaves recovery alone before looking for a release: {name}", code == 1 and "keep the .update folder" in said and "download" not in said and
              all((update / key).is_file() and (update / key).read_text() == data for key, data in files.items()), said)
        shutil.rmtree(update)
    update.mkdir(); (update / "half").write_text("1.0")
    said, code = ps(guard, TARGET=str(root), TERPPILOT_HOME=str(root), LATE="")
    check("a manual update alone may resume", code == 0 and "proceeded" in said and (update / "half").is_file(), said)
    said, code = ps(guard, TARGET=str(root), TERPPILOT_HOME=str(root), LATE="1")
    check("the app started an update while it was closing", code == 1 and "keep the .update folder" in said and (update / "spare.json").is_file(), said)
    copy = body + """
$ErrorActionPreference = 'Stop'
$mark, $files = (Join-Path $env:TARGET '.venv/ready'), (Join-Path $env:TARGET '.venv/files')
$it = @{version='2.0'}
function Get-Names {
    if ($env:LATE) { Set-Content -LiteralPath (Join-Path $to '.update/spare.json') 'late' }
}
Copy-Over $env:TARGET $env:TARGET $env:TARGET
'copied'
"""
    said, code = ps(copy, TARGET=str(root))
    check("recovery began during a download: no copy starts", code != 0 and "copied" not in said and (root / ".venv/ready").exists() and (update / "spare.json").exists(), said)
    (update / "spare.json").unlink()
    said, code = ps(copy, TARGET=str(root), LATE="1")
    check("a journal appeared during the copy: stop after cleaning up only the manual marker", code != 0 and "copied" not in said and not (update / "half").exists() and (update / "spare.json").is_file(), said)
    (update / "spare.json").unlink()
    said, code = ps(copy, TARGET=str(root), LATE="")
    check("a clean manual copy leaves no marker or empty folder", code == 0 and "copied" in said and not update.exists(), said)


def pythons():
    """Which Python it takes."""
    ask = re.search(r"\$ask = '(.*)'$", text("src/install.ps1"), re.M)[1].replace("''", "'")
    def takes(prefix):
        code = f"import sys, sysconfig, types; sys.modules['ensurepip'] = types.ModuleType('ensurepip'); sys.base_prefix = {prefix!r}; sys.version_info = (3, 12, 1); sysconfig.get_platform = lambda: 'win-amd64'\nexec({ask!r})"
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True); return bool(r.stdout.strip()) if not r.returncode else r.stderr
    check("the Python from the Microsoft Store is passed over", takes(r"C:\Program Files\WindowsApps\PythonSoftwareFoundation.Python.3.12_3.12.2800.0_x64__qbz5n2kfra8p0") is False)
    check("  the one from python.org is taken", takes(r"C:\Program Files\Python312") is True, takes(r"C:\Program Files\Python312"))
    if not REAL: return
    (HOME / "conda.ps1").write_text("if ($env:Path -like '*conda*') { exit 0 } else { exit 1 }"); (HOME / "plain.ps1").write_text("exit 0")
    find = piece("src/install.ps1", "function Find-Python", "function Install-Packages")
    stand = """function Get-Command { param($Name) $Name -in 'py', 'python' }
function py { $global:LASTEXITCODE = 0; if ("$($args[0])" -eq '-3.11') { $env:FIRST } }
function python { $global:LASTEXITCODE = 0; $env:LAST }
"""
    def found(first, last): return ps(stand + find + "\n$env:Path = 'conda'" + "\n\"[$(Find-Python)] $env:Path\"", FIRST=first and str(HOME / first), LAST=last and str(HOME / last))[0]
    said = found("conda.ps1", "plain.ps1"); check("a Python that finds its parts only in Anaconda's own window: the next one", "plain.ps1]" in said, said)
    check("  and the path is as it was", "] conda" in said, said)
    said = found("conda.ps1", ""); check("  no other one: none, so 3.11 is offered", "[]" in said, said)
    said = found("plain.ps1", ""); check("  an ordinary one is taken", "plain.ps1]" in said, said)


def places():
    """Folders and PCs where it cannot be."""
    cut = piece("src/install.ps1", "if ([Environment]::OSVersion", "$room = 105").split("\n", 1)[1].replace("[Environment]::Is64BitOperatingSystem", "($env:BITS -ne '32')")
    room = piece("src/install.ps1", "if (-not (Test-Path -LiteralPath $Venv)) {\n    foreach", "# ---- a company's proxy").split("\n}\n")[0].replace("[IO.Path]::GetPathRoot($_)", "$_") + "\n}\n"
    cloud = next(x for x in text("src/install.ps1").splitlines() if "OneDrive copies" in x)
    stand = """function Stop-Here($t) { "STOP $t"; exit 1 }
function Warn($t) { "WARN $t" }
function New-Object { param($What, $Path) if ($What -ne 'IO.DriveInfo' -or "$Path".StartsWith('\\\\')) { throw 'not a drive' }; [pscustomobject]@{ DriveType = $env:KIND; AvailableFreeSpace = 9e9 } }
$Root = $env:ROOT; $User = $env:ME; $Venv = $env:VENV
"""
    go = lambda what, **env: ps(stand + what + "\n'went on'", **{**dict(ROOT=r"C:\TerpPilot", ME=r"C:\me", VENV=str(HOME / "none"), KIND="Fixed", BITS="64", OneDrive="", OneDriveCommercial="", OneDriveConsumer=""), **env})[0]
    said = go(cut, KIND="Network"); check("a network drive with a letter: said before anything is loaded", "STOP This folder is on a network" in said, said)
    said = go(cut, KIND="Network", VENV=str(HOME)); check("  a copy that is set up there already: goes on", "went on" in said and "STOP" not in said, said)
    said = go(cut, ROOT="\\\\server\\share\\TerpPilot"); check("  \\\\server, as before", "STOP This folder is on a network" in said, said)
    said = go(cut); check("  a drive of this PC: goes on", "went on" in said and "STOP" not in said, said)
    said = go(cut, BITS="32"); check("a 32-bit Windows: said at the start", "STOP TerpPilot needs a 64-bit Windows" in said, said)
    said = go(room, ME="\\\\server\\people\\me"); check("a user folder on a share does not count as a full disk", "went on" in said and "STOP" not in said and "not a drive" not in said, said)
    work = dict(OneDrive=r"C:\me\OneDrive", OneDriveConsumer=r"C:\me\OneDrive", OneDriveCommercial=r"C:\me\OneDrive - Work")
    said = go(cloud, ROOT=r"C:\me\OneDrive - Work\TerpPilot", **work); check("the second OneDrive of a PC: a word about it", "WARN OneDrive" in said, said)
    said = go(cloud, ROOT=r"C:\me\OneDrive\TerpPilot", **work); check("  once, not twice, in the first", said.count("WARN OneDrive") == 1, said)
    said = go(cloud, ROOT=r"C:\me\OneDrive tools\TerpPilot", **work); check("  not next to it", "WARN" not in said, said)


def cards():
    """The question about hearing with the NVIDIA card, with a stand-in for nvidia-smi."""
    ask = piece("src/install.ps1", "function Ask-Card", "function Get-Why").replace("$seconds = 20", "$seconds = 5"); part = piece("src/install.ps1", "    elseif ($Gpu -eq 'auto' -and -not $Keep", "}\nif (-not (Test-Path \"$env:SystemRoot").replace("    elseif", "if", 1)
    ask += piece("src/install.ps1", "function Test-Room", "$card = $Gpu")
    stand = """function Say($t) {}
function Warn($t) { Write-Host "WARN $t" }
function New-Object { param($What, $Values)
    if ($What -eq 'IO.DriveInfo') { return [pscustomobject]@{ AvailableFreeSpace = [double]$env:SPACE } }
    Microsoft.PowerShell.Utility\\New-Object $What $Values
}
$drives = @('C:'); $good = $true
function Note($t) { "NOTE $t" }
function Ask-Yes($t) { Write-Host "ASK $t" }
$Gpu = 'auto'; $Keep = $false; $uses = $env:USES
function Get-Command { [pscustomobject]@{ Source = $env:SMI } }
"""
    nt = os.name == "nt"; smi = HOME / ("smi.cmd" if nt else "smi.sh")
    def go(new, old=None, uses="ears", space=9_000_000_000):
        """new: its answer when it is asked about the kind of card too. None: it hangs. old: when it is only asked about the memory."""
        for name, said in ("new", new), ("old", old): (HOME / name).write_text(said or "", "ascii")
        if nt: smi.write_text("@echo off\n" + ("ping -n 15 127.0.0.1 >nul" if new is None else f'echo %* | findstr compute_cap >nul && (type "{HOME / "new"}") || (type "{HOME / "old"}")') + "\n", "ascii")
        else: smi.write_text("#!/bin/sh\n" + ("exec sleep 40" if new is None else f'case "$*" in *compute_cap*) cat "{HOME}/new";; *) cat "{HOME}/old";; esac') + "\n"); smi.chmod(0o755)
        return ps(stand + ask + part + '\n"went on, $mb"', SMI=str(smi), USES=uses, SPACE=str(space))[0]
    no = 'Field "compute_cap" is not a valid field to query.\n\n'
    for name, new, old in ("an RTX card", "8.9, 24564\n", None), ("a GTX 1060", "6.1, 6144\n", None), ("a driver that does not know the kind", no, "24564\r\n"), ("a card that does not say its kind", "[N/A], 8192\n", None), ("a small old one first, a large new one second", "5.2, 2048\n12.0, 16303\n", None):
        said = go(new, old); check(f"{name}: hearing with it is offered", "ASK Hear with your NVIDIA card" in said and "NOTE" not in said, said)
    said = go("8.9, 24564\n", space=1_000_000_000); check("RTX but no room for its libraries: says why, no offer", "ASK" not in said and "WARN Hearing with your NVIDIA card" in said and "went on" in said, said)
    said = go("5.2, 12288\n"); check("a Titan X from before the GTX 10: no 1.3 GB for nothing, and he hears why", "ASK" not in said and "older than the GTX 10" in said and "went on" in said, said)
    said = go("7.5, 4096\n"); check("4 GB: not offered, as before", "ASK" not in said and "NOTE" not in said and "went on, 4096" in said, said)
    said = go("8.9, 12288\n", uses="home"); check("a model at home needs all of 12 GB, as before", "ASK" not in said and "has 12 GB" in said, said)
    said = go("NVIDIA-SMI has failed because it couldn't communicate with the NVIDIA driver.\n", "NVIDIA-SMI has failed\n"); check("a broken driver: goes on without it", "ASK" not in said and "went on, 0" in said, said)
    said = go(None); check("a driver that hangs: the setup says so and goes on", "ASK" not in said and "does not answer" in said and "went on" in said, said)


def downloads():
    line = next((x for x in text("src/install.ps1").splitlines() if "SecurityProtocol" in x), "")
    now = lambda first: ps(f"[Net.ServicePointManager]::SecurityProtocol = {first}\n{line}\n\"now $([int][Net.ServicePointManager]::SecurityProtocol)\"")[0]
    said = now("[Net.SecurityProtocolType]::Tls"); check("PowerShell that starts with TLS 1.0: 1.2 comes along", f"now {192 | 3072}" in said, said)
    said = now("[Net.SecurityProtocolType]0"); check("  where Windows itself chooses, it stays that way", "now 0" in said, said)


if __name__ == "__main__":
    try: REAL = ps("'{0}' -f 42")[0].strip() == "42"
    except (OSError, subprocess.TimeoutExpired): REAL = False
    if not REAL: print("LOOK  no PowerShell here, so only the question to each Python was tried")
    for part in (rules, pasted, recovery, pythons, places, cards, downloads) if REAL else (pythons,): part()
    shutil.rmtree(HOME, ignore_errors=True)
    print(f"\n{good} of {good + bad}"); sys.exit(bool(bad))
