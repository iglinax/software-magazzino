@echo off
rem ---------------------------------------------------------------------------
rem Prima installazione del Gestione Magazzino da pacchetto locale.
rem Doppio clic dalla radice del pacchetto estratto (installa_magazzino.bat),
rem oppure da qui: script\installa_pacchetto.bat
rem ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0.."

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0installa_pacchetto.ps1" %*
set codice=%errorlevel%

echo.
if "%codice%"=="0" (
  echo  INSTALLAZIONE COMPLETATA.
) else (
  echo  INSTALLAZIONE NON COMPLETATA. Leggi i messaggi qui sopra.
)
echo.
pause
exit /b %codice%
