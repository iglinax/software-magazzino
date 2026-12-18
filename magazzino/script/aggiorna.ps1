<#
.SYNOPSIS
  SUPERATO: rimanda all'aggiornamento da pacchetto locale.

.DESCRIPTION
  Questo script esiste solo perche' abitudini e operazioni pianificate
  esistenti puntano ancora a "aggiorna.bat". L'aggiornamento vero sta
  in aggiorna_pacchetto.ps1 e va lanciato dalla cartella del pacchetto
  estratto (aggiorna_magazzino.bat alla radice del pacchetto):

    1. estrai lo zip nuovo (chiavetta o cartella di rete);
    2. doppio clic su aggiorna_magazzino.bat;
    3. lo script verifica, fa backup, sostituisce il codice,
       aggiorna dipendenze e database, testa e riavvia.
       Se qualcosa fallisce, ripristina la versione precedente.

  Vecchio metodo (scaricare il codice dalla rete a ogni aggiornamento):
  non piu' usato sul PC aziendale. Vedi
  deploy\ISTRUZIONI_AGGIORNAMENTO.md.

.PARAMETRO SenzaTest
  Salta i test automatici (passato ad aggiorna_pacchetto.ps1).

.PARAMETRO SenzaRiavvio
  Non riavvia il server (passato ad aggiorna_pacchetto.ps1).

.PARAMETRO Forza
  Applica il pacchetto anche a versione uguale (passato ad
  aggiorna_pacchetto.ps1).
#>
[CmdletBinding()]
param(
  [switch]$SenzaTest,
  [switch]$SenzaRiavvio,
  [switch]$Forza
)

$ErrorActionPreference = 'Continue'

Write-Host ''
Write-Host 'Questo nome e'' superato: uso l''aggiornamento da pacchetto locale.' -ForegroundColor Yellow
Write-Host 'Va lanciato dalla cartella del pacchetto estratto (aggiorna_magazzino.bat).'
Write-Host ''

$radicePacchetto = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
if (Test-Path -LiteralPath (Join-Path $radicePacchetto 'manifest.json')) {
  $target = Join-Path $PSScriptRoot 'aggiorna_pacchetto.ps1'
  $argomenti = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $target)
  if ($SenzaTest) { $argomenti += '-SenzaTest' }
  if ($SenzaRiavvio) { $argomenti += '-SenzaRiavvio' }
  if ($Forza) { $argomenti += '-Forza' }

  & powershell.exe @argomenti
  exit $LASTEXITCODE
}

# Installazione storica: copia del repository GitHub (cartella .git).
# L'aggiornamento da GitHub configura anche l'avvio automatico all'accensione.
$radiceApp = Split-Path -Parent $PSScriptRoot
$radiceRepo = Split-Path -Parent $radiceApp
$legacy = Join-Path $radiceRepo 'installazione_pc_aziendale\aggiorna_da_github.ps1'
if (Test-Path -LiteralPath $legacy -PathType Leaf) {
  Write-Host ''
  Write-Host 'Metodo GitHub: eseguo l''aggiornamento dal repository.' -ForegroundColor Yellow
  $argomenti = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $legacy)
  if ($SenzaTest) { $argomenti += '-SenzaTest' }
  if ($SenzaRiavvio) { $argomenti += '-SenzaRiavvio' }
  & powershell.exe @argomenti
  exit $LASTEXITCODE
}

Write-Host 'Questo script e'' nell''installazione, non in un pacchetto: non c''e'' niente da aggiornare qui.' -ForegroundColor Yellow
Write-Host 'Estrai lo zip del nuovo pacchetto e lancia aggiorna_magazzino.bat dalla sua radice,'
Write-Host 'oppure per un''installazione GitHub clona il repository completo (con installazione_pc_aziendale\).'
Write-Host 'Istruzioni: deploy\ISTRUZIONI_AGGIORNAMENTO.md'
Write-Host ''
exit 1
