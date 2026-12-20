@echo off
setlocal
cd /d "%~dp0"
rem Use an installed Python interpreter only. No installation or internet.
where python >nul 2>nul
if not errorlevel 1 (
 python -c "import tkinter" >nul 2>nul
 if not errorlevel 1 (
  python pixel_caliper.py
  if errorlevel 1 pause
  exit /b
 )
)
echo Python with Tk unavailable. Opening the included offline browser edition.
start "" "%~dp0Offline.html"
