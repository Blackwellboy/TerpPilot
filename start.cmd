@echo off
setlocal DisableDelayedExpansion
rem Starts TerpPilot. Then press Ctrl+Alt+L and talk, or Ctrl+Alt+K and type. With -Repair it first puts back what is missing: src\start.py asks for that, after a Yes
rem Another Python on this PC may have set these for all of them. The one in here would look for its own parts there, and not start
set "PYTHONHOME="
set "PYTHONPATH="
if /i "%~1"=="-Repair" goto repair
:start
set "TERPPILOT_STARTS="
if not exist "%~dp0.venv\Scripts\pythonw.exe" goto missing
if exist "%~dp0.venv\unfinished" goto missing
"%~dp0.venv\Scripts\python.exe" -c "" >nul 2>nul || goto missing
rem Not with "start": TerpPilot would hold on to the output of whoever runs this, and a script that reads it would wait until TerpPilot is closed
"%~dp0.venv\Scripts\python.exe" -I -c "import subprocess, sys; subprocess.Popen(sys.argv[1:])" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0src\start.py" || exit /b 1
exit /b 0
:missing
echo.
echo   TerpPilot is not set up yet, its setup was cut off, or the Python it was made with is gone.
echo   Run install.cmd, it goes on from there and keeps your settings.
echo.
rem nobody there to answer is a no. By its full name: cmd looks in the folder somebody stands in first, and that can be one full of downloads
"%SystemRoot%\System32\choice.exe" /c YN /m "  Run it now"
if not "%errorlevel%"=="1" goto failed
:repair
rem without settings it was never set up to the end, and then it has to ask what to run on. It starts TerpPilot by itself after that
if not exist "%~dp0data\setup.toml" goto setup
rem it is started from here after that, so setup does not ask about it. And start.py does not offer the same repair again
set "TERPPILOT_STARTS=1"
set "TERPPILOT_REPAIRED=1"
rem from inside the folder: "call" reads a % or a ^ in the folder's own name a second time, and then does not find it
pushd "%~dp0"
call .\install.cmd -Keep
set "code=%errorlevel%"
popd
if "%code%"=="0" goto start
:failed
set "TERPPILOT_STARTS="
echo.
pause
exit /b 1
:setup
pushd "%~dp0"
call .\install.cmd
set "code=%errorlevel%"
popd
exit /b %code%
