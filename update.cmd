@echo off
rem Brings this copy of TerpPilot up to date. Your settings, sign-ins and history stay. All in one line, because this file may be replaced meanwhile.
rem PowerShell by its full name: cmd looks in the folder somebody stands in first, and that can be one full of downloads
setlocal & set "PSModulePath=" & "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0get.ps1" & call set code=%%errorlevel%% & pause & call exit /b %%code%%
