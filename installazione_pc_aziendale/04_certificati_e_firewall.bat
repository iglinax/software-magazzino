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
echo  FASE 4 - Certificati HTTPS e porta del firewall
echo ============================================================
echo.

if not defined MAGAZZINO_ROOT set "MAGAZZINO_ROOT=C:\SoftwareMagazzino"
set "RADICE=%MAGAZZINO_ROOT%"
set "APP=%RADICE%\magazzino"

for /f "usebackq delims=" %%A in (`powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('Path','Machine')"`) do set "PATH_SYS=%%A"
for /f "usebackq delims=" %%A in (`powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('Path','User')"`) do set "PATH_USR=%%A"
set "PATH=%PATH_SYS%;%PATH_USR%;%PATH%"

if not exist "%APP%\script\prepara_certificati.ps1" (
  echo ERRORE: progetto non trovato in "%APP%". Esegui prima 03_installa_magazzino.bat.
  pause
  exit /b 1
)

where mkcert >nul 2>&1
if errorlevel 1 (
  echo ERRORE: mkcert non trovato. Esegui prima 02_installa_programmi.bat,
  echo poi riavvia il PC o riapri questa finestra.
  pause
  exit /b 1
)

echo Genero i certificati HTTPS per questo PC.
echo Se il PC ha piu' schede di rete puoi indicare l'IP giusto qui sotto.
set "IP_SCELTO="
set /p "IP_SCELTO=IP del PC (Invio per rilevarlo automaticamente): "
echo.

if defined IP_SCELTO (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%APP%\script\prepara_certificati.ps1" -IndirizzoIp %IP_SCELTO%
) else (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%APP%\script\prepara_certificati.ps1"
)
if errorlevel 1 (
  echo ERRORE: generazione dei certificati non riuscita. Leggi i messaggi sopra.
  pause
  exit /b 1
)

if not exist "%APP%\certificati\magazzino.pem" (
  echo ERRORE: file certificato non trovato.
  pause
  exit /b 1
)
if not exist "%APP%\certificati\magazzino-key.pem" (
  echo ERRORE: file chiave privata non trovato.
  pause
  exit /b 1
)
echo.
echo OK: certificati generati in "%APP%\certificati".
echo.

echo Apro la porta TCP 8443 nel firewall di Windows...
netsh advfirewall firewall delete rule name="Gestione Magazzino" >nul 2>&1
netsh advfirewall firewall add rule name="Gestione Magazzino" dir=in action=allow protocol=TCP localport=8443 profile=private,domain
if errorlevel 1 (
  echo ATTENZIONE: regola firewall non creata. Apri il Prompt come amministratore e digita:
  echo   netsh advfirewall firewall add rule name="Gestione Magazzino" dir=in action=allow protocol=TCP localport=8443 profile=private,domain
  pause
  exit /b 1
)
echo OK: porta 8443 aperta sui profili privato e dominio.
echo.

echo ------------------------------------------------------------
echo  PROSSIMI PASSI
echo   1. Copia sul telefono questo file:
echo        %APP%\certificati\rootCA.pem
echo      e installalo come certificato CA.
echo      Non copiare magazzino.pem ne' magazzino-key.pem.
echo   2. Avvia il server con:
echo        %APP%\script\avvia_server.bat
echo   3. Dal telefono apri https://IP-DEL-PC:8443
echo      e controlla la pagina /diagnostica.
echo   4. Imposta subito la password di /diagnostica.
echo ------------------------------------------------------------
echo.
echo FASE 4 completata.
echo.
pause
exit /b 0
