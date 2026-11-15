<#
.SYNOPSIS
  Aggiorna il software alla versione piu' recente pubblicata su GitHub.

.DESCRIPTION
  Da usare sul PC server (quello aziendale) quando arriva una nuova versione
  del programma. Lo script, in ordine:

    1. controlla che tutto sia al posto (git, ambiente Python, configurazione);
    2. ferma il server, se sta girando;
    3. fa una copia di sicurezza del database;
    4. scarica la nuova versione (git pull);
    5. reinstalla le dipendenze Python;
    6. allinea lo schema del database al codice nuovo (colonne nuove);
    7. esegue i test automatici;
    8. riavvia il server.

  I dati del magazzino NON vengono toccati: il database sta in dati\, che
  non e' dentro il controllo versione. La copia di sicurezza resta in
  backup\ nel caso qualcosa vada storto.

.PARAMETRO SenzaTest
  Salta i test automatici (veloce, ma meno sicuro).

.PARAMETRO SenzaRiavvio
  Non riavvia il server alla fine.

.EXAMPLE
  .\script\aggiorna.ps1

.EXAMPLE
  .\script\aggiorna.ps1 -SenzaTest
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
$server = Join-Path $root 'script\avvia_server.bat'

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

function Get-ServerInEsecuzione {
  Get-CimInstance Win32_Process -Filter "Name = 'python.exe' OR Name = 'pythonw.exe'" |
    Where-Object { $_.CommandLine -like '*app.server*' }
}

function Invoke-Nativo {
  <#
    Esegue un programma esterno.

    Restituisce il codice di uscita, oppure il testo prodotto se si usa
    -RestituisciOutput.

    I programmi esterni scrivono su stderr anche quando funzionano (per
    esempio pip avvisa che si tratta di un'installazione modificabile).
    Con ErrorActionPreference = 'Stop' quelle righe interromperebbero lo
    script; qui la preferenza viene portata temporaneamente a 'Continue',
    che lascia passare i messaggi senza fermare nulla, e l'errore viene
    unito all'uscita con 2>&1. L'unico giudizio sull'esito resta il
    codice di uscita del programma.
  #>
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

# --- 1. controlli preliminari ----------------------------------------------

Write-Host ''
Write-Host 'AGGIORNAMENTO GESTIONE MAGAZZINO' -ForegroundColor White
Write-Host '=============================' -ForegroundColor White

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
  Write-Host 'Il PC server deve essere una copia del repository GitHub.'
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

# --- 8. riavvio del server --------------------------------------------------

if (-not $SenzaRiavvio) {
  Write-Passo 'Riavvio del server'
  Start-Process -FilePath $server -WorkingDirectory $root
  Start-Sleep -Seconds 3
  Write-Ok 'Server riavviato.'
}

Write-Host ''
Write-Host 'AGGIORNAMENTO COMPLETATO' -ForegroundColor Green
Write-Host '=========================' -ForegroundColor Green
Write-Host ''
Write-Host 'Se il server e'' stato riavviato, apri:'
Write-Host '    https://localhost:8443/diagnostica'
Write-Host ''

exit 0
