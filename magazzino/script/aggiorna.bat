@echo off
rem ---------------------------------------------------------------------------
rem SUPERATO: rimanda all'aggiornamento da pacchetto locale.
rem Lancia aggiorna_magazzino.bat dalla radice del pacchetto estratto.
rem Questo nome resta solo per abitudini e operazioni pianificate esistenti.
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
