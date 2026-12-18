@echo off
rem ---------------------------------------------------------------------------
rem Configura (o ripara) l'avvio automatico del server all'accensione del PC,
rem senza finestra. Si puo' rilanciare quando serve.
rem ---------------------------------------------------------------------------
setlocal

net session >nul 2>&1
if %errorlevel% equ 0 goto :esegui

echo.
echo  Servono i permessi di amministratore. Si aprira' una richiesta:
echo  scegli "Si" quando Windows te lo chiede.
echo.
powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
exit /b

:esegui
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0avvio_automatico.ps1" %*
set "CODICE=%errorlevel%"

echo.
if not "%CODICE%"=="0" (
  echo  AVVIO AUTOMATICO NON CONFIGURATO. Leggi il messaggio qui sopra.
) else (
  echo  Fatto. Da adesso il server parte da solo all'accensione del computer.
)
echo.
pause
exit /b %CODICE%
