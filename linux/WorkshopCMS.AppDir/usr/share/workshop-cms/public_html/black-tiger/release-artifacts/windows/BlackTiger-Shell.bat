@echo off
setlocal
title BLACK TIGER v4.0.0
set "WIN_DIR=%~dp0"
for %%I in ("%WIN_DIR%..\..") do set "ROOT_DIR=%%~fI"

if exist "%WIN_DIR%BLACK-TIGER.exe" (
    start "" "%WIN_DIR%BLACK-TIGER.exe"
    exit /b 0
)
if exist "%ROOT_DIR%\BLACK-TIGER.exe" (
    start "" "%ROOT_DIR%\BLACK-TIGER.exe"
    exit /b 0
)
if exist "%ROOT_DIR%\python\python.exe" (
    "%ROOT_DIR%\python\python.exe" "%ROOT_DIR%\backend\desktop_launcher.py" %*
    exit /b %errorlevel%
)
powershell -ExecutionPolicy Bypass -File "%WIN_DIR%BlackTiger-Shell.ps1"
endlocal
