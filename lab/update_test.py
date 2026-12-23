"""update.cmd on a changed copy that did not come through git: it must not put the original over it. Needs PowerShell; fetches nothing and installs nothing.

  python lab/update_test.py
"""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHELL = os.environ.get("POWERSHELL") or shutil.which("powershell") or shutil.which("pwsh")
# Stands in for the download, the unpacking and the running programs.
STUBS = """function Get-Process { }
function Invoke-WebRequest { param($Uri, $OutFile, [switch]$UseBasicParsing) 'x' | Set-Content $OutFile }
function Expand-Archive { param($a, $b) $null = New-Item -ItemType Directory (Join-Path $b 'TerpPilot-main/src') -Force; 'original' | Set-Content (Join-Path $b 'TerpPilot-main/src/app.py') }
"""


def update(changed):
    """What app.py says after an update, and what the update said."""
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "src").mkdir()
        (t / "src/app.py").write_text("his own")
        (t / "src\\app.py").write_text("his own") if os.name != "nt" else None        # PowerShell elsewhere may take the backslash as part of the name
        if changed:
            (t / "CHANGES-FROM-UPSTREAM.md").write_text("changed")
        (t / "install.cmd").write_text("@exit /b 0" if os.name == "nt" else "#!/bin/sh\n")
        (t / "install.cmd").chmod(0o755)
        (t / "get.ps1").write_bytes((ROOT / "get.ps1").read_bytes())
        (t / "go.ps1").write_text(STUBS + f". '{t / 'get.ps1'}'\n")
        out = subprocess.run([SHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(t / "go.ps1")], capture_output=True, text=True, timeout=60, cwd=t)
        return (t / "src/app.py").read_text().strip(), out.stdout + out.stderr


if not SHELL:
    sys.exit("no PowerShell here")
said, out = update(True)
plain, out2 = update(False)
ok = said == "his own" and "changed version" in " ".join(out.split()) and plain == "original"
print("PASS" if ok else "FAIL", "an_update_leaves_a_changed_copy_alone", "" if ok else (said, out[-600:], plain, out2[-600:]))
sys.exit(not ok)
