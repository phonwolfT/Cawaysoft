@echo off
setlocal
title CawaySoft - Control de Calidad Textil
cd /d "%~dp0\.."
set KMP_DUPLICATE_LIB_OK=TRUE
set PYTHONDONTWRITEBYTECODE=1
if exist "C:\Users\ronil\.virtualenvs\cawaysoft-eyLYA3xY\Scripts\python.exe" (
    "C:\Users\ronil\.virtualenvs\cawaysoft-eyLYA3xY\Scripts\python.exe" -m front.app
) else (
    python -m front.app
)
if %errorlevel% neq 0 pause
