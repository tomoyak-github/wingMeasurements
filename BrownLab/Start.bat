@echo off
cd /d "%~dp0"
python -c "import sys; assert sys.version_info >= (3,9)" >nul 2>&1
if not errorlevel 1 (
 python brown.py
) else (
 py -3 brown.py
)
if errorlevel 1 (
 echo Install Python 3.9 or later and add Python to PATH. No pip packages are needed.
 pause
)
