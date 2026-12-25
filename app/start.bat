@echo off
rem Double-click to start Dayroll. Keep this window open while you use it.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Dayroll isn't set up yet. In this folder run:
  echo   uv venv --python 3.12 .venv
  echo   uv pip install --python .venv\Scripts\python.exe -r requirements.txt
  pause
  exit /b 1
)
".venv\Scripts\python.exe" run.py
pause
