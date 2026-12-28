@echo off
rem Sets TerpPilot up in this folder. Double-click it, or: install.cmd -Brain local -Voice local -Yes
setlocal DisableDelayedExpansion
rem started from PowerShell 7, the older PowerShell would look for its own parts in the wrong place
set "PSModulePath="
set code=1
if not exist "%~dp0src\install.ps1" (
  echo.
  echo   The rest of TerpPilot is not next to this file. If you opened it inside the ZIP: right-click the ZIP,
  echo   choose Extract All, and run install.cmd in the new folder.
  echo.
  goto end
)
rem Keep Windows tools available even with a damaged PATH. Run both PowerShell steps by their full system path.
set "ERRORLEVEL="
set "PATH=%PATH%;%SystemRoot%\System32;%SystemRoot%\System32\WindowsPowerShell\v1.0"
rem what whoever manages this PC has set counts, the machine's before the user's. RemoteSigned stops only a script that is marked as coming from the internet, as after downloading the ZIP
set "TERPPILOT_SCRIPT=%~dp0src\install.ps1"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -Command "$p = 'MachinePolicy', 'UserPolicy' | ForEach-Object { Get-ExecutionPolicy -Scope $_ } | Where-Object { $_ -ne 'Undefined' } | Select-Object -First 1; if ($p -in 'Restricted', 'AllSigned') { exit 9 }; if ($p -eq 'RemoteSigned' -and (Get-Content -LiteralPath $env:TERPPILOT_SCRIPT -Stream Zone.Identifier -ErrorAction SilentlyContinue) -match '^ZoneId=[34]') { exit 8 }; exit 0"
if %errorlevel%==8 (
  echo.
  echo   Whoever manages this PC has set a rule for PowerShell, called RemoteSigned: a script from the internet runs
  echo   only if it is signed. The installer, src\install.ps1, came from the internet and is not signed, so Windows
  echo   would stop it. Nothing was changed. Only they can change that rule or allow this program. Show them this text.
  echo.
  goto end
)
if %errorlevel%==9 (
  echo.
  echo   Whoever manages this PC does not allow PowerShell scripts like the installer, src\install.ps1, to run here.
  echo   Ask them about it, or follow "Setting it up by hand" in docs\PROBLEMS.md.
  echo.
  goto end
)
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0src\install.ps1" %*
set code=%errorlevel%
:end
rem double-clicked: the window would close before anybody could read it
setlocal EnableDelayedExpansion
set "how=!cmdcmdline!"
if "%~1"=="" if not "!how:/c=!"=="!how!" pause
exit /b %code%
