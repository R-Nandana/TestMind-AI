@echo off
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -m testmind.desktop.main
) else (
  python -m testmind.desktop.main
)
if errorlevel 1 (
  echo Python 3.10 or newer with Tk is required. Get it from https://www.python.org/downloads/
  pause
)
