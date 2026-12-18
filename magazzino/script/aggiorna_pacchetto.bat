@echo off
rem ---------------------------------------------------------------------------
rem Aggiorna il software al pacchetto estratto in questa cartella.
rem Doppio clic dalla radice del pacchetto (aggiorna_magazzino.bat),
rem oppure da qui: script\aggiorna_pacchetto.bat
rem ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0.."

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0aggiorna_pacchetto.ps1" %*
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
