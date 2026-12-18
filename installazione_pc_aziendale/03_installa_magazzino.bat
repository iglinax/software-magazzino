@echo off
setlocal EnableExtensions
cd /d "%~dp0"

net session >nul 2>&1
if not "%errorlevel%"=="0" (
  echo.
  echo  Servono i privilegi di amministratore. Si aprira' una richiesta:
  echo  scegli "Si".
  echo.
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)

echo ============================================================
echo  FASE 3 - Scarico e installazione del gestionale
echo ============================================================
echo.

if not defined MAGAZZINO_ROOT set "MAGAZZINO_ROOT=C:\SoftwareMagazzino"
set "RADICE=%MAGAZZINO_ROOT%"
set "APP=%RADICE%\magazzino"

for /f "usebackq delims=" %%A in (`powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('Path','Machine')"`) do set "PATH_SYS=%%A"
for /f "usebackq delims=" %%A in (`powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('Path','User')"`) do set "PATH_USR=%%A"
set "PATH=%PATH_SYS%;%PATH_USR%;%PATH%"

where git >nul 2>&1
if errorlevel 1 (
  echo ERRORE: git non trovato. Esegui prima 02_installa_programmi.bat.
  pause
  exit /b 1
)

set "PY="
python --version >nul 2>&1
if not errorlevel 1 set "PY=python"
if not defined PY (
  py -3.12 --version >nul 2>&1
  if not errorlevel 1 set "PY=py -3.12"
)
if not defined PY (
  py -3 --version >nul 2>&1
  if not errorlevel 1 set "PY=py -3"
)
if not defined PY (
  echo ERRORE: Python non trovato. Esegui prima 02_installa_programmi.bat.
  pause
  exit /b 1
)
echo Python: %PY%
echo.

if exist "%RADICE%\.git" goto :repo_pronto

if exist "%RADICE%" (
  dir /b "%RADICE%" 2>nul | findstr /r "." >nul
  if not errorlevel 1 (
    echo ERRORE: la cartella "%RADICE%" esiste ma non e' una copia del repository.
    echo Spostala, rinominala o svuotala e rilancia questo script.
    pause
    exit /b 1
  )
)

echo Scarico il software da GitHub in "%RADICE%"...
git clone https://github.com/iglinax/software-magazzino.git "%RADICE%"
if errorlevel 1 (
  echo ERRORE: clone da GitHub non riuscito. Controlla la connessione a internet.
  pause
  exit /b 1
)

:repo_pronto
if not exist "%APP%\pyproject.toml" (
  echo ERRORE: cartella del progetto non valida: "%APP%".
  pause
  exit /b 1
)
echo Software presente in "%RADICE%".
echo.

cd /d "%APP%"

if not exist ".venv\Scripts\python.exe" (
  echo Creo l'ambiente Python...
  %PY% -m venv .venv
  if errorlevel 1 (
    echo ERRORE: creazione ambiente Python non riuscita.
    pause
    exit /b 1
  )
)

echo Aggiorno pip...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 (
  echo ERRORE: aggiornamento pip non riuscito.
  pause
  exit /b 1
)

echo Installo le dipendenze del progetto...
".venv\Scripts\python.exe" -m pip install -e .
if errorlevel 1 (
  echo ERRORE: installazione dipendenze non riuscita.
  pause
  exit /b 1
)
echo.

if exist ".env" goto :env_pronto

copy ".env.example" ".env" >nul
echo Creato il file .env.
set "AZIENDA="
set /p "AZIENDA=Nome azienda per le stampe (Invio per lasciare vuoto): "
if not defined AZIENDA goto :env_pronto
powershell -NoProfile -ExecutionPolicy Bypass -Command "$p = Join-Path $env:APP '.env'; $c = [IO.File]::ReadAllText($p); $c = [regex]::Replace($c, '(?m)^NOME_AZIENDA=[^\r\n]*', [System.Text.RegularExpressions.MatchEvaluator]{ param($m) 'NOME_AZIENDA=' + $env:AZIENDA }); [IO.File]::WriteAllText($p, $c, (New-Object System.Text.UTF8Encoding($false)))"
if errorlevel 1 (
  echo ATTENZIONE: non sono riuscito a scrivere NOME_AZIENDA nel file .env.
  echo Aprilo con Blocco Note e compilalo a mano.
)

:env_pronto
echo.
echo Configuro l'avvio automatico all'accensione del PC (senza finestra)...
if exist "%APP%\script\avvio_automatico.ps1" (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%APP%\script\avvio_automatico.ps1" -Destinazione "%APP%"
  if errorlevel 1 (
    echo ATTENZIONE: avvio automatico non configurato.
    echo Rilancia da amministratore: "%APP%\script\avvio_automatico.bat"
  ) else (
    echo OK: avvio automatico all'accensione configurato ^(attivita' Gestione Magazzino^).
  )
) else (
  echo ATTENZIONE: manca script\avvio_automatico.ps1: avvio automatico non configurato.
)
echo.
echo OK: installazione del software completata.
echo   Progetto: %APP%
echo   Database: verra' creato vuoto al primo avvio in %APP%\dati\magazzino.db
echo.
echo FASE 3 completata. Prossimo: 04_certificati_e_firewall.bat
echo.
pause
exit /b 0
