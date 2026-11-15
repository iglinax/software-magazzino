@echo off
rem ---------------------------------------------------------------------------
rem Ripristina il database da un backup.
rem  Elenco backup disponibili:   backup.bat elenco
rem  Ripristina un file:          backup.bat ripristina backup\magazzino-....db
rem ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0.."

set "AZIONE=%~1"
if "%AZIONE%"=="" set "AZIONE=elenco"

if /i "%AZIONE%"=="elenco" (
  powershell -ExecutionPolicy Bypass -File "%~dp0ripristina.ps1"
) else if /i "%AZIONE%"=="ripristina" (
  shift
  powershell -ExecutionPolicy Bypass -File "%~dp0ripristina.ps1" -File "%~1"
) else (
  echo Uso: backup.bat elenco  oppure  backup.bat ripristina "percorso\file.db"
)

echo.
pause