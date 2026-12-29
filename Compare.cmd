@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
set "INPUT=samples\annual.txt"
if not "%~1"=="" set "INPUT=%~f1"
"%PY%" -m agentic_presentation.office_run "%INPUT%"
if errorlevel 1 echo Comparison unavailable. See the message above. Use Start.cmd for regular export.
pause
