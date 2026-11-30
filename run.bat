@echo off
setlocal
title CawaySoft - Control de Calidad Textil
cd /d "%~dp0\.."
set KMP_DUPLICATE_LIB_OK=TRUE
set PYTHONDONTWRITEBYTECODE=1
pipenv run python -m cawaysoft.app
if %errorlevel% neq 0 pause
