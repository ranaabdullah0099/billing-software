@echo off
REM ========================================================
REM  Billing Software - Build Script (PyInstaller)
REM  Creates a single .exe in:  dist\BillingSoftware.exe
REM ========================================================

title Billing Software - Build

echo.
echo ==========================================================
echo   BILLING SOFTWARE - BUILD SCRIPT
echo ==========================================================
echo.

REM ---- Step 1: Check Python ----
echo [1/5] Python check...
python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo [ERROR] Python nahi mila!
    echo Install Python 3.10+ from https://python.org
    echo Make sure "Add Python to PATH" checkbox tick karein.
    echo.
    pause
    exit /b 1
)
for /f "tokens=*" %%i in ('python --version') do echo       %%i found

REM ---- Step 2: Install requirements ----
echo.
echo [2/5] Installing requirements...
python -m pip install --upgrade pip --quiet
python -m pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo.
    echo [ERROR] Requirements install nahi hui!
    echo Check internet connection ya requirements.txt.
    echo.
    pause
    exit /b 1
)
echo       Requirements installed

REM ---- Step 3: Clean previous builds ----
echo.
echo [3/5] Cleaning previous build...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
echo       Cleaned

REM ---- Step 4: Build EXE ----
echo.
echo [4/5] Building EXE (may take 1-3 minutes)...
echo       Please wait...
python -m PyInstaller --clean --noconfirm billing.spec
if errorlevel 1 (
    echo.
    echo [ERROR] Build failed! Upar error dekhein.
    echo.
    pause
    exit /b 1
)

REM ---- Step 5: Copy letterhead + verify ----
echo.
echo [5/5] Finalizing...
if exist "letterhead" (
    if not exist "dist\letterhead" mkdir "dist\letterhead"
    xcopy "letterhead\*" "dist\letterhead\" /Y /Q >nul 2>&1
)
echo       Done

REM ---- Success Message ----
echo.
echo ==========================================================
echo   BUILD SUCCESSFUL!
echo ==========================================================
echo.
echo   EXE Location:  dist\BillingSoftware.exe
echo.
echo   NOTE:  Dist folder ko copy karein (EXE + letterhead)
echo          Doosri machine pe le jaane ke liye.
echo.
echo ==========================================================
echo.

REM ---- Ask to open dist folder ----
set /p open="Open dist folder? (y/n): "
if /i "%open%"=="y" start "" "dist"

pause