<#
.SYNOPSIS
  Aggiorna da GitHub un'installazione che e' gia' una copia del repository.

.DESCRIPTION
  E' il metodo storico di aggiornamento (git pull), usato solo quando
  non si aggiorna da un pacchetto locale. Lo script, in ordine:

    1. controlla ambiente, repository e configurazione;
    2. ferma il server e fa una copia di sicurezza del database;
    3. scarica la nuova versione (git pull --ff-only);
    4. reinstalla le dipendenze Python;
    5. allinea lo schema del database;
    6. esegue i test automatici;
    7. configura/ripara l'avvio automatico all'accensione del PC,
       senza finestra (attivita' pianificata con pythonw.exe e SYSTEM);
    8. riavvia il server (senza finestra).

  Va lanciato da magazzino\script\aggiorna.ps1 (oppure aggiorna.bat).
  Chiede i privilegi di amministratore per fermare il server e creare
  l'attivita' pianificata.

.PARAMETRO SenzaTest
  Salta i test automatici (veloce, ma meno sicuro).

.PARAMETRO SenzaRiavvio
  Non riavvia il server alla fine.
#>
[CmdletBinding()]
param(
  [switch]$SenzaTest,
  [switch]$SenzaRiavvio
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot      # cartella magazzino\
$repo = Split-Path -Parent $root              # cartella del repository git
$venv = Join-Path $root '.venv\Scripts\python.exe'

function Write-Passo([string]$testo) {
  Write-Host ''
  Write-Host "==> $testo" -ForegroundColor Cyan
}

function Write-Problema([string]$testo) {
  Write-Host "  ATTENZIONE: $testo" -ForegroundColor Yellow
}

function Write-Ok([string]$testo) {
  Write-Host "  $testo" -ForegroundColor Green
}

function Test-Admin {
  $identita = [Security.Principal.WindowsIdentity]::GetCurrent()
  $principale = New-Object Security.Principal.WindowsPrincipal($identita)
  return $principale.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

if ((-not (Test-Admin)) -and (-not $env:MAGAZZINO_ELEVATO)) {
  Write-Host ''
  Write-Host 'Servono i privilegi di amministratore per fermare il server e configurare l''avvio automatico.'
  Write-Host 'Si aprira'' la richiesta di Windows: scegli "Si".'
  $argomenti = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $PSCommandPath)
  if ($SenzaTest) { $argomenti += '-SenzaTest' }
  if ($SenzaRiavvio) { $argomenti += '-SenzaRiavvio' }
  $env:MAGAZZINO_ELEVATO = '1'
  try {
    $processo = Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList $argomenti -Wait -PassThru
    exit $processo.ExitCode
  } catch {
    Write-Host "Elevazione annullata: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
  }
}

function Get-ServerInEsecuzione {
  Get-CimInstance Win32_Process -Filter "Name = 'python.exe' OR Name = 'pythonw.exe'" |
    Where-Object { $_.CommandLine -like '*app.server*' }
}

function Invoke-Nativo {
  param(
    [Parameter(Mandatory)] [string]$Programma,
    [string[]]$Argomenti = @(),
    [string]$Cartella,
    [switch]$NascondiOutput,
    [switch]$RestituisciOutput
  )

  $precedente = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try {
    if ($Cartella) { Push-Location $Cartella }
    $output = & $Programma @Argomenti 2>&1
    $codice = $LASTEXITCODE
  } finally {
    if ($Cartella) { Pop-Location }
    $ErrorActionPreference = $precedente
  }

  $righe = @()
  foreach ($riga in $output) {
    if ($riga -is [System.Management.Automation.ErrorRecord]) {
      $testo = $riga.Exception.Message
      if (-not $testo) { $testo = [string]$riga }
      $righe += $testo
    } else {
      $righe += [string]$riga
    }
  }

  if (-not $NascondiOutput) {
    foreach ($riga in $righe) {
      Write-Host "  $riga"
    }
  }

  $script:UltimoCodice = $codice

  if ($RestituisciOutput) {
    return (($righe | Where-Object { $_ -ne $null }) -join "`n").Trim()
  }
  return $codice
}

function Avvia-Server {
  if ($SenzaRiavvio) { return }
  Write-Passo 'Riavvio del server'
  $pythonw = Join-Path $root '.venv\Scripts\pythonw.exe'
  if (Test-Path -LiteralPath $pythonw -PathType Leaf) {
    Start-Process -FilePath $pythonw -ArgumentList @('-m', 'app.server') -WorkingDirectory $root -WindowStyle Hidden
    Start-Sleep -Seconds 3
    Write-Ok 'Server riavviato (senza finestra).'
  } else {
    Start-Process -FilePath (Join-Path $root 'script\avvia_server.bat') -WorkingDirectory $root
    Start-Sleep -Seconds 3
    Write-Ok 'Server riavviato.'
  }
}

# --- 1. controlli preliminari ----------------------------------------------

Write-Host ''
Write-Host 'AGGIORNAMENTO GESTIONE MAGAZZINO (da GitHub)' -ForegroundColor White
Write-Host '===============================================' -ForegroundColor White

Write-Passo 'Controllo dell''ambiente'

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
  Write-Host 'Git non e'' installato o non e'' nel PATH.' -ForegroundColor Red
  Write-Host 'Installa Git da https://git-scm.com e rilancia questo script.'
  exit 1
}
if (-not (Test-Path $venv)) {
  Write-Host 'Ambiente Python non trovato (manca la cartella .venv).' -ForegroundColor Red
  Write-Host 'Segui deploy\ISTRUZIONI_PC_AZIENDALE.md, sezione "Prima installazione".'
  exit 1
}
if (-not (Test-Path (Join-Path $root '.env'))) {
  Write-Problema 'Manca il file .env: non ci sono le impostazioni del tuo PC.'
  Write-Host '         Copialo da .env.example e riempi NOME_AZIENDA.'
}

$internoRepo = Invoke-Nativo -Programma 'git' -Argomenti @('-C', $repo, 'rev-parse', '--is-inside-work-tree') -NascondiOutput -RestituisciOutput
if ($internoRepo -ne 'true') {
  Write-Host 'Questa cartella non e'' un repository git.' -ForegroundColor Red
  Write-Host 'Per l''aggiornamento da pacchetto segui deploy\ISTRUZIONI_AGGIORNAMENTO.md.'
  exit 1
}
$remote = Invoke-Nativo -Programma 'git' -Argomenti @('-C', $repo, 'remote', 'get-url', 'origin') -NascondiOutput -RestituisciOutput
if (-not $remote) {
  Write-Host 'Nessun remote "origin" configurato.' -ForegroundColor Red
  Write-Host 'Il PC server deve essere una copia del repository GitHub.'
  exit 1
}

Write-Ok "Repository: $remote"

$versionePrima = Invoke-Nativo -Programma 'git' -Argomenti @('-C', $repo, 'rev-parse', '--short', 'HEAD') -NascondiOutput -RestituisciOutput
Write-Ok "Versione attuale: $versionePrima"

# --- 2. fermare il server ---------------------------------------------------

Write-Passo 'Arresto del server'

$processi = Get-ServerInEsecuzione
if ($processi) {
  $processi | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
  Start-Sleep -Seconds 2
  Write-Ok 'Server fermato.'
} else {
  Write-Ok 'Il server non era in esecuzione.'
}

# --- 3. copia di sicurezza del database ------------------------------------

Write-Passo 'Copia di sicurezza del database'

try {
  & (Join-Path $root 'script\backup.ps1')
} catch {
  Write-Problema 'La copia di sicurezza non e'' andata a buon fine.'
  Write-Host "         $($_.Exception.Message)"
}

# --- 4. scaricare la nuova versione ----------------------------------------

Write-Passo 'Scaricamento della nuova versione'

if ((Invoke-Nativo -Programma 'git' -Argomenti @('-C', $repo, 'fetch', 'origin') -NascondiOutput) -ne 0) {
  Write-Host 'Scaricamento fallito: controlla la connessione a internet.' -ForegroundColor Red
  Write-Host 'Il software attuale resta attivo e funzionante.'
  exit 1
}

$ramo = Invoke-Nativo -Programma 'git' -Argomenti @('-C', $repo, 'rev-parse', '--abbrev-ref', 'HEAD') -NascondiOutput -RestituisciOutput
$disponibile = Invoke-Nativo -Programma 'git' -Argomenti @('-C', $repo, 'rev-list', '--count', "HEAD..origin/$ramo") -NascondiOutput -RestituisciOutput
if ($disponibile -eq '0') {
  Write-Ok 'Gia'' aggiornato: nessuna versione nuova disponibile.'
} else {
  Write-Host "  $disponibile aggiornamento/i disponibili" -ForegroundColor Yellow
  $registro = Invoke-Nativo -Programma 'git' -Argomenti @('-C', $repo, 'log', '--oneline', "HEAD..origin/$ramo") -NascondiOutput -RestituisciOutput
  foreach ($riga in ($registro -split "`n")) {
    if ($riga.Trim()) { Write-Host "    $($riga.Trim())" -ForegroundColor DarkGray }
  }

  $esitoPull = Invoke-Nativo -Programma 'git' -Argomenti @('-C', $repo, 'pull', '--ff-only') -NascondiOutput -RestituisciOutput
  if ($script:UltimoCodice -ne 0) {
    Write-Host 'Aggiornamento non riuscito.' -ForegroundColor Red
    foreach ($riga in ($esitoPull -split "`n")) {
      if ($riga.Trim()) { Write-Host "  $($riga.Trim())" -ForegroundColor Red }
    }
    Write-Host 'Il software attuale resta attivo e funzionante.'
    Write-Host 'Se il messaggio parla di "modifiche locali", qualcuno ha cambiato'
    Write-Host 'un file a mano: ripristinalo con "git checkout -- ." e rilancia.'
    exit 1
  }
  $versioneDopo = Invoke-Nativo -Programma 'git' -Argomenti @('-C', $repo, 'rev-parse', '--short', 'HEAD') -NascondiOutput -RestituisciOutput
  Write-Ok "Nuova versione: $versioneDopo"
}

# --- 5. dipendenze Python ---------------------------------------------------

Write-Passo 'Reinstallazione delle dipendenze Python'

Invoke-Nativo -Programma $venv -Argomenti @('-m', 'pip', 'install', '--quiet', '--upgrade', 'pip') -NascondiOutput | Out-Null
if ((Invoke-Nativo -Programma $venv -Argomenti @('-m', 'pip', 'install', '--quiet', '-e', "$root[dev]") -NascondiOutput) -ne 0) {
  Write-Host 'Installazione delle dipendenze fallita.' -ForegroundColor Red
  Write-Host 'Il software attuale resta attivo.'
  exit 1
}
Write-Ok 'Dipendenze aggiornate.'

# --- 6. allineamento dello schema del database -----------------------------

Write-Passo 'Allineamento del database al codice nuovo'

if ((Invoke-Nativo -Programma $venv -Argomenti @((Join-Path $root 'script\migra_schema.py'))) -ne 0) {
  Write-Problema 'Ci sono punti da controllare a mano negli avvisi qui sopra.'
  Write-Host '         Il server verra'' avviato lo stesso: apri /diagnostica.'
}

# --- 7. test automatici -----------------------------------------------------

if (-not $SenzaTest) {
  Write-Passo 'Test automatici'
  if ((Invoke-Nativo -Programma $venv -Argomenti @('-m', 'pytest', '-q')) -ne 0) {
    Write-Host 'I test automatici NON sono passati.' -ForegroundColor Red
    Write-Host 'Il server NON viene riavviato: controlla cosa e'' successo prima.'
    Write-Host 'Per forzare l''avvio: .\script\aggiorna.ps1 -SenzaTest'
    exit 1
  }
  Write-Ok 'Test superati.'
}

# --- 8. avvio automatico all'accensione ------------------------------------

Write-Passo 'Avvio automatico all''accensione (senza finestra)'
$scriptAvvio = Join-Path $root 'script\avvio_automatico.ps1'
if (Test-Path -LiteralPath $scriptAvvio -PathType Leaf) {
  & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $scriptAvvio -Destinazione $root
  if ($LASTEXITCODE -eq 0) { Write-Ok 'Avvio automatico all''accensione configurato (senza finestra).' }
  else { Write-Problema 'avvio automatico non aggiornato: rilancia da amministratore script\avvio_automatico.bat.' }
} else {
  Write-Problema 'script\avvio_automatico.ps1 assente: avvio automatico non aggiornato.'
}

# --- 9. riavvio del server --------------------------------------------------

Avvia-Server

Write-Host ''
Write-Host 'AGGIORNAMENTO COMPLETATO' -ForegroundColor Green
Write-Host '=========================' -ForegroundColor Green
Write-Host ''
Write-Host 'Se il server e'' stato riavviato, apri:'
Write-Host '    https://localhost:8443/diagnostica'
Write-Host ''

exit 0
