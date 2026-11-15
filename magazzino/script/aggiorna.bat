@echo off
rem ---------------------------------------------------------------------------
rem Aggiorna il software alla versione piu' recente da GitHub.
rem Da usare sul PC server. Doppio clic, oppure:
rem     script\aggiorna.bat
rem ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0.."

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0aggiorna.ps1" %*
set codice=%errorlevel%

echo.
if "%codice%"=="0" (
  echo  AGGIORNAMENTO COMPLETATO.
) else (
  echo  AGGIORNAMENTO NON COMPLETATO. Leggi i messaggi qui sopra.
)
echo.
pause
exit /b %codice%
