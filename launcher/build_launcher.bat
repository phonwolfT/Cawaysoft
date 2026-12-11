@echo off
setlocal
cd /d "%~dp0.."

set "CSC="
if exist "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe" (
    set "CSC=C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
) else if exist "C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe" (
    set "CSC=C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"
)

if not defined CSC (
    echo [ERROR] No se encontro el compilador .NET Framework csc.exe en Windows.
    pause
    exit /b 1
)

set "ICON_ARG="
if exist "front\assets\icons\logo.ico" (
    set "ICON_ARG=/win32icon:front\assets\icons\logo.ico"
)

echo Compilando CawaySoft.exe...
"%CSC%" /nologo /optimize+ /target:winexe /platform:anycpu %ICON_ARG% /out:CawaySoft.exe /reference:System.Windows.Forms.dll launcher\CawaySoftLauncher.cs
if %errorlevel% neq 0 (
    echo [ERROR] Fallo la compilacion de CawaySoft.exe
    pause
    exit /b 1
)

echo [OK] CawaySoft.exe generado correctamente en %CD%\CawaySoft.exe
exit /b 0
