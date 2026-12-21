@echo off
setlocal
cd /d "%~dp0"
echo StataPilot beta - Read DISCLAIMER.md before use.
echo This installer uses Python 3.11 and downloads dependencies from PyPI.
if exist ".venv\Scripts\python.exe" goto install
py -3.11 -m venv .venv
if not errorlevel 1 goto install
python -c "import sys;sys.exit(sys.version_info[:2]!=(3,11))"
if errorlevel 1 goto fail
python -m venv .venv
if errorlevel 1 goto fail
:install
".venv\Scripts\python.exe" -c "import sys;sys.exit(sys.version_info[:2]!=(3,11) or sys.maxsize<2**32)"
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip check
if errorlevel 1 goto fail
echo Installation complete. Run Start.cmd.
if /i not "%~1"=="--quiet" pause
exit /b 0
:fail
echo Installation failed. Check Python 3.11 x64, network and write access.
if /i not "%~1"=="--quiet" pause
exit /b 1
