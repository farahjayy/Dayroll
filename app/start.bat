@echo off
rem Double-click to start Dayroll. Keep this window open while you use it.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Dayroll isn't set up yet. Close this window, double-click setup.bat once,
  echo then double-click start.bat again.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" run.py
pause
