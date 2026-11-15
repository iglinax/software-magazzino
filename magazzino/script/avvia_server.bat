@echo off
rem ---------------------------------------------------------------------------
rem Avvia il server Gestione Magazzino.
rem Usalo facendo doppio clic, oppure da un collegamento.
rem ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0.."

if not exist ".venv" (
  echo.
  echo  AMBIENTE NON TROVATO.
  echo  La cartella .venv non esiste. Vedi deploy\ISTRUZIONI_PC_AZIENDALE.md
  echo  sezione "Prima installazione".
  echo.
  pause
  exit /b 1
)

rem Se qualcuno risponde gia' sulla porta, il server e' gia' avviato: non si
rem avvia un secondo, altrimenti uvicorn esce subito e dal punto di vista
rem dell'utente sembra che il programma non parta.
powershell -NoProfile -Command ^
  "if (Test-NetConnection -ComputerName 127.0.0.1 -Port 8443 -InformationLevel Quiet -WarningAction SilentlyContinue) { exit 0 } else { exit 1 }" >nul 2>&1
if errorlevel 1 goto :avvia

echo.
echo  Il server e' GIA' AVVIATO.
echo.
echo  Apri il browser su:
echo     https://localhost:8443
echo  e dal telefono sull'indirizzo IP di questo PC.
echo.
echo  Se non risponde, riavvia il computer: puo' restare una finestra
echo  bloccata di una sessione precedente.
echo.
pause
exit /b 0

:avvia
".venv\Scripts\python.exe" -m app.server
echo.
echo  ATTENZIONE: il server si e' fermato.
echo  Se non l'hai fermato tu, guarda le righe poco sopra: quasi sempre
echo  la porta 8443 era gia' occupata.
echo.
pause
