@echo off
setlocal
cd /d "%~dp0"
title StataPilot - Local Stata
if not exist ".venv\Scripts\python.exe" (
 echo Run Install.cmd first.
 pause
 exit /b 1
)
echo Local use only. Read DISCLAIMER.md. Press Ctrl+C to stop.
".venv\Scripts\python.exe" -B -X utf8 server.py
if errorlevel 1 pause
