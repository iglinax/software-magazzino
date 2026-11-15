@echo off
rem ---------------------------------------------------------------------------
rem Copia di sicurezza del database in backup\magazzino-<data>.db
rem ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0.."

powershell -ExecutionPolicy Bypass -File "%~dp0backup.ps1" %*

echo.
pause