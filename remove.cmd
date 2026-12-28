@echo off
rem Takes TerpPilot off this PC. It asks about each thing first. All in one line, because this file goes as well.
rem PowerShell by its full name: cmd looks in the folder somebody stands in first, and that can be one full of downloads
setlocal & set "PSModulePath=" & cd /d "%TEMP%" & "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0src\remove.ps1" & call set code=%%errorlevel%% & pause & call exit /b %%code%%
