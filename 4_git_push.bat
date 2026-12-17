@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"

set "DEV_DIR=C:\Users\Nguyen Han K4\Downloads\Lab_quiztime"
if not exist "wsgi.py" (
    if exist "%DEV_DIR%\wsgi.py" (
        cd /d "%DEV_DIR%"
    )
)

set "REPO_URL=https://github.com/wn123484-star/quizwithfriend.git"

echo ============================================================
echo   DONG DIEU - DONG BO MA NGUON LEN GITHUB AN TOAN
echo   Thu muc lam viec: %CD%
echo ============================================================
echo.

where git >nul 2>&1
if errorlevel 1 (
    echo [LOI] May chua cai Git. Vui long cai Git for Windows truoc.
    pause
    exit /b 1
)

if not exist ".git" (
    echo Dang khoi tao kho Git cuc bo...
    git init
    git branch -M main
)

git remote get-url origin >nul 2>&1
if errorlevel 1 (
    echo Dang gan remote origin: %REPO_URL%
    git remote add origin "%REPO_URL%"
) else (
    for /f "delims=" %%u in ('git remote get-url origin') do echo [OK] Remote hien tai: %%u
)

git ls-files --error-unmatch .env >nul 2>&1
if not errorlevel 1 (
    echo [BAO MAT] Phat hien tep .env dang bi theo doi boi Git! Dang go khoi chi muc...
    git rm --cached .env >nul 2>&1
)

echo.
echo --- Trang thai thay doi hien tai ---
git status -s
echo.

set "COMMIT_MSG="
set /p COMMIT_MSG=Nhap thong diep commit (de trong de tu dat theo ngay gio): 

if "%COMMIT_MSG%"=="" (
    for /f "tokens=1-3 delims=/ " %%a in ("%date%") do set "DSTR=%%c-%%b-%%a"
    set "TSTR=%time: =0%"
    set "COMMIT_MSG=Cap nhat ma nguon Dong Dieu !DSTR! !TSTR:~0,5!"
)

git add .
git commit -m "!COMMIT_MSG!"
if errorlevel 1 (
    echo Khong co thay doi moi de commit hoac da commit truoc do.
)

for /f "delims=" %%b in ('git rev-parse --abbrev-ref HEAD') do set "CUR_BRANCH=%%b"
git ls-remote --exit-code --heads origin !CUR_BRANCH! >nul 2>&1
if not errorlevel 1 (
    echo Dang dong bo nhanh !CUR_BRANCH! tu GitHub truoc khi day...
    git pull --rebase origin !CUR_BRANCH!
) else (
    echo Nhanh !CUR_BRANCH! chua ton tai tren GitHub, dang day lan dau...
)

git push -u origin !CUR_BRANCH!

if errorlevel 1 (
    echo.
    echo [LOI] Day len GitHub that bai. Kiem tra dang nhap GitHub hoac xung dot nhanh.
) else (
    echo.
    echo [THANH CONG] Da day ma nguon len GitHub an toan!
)

echo.
pause
