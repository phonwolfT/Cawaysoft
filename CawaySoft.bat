@echo off
setlocal EnableDelayedExpansion
title CawaySoft - Sistema Robotico de Control de Calidad
cd /d "%~dp0"

set KMP_DUPLICATE_LIB_OK=TRUE
set CUDA_MODULE_LOADING=LAZY
set PYTHONDONTWRITEBYTECODE=1

set "PY_EXE="

if exist ".venv\Scripts\python.exe" (
    set "PY_EXE=%~dp0.venv\Scripts\python.exe"
) else if exist "front\.venv\Scripts\python.exe" (
    set "PY_EXE=%~dp0front\.venv\Scripts\python.exe"
) else (
    for /d %%D in ("%USERPROFILE%\.virtualenvs\cawaysoft-*") do (
        if exist "%%~fD\Scripts\python.exe" (
            set "PY_EXE=%%~fD\Scripts\python.exe"
        )
    )
)

if not defined PY_EXE (
    where python >nul 2>&1
    if !errorlevel! equ 0 (
        set "PY_EXE=python"
    )
)

if not defined PY_EXE (
    echo [ERROR] No se encontro Python ni un entorno virtual en este equipo.
    echo Verifica que Python 3.11 o la carpeta .venv esten instalados.
    pause
    exit /b 1
)

echo Iniciando CawaySoft con: "%PY_EXE%"
"%PY_EXE%" -m front.app %*
set "EXIT_CODE=%errorlevel%"
if %EXIT_CODE% neq 0 (
    echo.
    echo [ERROR] CawaySoft finalizo con codigo %EXIT_CODE%.
    echo Revisa el registro en: %~dp0front\output\logs\cawaysoft.log
    pause
)
exit /b %EXIT_CODE%
