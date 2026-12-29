@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" -m agentic_presentation.library_ui
    exit /b 0
)
python -m agentic_presentation.library_ui
if errorlevel 1 pause
