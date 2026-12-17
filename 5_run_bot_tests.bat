@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "DEV_DIR=C:\Users\Nguyen Han K4\Downloads\Lab_quiztime"
if not exist "scripts\run_bot_tests.py" (
    if exist "%DEV_DIR%\scripts\run_bot_tests.py" (
        cd /d "%DEV_DIR%"
    )
)

echo ============================================================
echo   DONG DIEU - CHAY HE THONG BOT KIEM THU (bot_test1..30)
echo   Thu muc lam viec: %CD%
echo ============================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [CANH BAO] Chua co .venv. Vui long chay 1_setup_env.bat truoc.
    pause
    exit /b 1
)

"%CD%\.venv\Scripts\python.exe" scripts\ensure_mysql.py
"%CD%\.venv\Scripts\python.exe" scripts\run_bot_tests.py %*
echo.
pause
