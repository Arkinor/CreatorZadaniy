@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
title ServiceCreator - setup
if not exist ".venv\Scripts\python.exe" (
    py -3.11 -m venv .venv
    if errorlevel 1 goto :failed
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :failed
echo Setup complete.
pause
exit /b 0

:failed
echo Setup failed. Check Python 3.11 x64 and the Python launcher.
pause
exit /b 1
