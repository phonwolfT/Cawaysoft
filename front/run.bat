@echo off
setlocal
title CawaySoft - Control de Calidad Textil
cd /d "%~dp0\.."
set KMP_DUPLICATE_LIB_OK=TRUE
set PYTHONDONTWRITEBYTECODE=1

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m front.app
) else if exist "front\.venv\Scripts\python.exe" (
    "front\.venv\Scripts\python.exe" -m front.app
) else if exist "%USERPROFILE%\.virtualenvs\cawaysoft-eyLYA3xY\Scripts\python.exe" (
    "%USERPROFILE%\.virtualenvs\cawaysoft-eyLYA3xY\Scripts\python.exe" -m front.app
) else (
    python -m front.app
)
if %errorlevel% neq 0 pause
