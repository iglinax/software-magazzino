<#
.SYNOPSIS
  Aggiorna il software a un pacchetto locale, con backup e rollback.

.DESCRIPTION
  Da lanciare dalla cartella del pacchetto estratto (doppio clic su
  aggiorna_magazzino.bat alla radice del pacchetto). Non usa la rete
  nel percorso normale. In ordine:

    1. verifica integrita' del pacchetto (manifest.json);
    2. controlla la versione: si ferma se il pacchetto e' uguale o
       piu' vecchio di quanto gia' installato;
    3. ferma il server e fa una copia di sicurezza del database
       (script\backup.ps1 esistente, in backup\);
    4. salva uno snapshot del codice attuale (backup\codice-precedente-...);
    5. sostituisce SOLO codice e script: .env, dati\, certificati\,
       backup\ e .venv non vengono toccati;
    6. reinstalla le dipendenze dalle wheel del pacchetto;
    7. allinea lo schema del database (script\migra_schema.py);
    8. esegue i test automatici (smoke test);
    9. configura/ripara l'avvio automatico all'accensione del PC, senza
       finestra (attivita' pianificata con pythonw.exe);
    10. riavvia il server (senza finestra).

  Se un passaggio dopo la copia fallisce, lo script ripristina
  codice e database precedenti, riavvia la versione vecchia e
  mostra il motivo. Rilanciare lo stesso aggiornamento e' sicuro:
  si ferma subito perche' la versione e' gia' quella.

.PARAMETRO Destinazione
  Cartella del programma installato. Predefinita:
  C:\SoftwareMagazzino\magazzino (oppure $env:MAGAZZINO_ROOT\magazzino).

.PARAMETRO SenzaTest
  Salta i test automatici (meno sicuro: niente rollback automatico
  per codice che si avvia ma e' rotto).

.PARAMETRO SenzaRiavvio
  Non riavvia il server alla fine (in caso di errore il ripristino
  avviene comunque, ma il server resta fermo).

.PARAMETRO Forza
  Applica il pacchetto anche se la versione risulta uguale o piu'
  vecchia (riparazione di un'installazione dubbia).

.PARAMETRO NonInterattivo
  Nessuna richiesta di elevazione: per prove automatizzate.

.EXAMPLE
  .\aggiorna_magazzino.bat
.EXAMPLE
  .\script\aggiorna_pacchetto.ps1 -SenzaTest
#>
[CmdletBinding()]
param(
  [string]$Destinazione,
  [switch]$SenzaTest,
  [switch]$SenzaRiavvio,
  [switch]$Forza,
  [switch]$NonInterattivo
)

$ErrorActionPreference = 'Stop'

if (-not $Destinazione) {
  if ($env:MAGAZZINO_ROOT) { $Destinazione = Join-Path $env:MAGAZZINO_ROOT 'magazzino' }
  else { $Destinazione = 'C:\SoftwareMagazzino\magazzino' }
}
$Destinazione = [IO.Path]::GetFullPath($Destinazione)
$venvPython = Join-Path $Destinazione '.venv\Scripts\python.exe'

function Write-Passo([string]$testo) {
  Write-Host ''
  Write-Host "==> $testo" -ForegroundColor Cyan
}
function Write-Ok([string]$testo) { Write-Host "  $testo" -ForegroundColor Green }
function Write-Problema([string]$testo) { Write-Host "  ATTENZIONE: $testo" -ForegroundColor Yellow }

function Refresh-Path {
  $sys = [Environment]::GetEnvironmentVariable('Path', 'Machine')
  $usr = [Environment]::GetEnvironmentVariable('Path', 'User')
  $env:Path = "$sys;$usr;$env:Path"
}

function Test-Admin {
  $identita = [Security.Principal.WindowsIdentity]::GetCurrent()
  $principale = New-Object Security.Principal.WindowsPrincipal($identita)
  return $principale.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Invoke-Comando {
  param(
    [Parameter(Mandatory)] [string[]]$Comando,
    [switch]$NascondiOutput,
    [switch]$RestituisciOutput
  )
  $precedente = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try {
    if ($Comando.Count -gt 1) { $output = & $Comando[0] $Comando[1..($Comando.Count - 1)] 2>&1 }
    else { $output = & $Comando[0] 2>&1 }
    $codice = $LASTEXITCODE
  } finally { $ErrorActionPreference = $precedente }

  $righe = @()
  foreach ($riga in $output) {
    if ($riga -is [System.Management.Automation.ErrorRecord]) { $righe += $riga.Exception.Message }
    else { $righe += [string]$riga }
  }
  if (-not $NascondiOutput -and -not $RestituisciOutput) {
    foreach ($riga in $righe) { Write-Host "  $riga" }
  }
  $script:UltimoCodice = $codice
  if ($RestituisciOutput) { return (($righe | Where-Object { $_ }) -join "`n").Trim() }
  return $codice
}

function Get-ServerInEsecuzione {
  Get-CimInstance Win32_Process -Filter "Name = 'python.exe' OR Name = 'pythonw.exe'" |
    Where-Object { $_.CommandLine -like '*app.server*' }
}

function Ferma-Server {
  $processi = Get-ServerInEsecuzione
  if ($processi) {
    $processi | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
    Start-Sleep -Seconds 2
    Write-Ok 'Server fermato.'
  } else {
    Write-Ok 'Il server non era in esecuzione.'
  }
}

function Avvia-Server {
  if ($SenzaRiavvio) { return }
  $pythonw = Join-Path $Destinazione '.venv\Scripts\pythonw.exe'
  if (Test-Path -LiteralPath $pythonw -PathType Leaf) {
    Start-Process -FilePath $pythonw -ArgumentList @('-m', 'app.server') -WorkingDirectory $Destinazione -WindowStyle Hidden
    Start-Sleep -Seconds 3
    Write-Ok 'Server riavviato (senza finestra).'
  } else {
    Start-Process -FilePath (Join-Path $Destinazione 'script\avvia_server.bat') -WorkingDirectory $Destinazione
    Start-Sleep -Seconds 3
    Write-Ok 'Server riavviato.'
  }
}

$script:Snapshot = $null
$script:BackupDb = $null

function Ripristina-Precedente([string]$motivo) {
  Write-Host ''
  Write-Host "AGGIORNAMENTO FALLITO: $motivo" -ForegroundColor Red
  if ($script:Motore -and $script:Snapshot -and (Test-Path -LiteralPath $script:Snapshot -PathType Container)) {
    Write-Host 'Ripristino del codice precedente...'
    Invoke-Comando @($script:ValutaPython, '-B', $script:Motore, 'ripristina', $script:Snapshot, $Destinazione) | Out-Null
    if ($script:UltimoCodice -eq 0) { Write-Ok "Codice ripristinato dallo snapshot: $($script:Snapshot)" }
    else { Write-Problema 'ripristino automatico non riuscito: ricopia a mano dallo snapshot qui sopra.' }
  }
  if ($script:BackupDb -and (Test-Path -LiteralPath $script:BackupDb)) {
    $db = Join-Path $Destinazione 'dati\magazzino.db'
    Copy-Item -LiteralPath $script:BackupDb -Destination $db -Force
    # i file di contorno WAL vanno tolti: appartengono al database nuovo
    foreach ($suffisso in @('-wal', '-shm')) {
      if (Test-Path -LiteralPath ($db + $suffisso)) { Remove-Item -LiteralPath ($db + $suffisso) -Force }
    }
    Write-Ok "Database ripristinato dal backup: $($script:BackupDb)"
  }
  Avvia-Server
  Write-Host 'La versione precedente e'' di nuovo attiva. Leggi il motivo qui sopra e riprova.' -ForegroundColor Yellow
}

# --- elevazione --------------------------------------------------------------

if ((-not (Test-Admin)) -and (-not $NonInterattivo) -and (-not $env:MAGAZZINO_ELEVATO)) {
  Write-Host ''
  Write-Host 'Servono i privilegi di amministratore per fermare il server e scrivere in C:\.'
  Write-Host 'Si aprira'' la richiesta di Windows: scegli "Si".'
  $parms = @{}
  if ($Destinazione) { $parms['Destinazione'] = $Destinazione }
  foreach ($nome in @('SenzaTest', 'SenzaRiavvio', 'Forza', 'NonInterattivo')) {
    if ((Get-Variable -Name $nome).Value) { $parms[$nome] = $true }
  }
  $env:MAGAZZINO_ELEVATO = '1'
  try {
    Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList (@('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $PSCommandPath) + @($parms.GetEnumerator() | ForEach-Object { "-$($_.Key)"; if ($_.Value -ne $true) { $_.Value } }))
  } catch {
    Write-Host "Elevazione annullata: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
  }
  exit 0
}

Write-Host ''
Write-Host 'AGGIORNAMENTO GESTIONE MAGAZZINO (da pacchetto)' -ForegroundColor White
Write-Host '=================================================' -ForegroundColor White
Write-Host "  Installazione: $Destinazione"

if (-not (Test-Path -LiteralPath $Destinazione -PathType Container)) {
  Write-Host "Installazione non trovata in $Destinazione" -ForegroundColor Red
  Write-Host 'Per la prima installazione usa installa_magazzino.bat del pacchetto.'
  exit 1
}
if (-not (Test-Path -LiteralPath (Join-Path $Destinazione 'script\pacchetto.py'))) {
  Write-Problema 'questa installazione e'' precedente al pacchetto (niente script\pacchetto.py).'
  Write-Host 'Verra'' adottata: dati, .env e certificati restano, il codice viene sostituito.'
}

# Posizione del pacchetto: due livelli sopra script\ (disposizione del pacchetto)
$radicePacchetto = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
if (-not (Test-Path -LiteralPath (Join-Path $radicePacchetto 'manifest.json'))) {
  Write-Host ''
  Write-Host 'ERRORE: questo script non e'' dentro un pacchetto estratto.' -ForegroundColor Red
  Write-Host 'Estrai lo zip del nuovo pacchetto e lancia aggiorna_magazzino.bat dalla sua radice.'
  Write-Host "L'installazione in $Destinazione non e'' stata toccata."
  exit 1
}
$sorgente = Join-Path $radicePacchetto 'magazzino'
$script:Motore = Join-Path $sorgente 'script\pacchetto.py'

# --- 1. verifica integrita' ----------------------------------------------------

Write-Passo 'Verifica del pacchetto'
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $sorgente 'script\verifica_pacchetto.ps1') -CartellaPacchetto $radicePacchetto
if ($LASTEXITCODE -ne 0) {
  Write-Host 'Pacchetto non valido: aggiornamento interrotto, nessuna modifica fatta.' -ForegroundColor Red
  exit 1
}

# Python per il motore del pacchetto: prima quello dell'installazione.
Refresh-Path
if (Test-Path -LiteralPath $venvPython) {
  $script:ValutaPython = $venvPython
} else {
  $script:ValutaPython = $null
  foreach ($candidato in @('py', 'python')) {
    if (Get-Command $candidato -ErrorAction SilentlyContinue) { $script:ValutaPython = $candidato; break }
  }
  if (-not $script:ValutaPython) {
    Write-Host 'Nessun Python trovato ne'' nell''installazione ne'' nel sistema: impossibile aggiornare.' -ForegroundColor Red
    exit 1
  }
}

# --- 2. versione ----------------------------------------------------------------

Write-Passo 'Controllo versione'
$esitoVersione = Invoke-Comando @($script:ValutaPython, '-B', $script:Motore, 'controlla-versione', $radicePacchetto, $Destinazione) -RestituisciOutput
if ($script:UltimoCodice -ne 0 -and -not $Forza) {
  Write-Host "  $esitoVersione" -ForegroundColor Yellow
  Write-Host 'Nessuna modifica fatta. Per riprovare lo stesso pacchetto (riparazione) aggiungi -Forza.'
  exit 1
}
if ($script:UltimoCodice -ne 0) { Write-Problema "$esitoVersione (si procede perche'' -Forza e'' stato indicato)" }
else { Write-Ok $esitoVersione }

# --- 3. stop server e backup database --------------------------------------------

Write-Passo 'Arresto del server e copia di sicurezza'
Ferma-Server

$cartellaBackup = Join-Path $Destinazione 'backup'
$prima = @(Get-ChildItem -LiteralPath $cartellaBackup -Filter 'magazzino-*.db' -File -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName)
$scriptBackup = Join-Path $Destinazione 'script\backup.ps1'
if (Test-Path -LiteralPath $scriptBackup) {
  & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $scriptBackup
  if ($LASTEXITCODE -ne 0) { Write-Problema 'la copia di sicurezza ha dato un avviso (vedi sopra).' }
} else {
  Write-Problema 'script\backup.ps1 assente nell''installazione: copia a mano dati\magazzino.db prima di continuare.'
}
$dopo = @(Get-ChildItem -LiteralPath $cartellaBackup -Filter 'magazzino-*.db' -File -ErrorAction SilentlyContinue |
  Where-Object { $_.FullName -notin $prima } | Sort-Object LastWriteTime)
if ($dopo) {
  $script:BackupDb = $dopo[-1].FullName
  Write-Ok "Backup del database: $($script:BackupDb)"
} else {
  Write-Problema 'nessun backup creato (database assente? installazione mai avviata).'
}

# --- 4. copia del codice (con snapshot) ---------------------------------------------

Write-Passo 'Sostituzione del codice'
$comandoAggiorna = @($script:ValutaPython, '-B', $script:Motore, 'aggiorna', $radicePacchetto, $Destinazione)
if ($Forza) { $comandoAggiorna += '--forza' }
$esitoCopia = Invoke-Comando $comandoAggiorna -RestituisciOutput
if ($script:UltimoCodice -ne 0) {
  Write-Host "  $esitoCopia" -ForegroundColor Red
  Ripristina-Precedente 'copia del codice non riuscita'
  exit 1
}
foreach ($riga in ($esitoCopia -split "`n")) {
  if ($riga -like 'SNAPSHOT=*') { $script:Snapshot = $riga.Substring(9).Trim() }
}
Write-Ok 'Codice sostituito (.env, dati, certificati, backup e .venv intatti).'
if ($script:Snapshot) { Write-Host "  Snapshot del codice precedente: $($script:Snapshot)" }

# --- 5. dipendenze ---------------------------------------------------------------------

Write-Passo 'Reinstallazione delle dipendenze dalle wheel del pacchetto'
if (-not (Test-Path -LiteralPath $venvPython)) {
  Write-Host '  ambiente Python assente: lo creo...'
  Invoke-Comando @($script:ValutaPython, '-m', 'venv', (Join-Path $Destinazione '.venv')) | Out-Null
  if ($script:UltimoCodice -ne 0) {
    Ripristina-Precedente 'creazione dell''ambiente Python fallita'
    exit 1
  }
}
$ruote = Join-Path $radicePacchetto 'wheels'
$dipOk = $false
if (Test-Path -LiteralPath $ruote -PathType Container) {
  Invoke-Comando @($venvPython, '-m', 'pip', 'install', '--quiet', '--no-index', '--find-links', $ruote, '-e', "$Destinazione[dev]") -NascondiOutput | Out-Null
  if ($script:UltimoCodice -eq 0) { $dipOk = $true }
}
if (-not $dipOk) {
  Write-Problema 'wheel del pacchetto non sufficienti: provo Internet come riserva...'
  Invoke-Comando @($venvPython, '-m', 'pip', 'install', '--quiet', '-e', "$Destinazione[dev]") -NascondiOutput | Out-Null
  if ($script:UltimoCodice -eq 0) { $dipOk = $true }
}
if (-not $dipOk) {
  Ripristina-Precedente 'installazione delle dipendenze fallita'
  exit 1
}
Write-Ok 'Dipendenze aggiornate.'

# --- 6. schema del database --------------------------------------------------------------

Write-Passo 'Allineamento del database al codice nuovo'
if ((Invoke-Comando @($venvPython, (Join-Path $Destinazione 'script\migra_schema.py')) -NascondiOutput) -ne 0) {
  Ripristina-Precedente 'allineamento dello schema del database non riuscito'
  exit 1
}
Write-Ok 'Schema del database allineato (dati intatti).'

# --- 7. smoke test ---------------------------------------------------------------------------

if (-not $SenzaTest) {
  Write-Passo 'Test automatici (smoke test)'
  Push-Location $Destinazione
  try {
    $codiceTest = Invoke-Comando @($venvPython, '-m', 'pytest', '-q', 'tests')
  } finally { Pop-Location }
  if ($codiceTest -ne 0) {
    Ripristina-Precedente 'i test automatici non sono passati sul codice nuovo'
    exit 1
  }
  Write-Ok 'Test superati.'
}

# --- 8. avvio automatico all'accensione -------------------------------------------

Write-Passo 'Avvio automatico all''accensione (senza finestra)'
$scriptAvvio = Join-Path $Destinazione 'script\avvio_automatico.ps1'
if (Test-Path -LiteralPath $scriptAvvio -PathType Leaf) {
  & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $scriptAvvio -Destinazione $Destinazione
  if ($LASTEXITCODE -eq 0) { Write-Ok 'Avvio automatico all''accensione configurato (senza finestra).' }
  else { Write-Problema 'avvio automatico non aggiornato: rilancia da amministratore script\avvio_automatico.bat.' }
} else {
  Write-Problema 'script\avvio_automatico.ps1 assente: avvio automatico non aggiornato (reinstalla il pacchetto).'
}

# --- 9. riavvio -----------------------------------------------------------------------------------

Avvia-Server

Write-Host ''
Write-Host 'AGGIORNAMENTO COMPLETATO' -ForegroundColor Green
Write-Host '=========================' -ForegroundColor Green
if ($script:BackupDb) { Write-Host "  Backup database : $($script:BackupDb)" }
if ($script:Snapshot) { Write-Host "  Codice precedente: $($script:Snapshot)" }
Write-Host ''
Write-Host 'Se il server e'' stato riavviato, apri https://localhost:8443/diagnostica'
Write-Host ''

exit 0
