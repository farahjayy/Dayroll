@echo off
rem Double-click once on a new computer, before the first start.bat.
rem Builds the private ".venv" folder and installs Dayroll's packages into it.
rem It installs nothing on the rest of the computer.
cd /d "%~dp0"

where uv >nul 2>nul
if errorlevel 1 (
  echo "uv" is not installed, so Dayroll can't be set up yet.
  echo Install it from https://docs.astral.sh/uv/ , then double-click this file again.
  pause
  exit /b 1
)

if exist ".venv\Scripts\python.exe" (
  echo Dayroll is already set up here. Double-click start.bat to open it.
  pause
  exit /b 0
)

echo Setting up Dayroll. This takes a few minutes and needs internet. Keep this window open.
uv venv --python 3.12 .venv
if errorlevel 1 (
  echo.
  echo Could not create the environment. Python 3.12 may be missing.
  echo Install Python 3.12 from https://www.python.org/downloads/ and try again.
  pause
  exit /b 1
)

uv pip install --python ".venv\Scripts\python.exe" -r requirements.txt
if errorlevel 1 (
  echo.
  echo Installing the packages failed. Check your internet connection and try again.
  pause
  exit /b 1
)

echo.
echo Done. Double-click start.bat to open Dayroll.
echo Sorting by content (AI) also needs ExifTool and ffmpeg on this computer.
pause
