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
echo  FASE 2 - Installazione di Git, Python 3.12 e mkcert
echo ============================================================
echo.

where winget >nul 2>&1
if errorlevel 1 (
  echo ERRORE: winget non trovato.
  echo Aggiorna Windows tramite Microsoft Store / App Installer e riprova.
  pause
  exit /b 1
)

echo Installo Git...
winget install --exact --id Git.Git --source winget --accept-package-agreements --accept-source-agreements
echo.
echo Installo Python 3.12...
winget install --exact --id Python.Python.3.12 --source winget --accept-package-agreements --accept-source-agreements
echo.
echo Installo mkcert...
winget install --exact --id FiloSottile.mkcert --source winget --accept-package-agreements --accept-source-agreements
echo.

rem Ricarica il PATH aggiornato dal registro, cosi i comandi appena
rem installati sono visibili anche in questa finestra.
for /f "usebackq delims=" %%A in (`powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('Path','Machine')"`) do set "PATH_SYS=%%A"
for /f "usebackq delims=" %%A in (`powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('Path','User')"`) do set "PATH_USR=%%A"
set "PATH=%PATH_SYS%;%PATH_USR%;%PATH%"

echo Verifica dei programmi installati:
set "MANCA=0"
where git >nul 2>&1
if errorlevel 1 (
  echo   Git: NON TROVATO
  set "MANCA=1"
) else (
  git --version
)
where mkcert >nul 2>&1
if errorlevel 1 (
  echo   mkcert: NON TROVATO
  set "MANCA=1"
) else (
  mkcert -version
)
set "PY="
python --version >nul 2>&1
if not errorlevel 1 set "PY=python"
if not defined PY (
  py -3.12 --version >nul 2>&1
  if not errorlevel 1 set "PY=py -3.12"
)
if not defined PY (
  echo   Python: NON TROVATO
  set "MANCA=1"
) else (
  %PY% --version
)

echo.
if "%MANCA%"=="1" (
  echo ATTENZIONE: manca qualche programma.
  echo Riavvia il PC e rilancia questo script.
  echo Se il problema resta, installa a mano i programmi mancanti.
  pause
  exit /b 1
)

echo OK: Git, Python e mkcert sono pronti.
echo.
echo FASE 2 completata. Prossimo: 03_installa_magazzino.bat
echo.
pause
exit /b 0
