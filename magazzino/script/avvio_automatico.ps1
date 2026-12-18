<#
.SYNOPSIS
  Configura l'avvio automatico del server all'accensione del PC, senza finestra.

.DESCRIPTION
  Registra (o sostituisce) l'attivita' pianificata "Gestione Magazzino":
  parte all'avvio di Windows, gira come SYSTEM anche senza login, e lancia
  pythonw.exe (nessuna console nera) con cartella di lavoro l'installazione.

  Chiamato da installa_pacchetto.ps1 e aggiorna_pacchetto.ps1; si puo'
  rilanciare a mano come amministratore (oppure con avvio_automatico.bat)
  per riparare l'avvio automatico di un'installazione esistente.

.PARAMETER Destinazione
  Cartella dell'installazione. Predefinita: C:\SoftwareMagazzino\magazzino
  (oppure $env:MAGAZZINO_ROOT\magazzino se impostata).

.EXAMPLE
  .\script\avvio_automatico.ps1
#>
[CmdletBinding()]
param(
  [string]$Destinazione
)

$ErrorActionPreference = 'Stop'

if (-not $Destinazione) {
  if ($env:MAGAZZINO_ROOT) { $Destinazione = Join-Path $env:MAGAZZINO_ROOT 'magazzino' }
  else { $Destinazione = 'C:\SoftwareMagazzino\magazzino' }
}
$Destinazione = [IO.Path]::GetFullPath($Destinazione)

function Test-Admin {
  $identita = [Security.Principal.WindowsIdentity]::GetCurrent()
  $principale = New-Object Security.Principal.WindowsPrincipal($identita)
  return $principale.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

if (-not (Test-Admin)) {
  Write-Host ''
  Write-Host 'Servono i privilegi di amministratore: lancia avvio_automatico.bat e scegli "Si".' -ForegroundColor Red
  exit 1
}

$pythonw = Join-Path $Destinazione '.venv\Scripts\pythonw.exe'
if (-not (Test-Path -LiteralPath $pythonw -PathType Leaf)) {
  Write-Host ''
  Write-Host "pythonw.exe non trovato in: $pythonw" -ForegroundColor Red
  Write-Host 'L''ambiente .venv non e'' completo: reinstalla o aggiorna il programma.' -ForegroundColor Red
  exit 1
}

$ErrorActionPreference = 'Stop'
try {
  $azione = New-ScheduledTaskAction `
    -Execute $pythonw `
    -Argument '-m app.server' `
    -WorkingDirectory $Destinazione

  $trigger = New-ScheduledTaskTrigger -AtStartup

  $impostazioni = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Seconds 0) `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew

  $identita = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest

  Register-ScheduledTask `
    -TaskName 'Gestione Magazzino' `
    -Action $azione `
    -Trigger $trigger `
    -Settings $impostazioni `
    -Principal $identita `
    -Force | Out-Null
} catch {
  Write-Host ''
  Write-Host "Avvio automatico NON configurato: $($_.Exception.Message)" -ForegroundColor Red
  Write-Host 'Riprova da PowerShell come amministratore con script\avvio_automatico.ps1.' -ForegroundColor Yellow
  exit 1
}

Write-Host '  Avvio automatico all''accensione configurato: pythonw.exe, utente SYSTEM, senza finestra.' -ForegroundColor Green
exit 0
