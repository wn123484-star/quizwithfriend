@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "DEV_DIR=C:\Users\Nguyen Han K4\Downloads\Lab_quiztime"
if not exist "scripts\download_assets.py" (
    if exist "%DEV_DIR%\scripts\download_assets.py" (
        cd /d "%DEV_DIR%"
    )
)

echo ============================================================
echo   DONG DIEU - TAI THU VIEN GIAO DIEN CHAY OFFLINE
echo   Thu muc lam viec: %CD%
echo ============================================================
echo.

if exist ".venv\Scripts\python.exe" (
    "%CD%\.venv\Scripts\python.exe" scripts\download_assets.py
) else (
    python scripts\download_assets.py
)

echo.
pause
