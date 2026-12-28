@echo off
rem Ask before removing TerpPilot. Keep the path literal even when it contains an exclamation mark.
setlocal EnableExtensions DisableDelayedExpansion
set "PSModulePath="
set "ERRORLEVEL="
set "script=%~dp0src\remove.ps1"
cd /d "%TEMP%"
rem This file can be gone when PowerShell returns. Read the whole line now and capture its exit code before pause.
setlocal EnableDelayedExpansion
rem (goto) unwinds the batch without reopening it. A child cmd returns the saved status without closing the caller.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "!script!"  & for %%e in (!errorlevel!) do (pause & (goto) 2>nul & "%SystemRoot%\System32\cmd.exe" /d /c exit %%e)
