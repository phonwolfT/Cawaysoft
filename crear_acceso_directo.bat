@echo off
setlocal
title CawaySoft - Crear acceso directo
cd /d "%~dp0"

set "ROOT_DIR=%~dp0"
if "%ROOT_DIR:~-1%"=="\" set "ROOT_DIR=%ROOT_DIR:~0,-1%"

set "TARGET=%ROOT_DIR%\CawaySoft.exe"
if not exist "%TARGET%" (
    set "TARGET=%ROOT_DIR%\CawaySoft.bat"
)

set "ICON=%ROOT_DIR%\front\assets\icons\logo.ico"
set "CUSTOM_DEST="
if /i "%~1"=="--dest" set "CUSTOM_DEST=%~2"

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$root = $env:ROOT_DIR; " ^
  "$target = $env:TARGET; " ^
  "$icon = $env:ICON; " ^
  "$custom = $env:CUSTOM_DEST; " ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$dests = @(); " ^
  "if ($custom) { $dests += $custom } else { " ^
  "  $dests += [Environment]::GetFolderPath('Desktop'); " ^
  "  $dests += [Environment]::GetFolderPath('Programs'); " ^
  "} " ^
  "foreach ($d in $dests) { " ^
  "  if (-not $d) { continue }; " ^
  "  if (-not (Test-Path $d)) { New-Item -ItemType Directory -Path $d -Force | Out-Null }; " ^
  "  $lnkPath = Join-Path $d 'CawaySoft.lnk'; " ^
  "  $sc = $ws.CreateShortcut($lnkPath); " ^
  "  $sc.TargetPath = $target; " ^
  "  $sc.WorkingDirectory = $root; " ^
  "  $sc.Description = 'Sistema Robotico de Control de Calidad - CawaySoft'; " ^
  "  if (Test-Path $icon) { $sc.IconLocation = $icon + ',0' }; " ^
  "  $sc.Save(); " ^
  "  Write-Host '[OK] Acceso directo creado en:' $lnkPath; " ^
  "}"

if %errorlevel% neq 0 (
    echo [ERROR] No se pudo crear el acceso directo.
    if not defined CUSTOM_DEST pause
    exit /b 1
)

if not defined CUSTOM_DEST (
    echo.
    echo Listo. Ya puedes abrir CawaySoft desde el Escritorio o el Menu Inicio.
    echo Tambien puedes hacer clic derecho en el icono y elegir "Anclar a la barra de tareas".
    pause
)
exit /b 0
