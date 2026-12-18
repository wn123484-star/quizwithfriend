@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PY_CMD=python"
if exist ".venv\Scripts\python.exe" (
    set "PY_CMD=%CD%\.venv\Scripts\python.exe"
)

"%PY_CMD%" bot_squad\squad_runner.py
pause
