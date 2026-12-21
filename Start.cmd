@echo off
cd /d "%~dp0"
title StataPilot - Local Stata
echo Starting StataPilot...
python -B -X utf8 server.py
if errorlevel 1 pause
