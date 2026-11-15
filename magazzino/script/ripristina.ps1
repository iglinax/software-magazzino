<#
.SYNOPSIS
  Ripristina il database da un backup.

.DESCRIPTION
  Sostituisce il database corrente con quello scelto. Il file attuale viene
  rinominato con suffisso .prima-del-ripristino, cosi' si puo' tornare
  indietro se il ripristino era sbagliato.

  Il server deve essere fermo: lo script si occupa di fermarlo.

.EXAMPLE
  .\script\ripristina.ps1
  .\script\ripristina.ps1 -File backup\magazzino-2026-10-15_083000.db
#>
[CmdletBinding()]
param(
  [string]$File
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$db = Join-Path $root 'dati\magazzino.db'
$cartellaBackup = Join-Path $root 'backup'

if (-not $File) {
  Write-Host ''
  Write-Host '  Backup disponibili:' -ForegroundColor Cyan
  $elenco = @(Get-ChildItem $cartellaBackup -Filter 'magazzino-*.db' -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending)
  if ($elenco.Count -eq 0) {
    Write-Host '  nessuno.'
    exit 0
  }
  $elenco | Select-Object -First 20 | ForEach-Object {
    Write-Host ('    {0}   {1:N0} byte' -f $_.Name, $_.Length)
  }
  Write-Host ''
  Write-Host '  Indicare il file con: .\script\ripristina.ps1 -File <percorso>'
  exit 0
}

if (-not (Test-Path $File)) { throw "File di backup non trovato: $File" }

$server = Get-CimInstance Win32_Process -Filter "Name = 'python.exe' OR Name = 'pythonw.exe'" |
  Where-Object { $_.CommandLine -like '*app.server*' }
if ($server) {
  Write-Host 'Server in esecuzione: viene chiuso.' -ForegroundColor Yellow
  $server | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
  Start-Sleep -Seconds 2
}

if (Test-Path $db) {
  $salvataggio = "$db.prima-del-ripristino"
  Move-Item $db $salvataggio -Force
  Write-Host "Database attuale salvato in: $salvataggio" -ForegroundColor DarkGray
}

New-Item -ItemType Directory -Path (Split-Path $db) -Force | Out-Null
Copy-Item $File $db -Force

# rimuove i file WAL pendenti del vecchio database, che non piu' valgono
Get-ChildItem (Split-Path $db) -Filter 'magazzino.db-*' -ErrorAction SilentlyContinue |
  Remove-Item -Force

Write-Host ''
Write-Host '  RIPRISTINO COMPLETATO' -ForegroundColor Green
Write-Host "  Database: $db"
Write-Host '  Riavvia il server con script\avvia_server.bat'
Write-Host ''