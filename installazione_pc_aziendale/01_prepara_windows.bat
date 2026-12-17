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
echo  FASE 1 - Preparazione di Windows 11
echo ============================================================
echo.

echo Imposto sospensione, ibernazione e spegnimento schermo: MAI.
powercfg /change standby-timeout-ac 0 >nul 2>&1
powercfg /change hibernate-timeout-ac 0 >nul 2>&1
powercfg /change monitor-timeout-ac 0 >nul 2>&1
if errorlevel 1 (
  echo ATTENZIONE: una o piu' impostazioni di alimentazione non sono state applicate.
) else (
  echo OK: alimentazione impostata.
)
echo.

echo Imposto il profilo di rete su PRIVATO...
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Get-NetConnectionProfile | Set-NetConnectionProfile -NetworkCategory Private -ErrorAction Stop; Write-Host 'OK: profilo di rete Privato.' } catch { Write-Host 'ATTENZIONE: profilo di rete non modificato. Impostalo a mano da Impostazioni - Rete e Internet.' }"
echo.

echo Indirizzi IP e MAC delle schede di rete attive:
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-NetAdapter | Where-Object { $_.Status -eq 'Up' } | ForEach-Object { $ip = (Get-NetIPAddress -InterfaceIndex $_.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue | Select-Object -First 1).IPAddress; Write-Host ('  ' + $_.Name + ': IP ' + $ip + '  MAC ' + $_.MacAddress) }"
echo.

echo ------------------------------------------------------------
echo  COSA FARE ORA (a mano):
echo   1. Annota IP e MAC del PC mostrati sopra.
echo   2. Nel router prenota quell'IP per quel MAC (DHCP statico).
echo      Se non puoi, fissa l'IP in Windows scegliendone uno FUORI
echo      dal range DHCP del router, con gateway e DNS corretti.
echo   3. Se in futuro cambi IP, rilancia la FASE 4.
echo ------------------------------------------------------------
echo.
echo FASE 1 completata. Prossimo: 02_installa_programmi.bat
echo.
pause
exit /b 0
