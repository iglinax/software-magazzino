@echo off
rem ---------------------------------------------------------------------------
rem Apre la porta 8443 nel firewall di Windows.
rem
rem Senza questo il telefono non raggiunge il server anche se tutto il resto
rem funziona: il firewall blocca le connessioni in ingresso.
rem
rem Fai doppio clic. Si aprira' una richiesta di permessi: scegli "Si".
rem ---------------------------------------------------------------------------
setlocal

net session >nul 2>&1
if %errorlevel% equ 0 goto :esegui

rem Non ha i permessi: si rilancia come amministratore
echo.
echo  Servono i permessi di amministratore. Si aprira' una richiesta:
echo  scegli "Si" quando Windows te lo chiede.
echo.
powershell -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
exit /b

:esegui
echo.
echo  Apertura della porta 8443 sul profilo privato...

netsh advfirewall firewall delete rule name="Gestione Magazzino" >nul 2>&1
netsh advfirewall firewall add rule name="Gestione Magazzino" dir=in action=allow protocol=TCP localport=8443 profile=private

if errorlevel 1 goto :errore

echo.
echo  OK - regola creata.
echo.
echo  Per toglierla in futuro:
echo    netsh advfirewall firewall delete rule name="Gestione Magazzino"
echo.
pause
exit /b 0

:errore
echo.
echo  NON RIUSCITO. Apri il Prompt dei comandi come Amministratore e digita:
echo.
echo    netsh advfirewall firewall add rule name="Gestione Magazzino" dir=in action=allow protocol=TCP localport=8443 profile=private
echo.
pause
exit /b 1