<#
.SYNOPSIS
  Copia di sicurezza del database.

.DESCRIPTION
  Il database e' un unico file .db: il backup e' una copia.
  Lo script chiude pero' il server durante l'operazione, altrimenti la copia
  potrebbe coincidere con una scrittura a meta'.

  I backup vecchi vengono conservati per N giorni e poi rimossi.

.EXAMPLE
  .\script\backup.ps1
  .\script\backup.ps1 -Giorni 60
#>
[CmdletBinding()]
param(
  [int]$Giorni = 30
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$db = Join-Path $root 'dati\magazzino.db'
$destinazione = Join-Path $root 'backup'

if (-not (Test-Path $db)) {
  Write-Host "Database non trovato: $db" -ForegroundColor Red
  Write-Host 'Nessun backup da fare: il server non e'' ancora stato avviato.'
  exit 0
}

New-Item -ItemType Directory -Path $destinazione -Force | Out-Null

# Ferma il server se sta girando, per non copiare un file incoerente.
$server = Get-CimInstance Win32_Process -Filter "Name = 'python.exe' OR Name = 'pythonw.exe'" |
  Where-Object { $_.CommandLine -like '*app.server*' }

if ($server) {
  Write-Host 'Server in esecuzione: viene chiuso per il backup.' -ForegroundColor Yellow
  $server | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
  Start-Sleep -Seconds 2
}

$adesso = Get-Date
$destinazioneFile = Join-Path $destinazione ("magazzino-{0}.db" -f $adesso.ToString('yyyy-MM-dd_HHmmss'))
Copy-Item $db $destinazioneFile -Force

$byte = (Get-Item $destinazioneFile).Length
Write-Host ''
Write-Host '  BACKUP COMPLETATO' -ForegroundColor Green
Write-Host "  $destinazioneFile"
Write-Host ('  {0:N0} byte' -f $byte)
Write-Host ''

# pulizia dei backup vecchi
Get-ChildItem $destinazione -Filter 'magazzino-*.db' |
  Where-Object { $_.LastWriteTime -lt $adesso.AddDays(-$Giorni) } |
  ForEach-Object {
    Remove-Item $_.FullName -Force
    Write-Host "  rimosso backup vecchio: $($_.Name)" -ForegroundColor DarkGray
  }

$rimasti = @(Get-ChildItem $destinazione -Filter 'magazzino-*.db').Count
Write-Host "  Backup conservati: $rimasti"
Write-Host ''