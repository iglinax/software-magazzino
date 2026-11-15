@echo off
rem ---------------------------------------------------------------------------
rem Genera i certificati HTTPS necessari alla fotocamera del telefono.
rem Eseguilo UNA volta sul PC server, come Amministratore.
rem ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0.."

powershell -ExecutionPolicy Bypass -File "%~dp0prepara_certificati.ps1" %*

echo.
pause