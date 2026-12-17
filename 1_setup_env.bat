@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"

set "DEV_DIR=C:\Users\Nguyen Han K4\Downloads\Lab_quiztime"
if not exist "app\__init__.py" (
    if exist "%DEV_DIR%\app\__init__.py" (
        cd /d "%DEV_DIR%"
    )
)

echo ============================================================
echo   DONG DIEU - KHOI TAO MOI TRUONG PYTHON va CO SO DU LIEU
echo   Thu muc lam viec: %CD%
echo ============================================================
echo.

set "SYS_PY_CMD="
set "HAS_PY314=0"

py -3.14 --version >nul 2>&1
if not errorlevel 1 (
    set "SYS_PY_CMD=py -3.14"
    set "HAS_PY314=1"
    for /f "delims=" %%p in ('py -3.14 --version') do echo [OK] Uu tien dung %%p
) else (
    where python >nul 2>&1
    if errorlevel 1 (
        echo [LOI] Khong tim thay Python trong PATH. Hay cai Python 3.14 bang lenh:
        echo       winget install Python.Python.3.14
        pause
        exit /b 1
    )
    set "SYS_PY_CMD=python"
    for /f "delims=" %%p in ('python --version') do echo [OK] Dang dung %%p
)

where git >nul 2>&1
if errorlevel 1 (
    echo [CANH BAO] Khong tim thay Git. Tinh nang 4_git_push.bat se can cai Git.
) else (
    for /f "delims=" %%g in ('git --version') do echo [OK] %%g
)

if exist ".venv\Scripts\python.exe" (
    if "!HAS_PY314!"=="1" (
        ".venv\Scripts\python.exe" --version | findstr /C:"3.14" >nul
        if errorlevel 1 (
            echo [NANG CAP] Phat hien .venv cu khong phai Python 3.14. Dang tao lai .venv voi Python 3.14...
            rmdir /s /q ".venv"
        )
    )
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/6] Dang tao moi truong ao .venv bang !SYS_PY_CMD!...
    !SYS_PY_CMD! -m venv .venv
    if errorlevel 1 (
        echo [LOI] Khong the tao .venv.
        pause
        exit /b 1
    )
) else (
    for /f "delims=" %%v in ('".venv\Scripts\python.exe" --version') do echo [1/6] Da co san .venv voi %%v
)

set "VENV_PY=%CD%\.venv\Scripts\python.exe"

"%VENV_PY%" -m pip --version >nul 2>&1
if errorlevel 1 (
    echo [LOI] Khong tim thay pip trong .venv.
    pause
    exit /b 1
)

echo [2/6] Dang kiem tra thu vien tu requirements.txt...
"%VENV_PY%" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [LOI] Cai dat thu vien pip that bai. Kiem tra ket noi mang.
    pause
    exit /b 1
)

if not exist ".env" (
    echo [3/6] Chua co tep .env, dang sao chep tu .env.example...
    copy /y ".env.example" ".env" >nul
    echo [LUU Y] Hay mo tep .env de kiem tra cau hinh MySQL, Google OAuth va Groq Key.
) else (
    echo [3/6] Da co san tep .env.
)

echo [4/6] Dang kiem tra thu vien giao dien offline...
if not exist "static\vendor\bootstrap\bootstrap.min.css" (
    "%VENV_PY%" scripts\download_assets.py
) else (
    echo [OK] Da co san thu vien offline trong static\vendor\.
)

echo [5/6] Dang kiem tra MySQL / SQLite va khoi tao bang, nap goi JSON...
"%VENV_PY%" scripts\ensure_mysql.py
"%VENV_PY%" -m app.cli init-all
if errorlevel 1 (
    echo.
    echo [LOI] Khong the khoi tao co so du lieu. Kiem tra lai tep .env.
) else (
    echo [6/6] Dang tu dong chay cac Bot kiem thu neu co (bot_test1..30)...
    if exist "scripts\run_bot_tests.py" (
        "%VENV_PY%" scripts\run_bot_tests.py
    )
    echo.
    echo [THANH CONG] He thong da san sang! Chay 3_run_server.bat de mo web.
)

echo.
pause
