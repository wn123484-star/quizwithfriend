@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "DEV_DIR=C:\Users\Nguyen Han K4\Downloads\Lab_quiztime"
if not exist "wsgi.py" (
    if exist "%DEV_DIR%\wsgi.py" (
        cd /d "%DEV_DIR%"
    )
)

echo ============================================================
echo   DONG DIEU - KHOI CHAY MAY CHU WEB
echo   Thu muc lam viec: %CD%
echo ============================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [CANH BAO] Chua co .venv. Vui long chay 1_setup_env.bat truoc.
    pause
    exit /b 1
)

set "VENV_PY=%CD%\.venv\Scripts\python.exe"

if not exist ".env" (
    copy /y ".env.example" ".env" >nul
)

"%VENV_PY%" scripts\ensure_mysql.py
echo Dang kiem tra va dong bo goi cau hoi JSON moi (neu co)...
"%VENV_PY%" -m app.cli sync-banks
echo.
echo Chon che do chay:
echo   [1] Che do Phat trien (Flask-SocketIO Dev - Ho tro WebSocket va Tu nap lai)
echo   [2] Che do On dinh / Mo mang LAN (Waitress da luong)
echo   [3] Chay toan bo Bot kiem thu tu dong (bot_test1..30)
echo.
set /p RUN_MODE=Nhap lua chon (1, 2 hoac 3 - mac dinh 1): 

if "%RUN_MODE%"=="3" (
    if exist "scripts\run_bot_tests.py" (
        "%VENV_PY%" scripts\run_bot_tests.py
    ) else (
        echo Khong tim thay scripts\run_bot_tests.py
    )
) else if "%RUN_MODE%"=="2" (
    echo Dang chay Waitress tai http://127.0.0.1:5000 ...
    "%VENV_PY%" -m waitress --host=0.0.0.0 --port=5000 --threads=8 wsgi:app
) else (
    echo Dang chay Flask Dev tai http://127.0.0.1:5000 ...
    "%VENV_PY%" wsgi.py
)

pause
