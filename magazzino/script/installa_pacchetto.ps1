<#
.SYNOPSIS
  Prima installazione del Gestione Magazzino da un pacchetto locale.

.DESCRIPTION
  Da lanciare dalla cartella del pacchetto estratto (doppio clic su
  installa_magazzino.bat alla radice del pacchetto, oppure questo
  script). Non usa Internet nel percorso normale e non richiede
  account o strumenti di sviluppo preinstallati:

    1. verifica integrita' e contenuto del pacchetto (manifest.json);
    2. trova Python 3.12, oppure installa quello contenuto nel
       pacchetto (runtime\) in silenzio;
    3. copia il codice in C:\SoftwareMagazzino\magazzino;
    4. crea l'ambiente Python (.venv) e installa le dipendenze
       SOLO dalle wheel nel pacchetto (wheels\);
    5. mette mkcert in strumenti\ (se e' nel pacchetto);
    6. crea .env da .env.example (se manca) e chiede il nome azienda;
    7. genera i certificati HTTPS sul posto e apre la porta 8443;
    8. crea le scorciatoie e l'avvio automatico all'accensione del PC,
       senza finestra (attivita' pianificata con pythonw.exe);
    9. allinea/crea il database e avvia il server.

  I file locali (dati\, certificati\, .env, backup\) non vengono mai
  sovrascritti: rilanciare l'installazione su una cartella gia'
  esistente e' sicuro quanto un aggiornamento del codice.

.PARAMETRO Destinazione
  Cartella del programma. Predefinita: C:\SoftwareMagazzino\magazzino
  (oppure $env:MAGAZZINO_ROOT\magazzino se impostata).

.PARAMETRO NomeAzienda
  Da scrivere in .env (stampe). Se non indicato viene chiesto.

.PARAMETRO IndirizzoIp
  IP del PC per i certificati. Se non indicato viene rilevato.

.PARAMETRO SenzaCertificati
  Salta generazione certificati e regola firewall.

.PARAMETRO SenzaCollegamenti
  Non crea scorciatoie ne' avvio automatico.

.PARAMETRO SenzaAvvio
  Non avvia il server alla fine.

.PARAMETRO NonInterattivo
  Nessuna domanda e nessuna richiesta di elevazione: per prove
  automatizzate. Le operazioni che richiedono l'amministratore
  (firewall, certificati, avvio automatico) vanno saltate con
  gli altri parametri.

.EXAMPLE
  .\installa_magazzino.bat
.EXAMPLE
  .\script\installa_pacchetto.ps1 -NomeAzienda "Ditta S.r.l."
#>
[CmdletBinding()]
param(
  [string]$Destinazione,
  [string]$NomeAzienda,
  [string]$IndirizzoIp,
  [switch]$SenzaCertificati,
  [switch]$SenzaCollegamenti,
  [switch]$SenzaAvvio,
  [switch]$NonInterattivo
)

$ErrorActionPreference = 'Stop'

if (-not $Destinazione) {
  if ($env:MAGAZZINO_ROOT) { $Destinazione = Join-Path $env:MAGAZZINO_ROOT 'magazzino' }
  else { $Destinazione = 'C:\SoftwareMagazzino\magazzino' }
}
$Destinazione = [IO.Path]::GetFullPath($Destinazione)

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
  <# Esegue un comando (array: primo elemento programma, resto argomenti). #>
  param(
    [Parameter(Mandatory)] [string[]]$Comando,
    [switch]$NascondiOutput
  )
  $precedente = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try {
    if ($Comando.Count -gt 1) {
      $output = & $Comando[0] $Comando[1..($Comando.Count - 1)] 2>&1
    } else {
      $output = & $Comando[0] 2>&1
    }
    $codice = $LASTEXITCODE
  } finally {
    $ErrorActionPreference = $precedente
  }
  if (-not $NascondiOutput) {
    foreach ($riga in $output) {
      if ($riga -is [System.Management.Automation.ErrorRecord]) {
        Write-Host "  $($riga.Exception.Message)"
      } else { Write-Host "  $riga" }
    }
  }
  $script:UltimoCodice = $codice
  return $codice
}

function Get-VersionePython([string[]]$Comando) {
  $precedente = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try {
    if ($Comando.Count -gt 1) { $testo = (& $Comando[0] $Comando[1..($Comando.Count - 1)] --version 2>&1 | Out-String) }
    else { $testo = (& $Comando[0] --version 2>&1 | Out-String) }
    $codice = $LASTEXITCODE
  } finally { $ErrorActionPreference = $precedente }
  if ($codice -ne 0) { return $null }
  if ($testo -match 'Python (\d+)\.(\d+)\.(\d+)') {
    return [PSCustomObject]@{ Maggiore = [int]$Matches[1]; Minore = [int]$Matches[2]; Patch = [int]$Matches[3] }
  }
  return $null
}

function Trova-Pacchetto {
  $candidato = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
  if (Test-Path -LiteralPath (Join-Path $candidato 'manifest.json')) {
    return [PSCustomObject]@{ Radice = $candidato; Sorgente = (Join-Path $candidato 'magazzino'); NelPacchetto = $true }
  }
  $installato = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
  return [PSCustomObject]@{ Radice = (Split-Path -Parent $installato); Sorgente = $installato; NelPacchetto = $false }
}

$script:PythonCmd = $null
$script:PythonNon312 = $false

function Trova-Python([string]$RadicePacchetto) {
  Refresh-Path
  foreach ($candidato in @(@('py', '-3.12'), @('python'))) {
    $v = Get-VersionePython $candidato
    if ($v -and $v.Maggiore -eq 3 -and $v.Minore -eq 12) {
      $script:PythonCmd = $candidato
      return $true
    }
  }
  # Python 3.12 non c'e': installa quello del pacchetto, in silenzio.
  $runtime = Join-Path $RadicePacchetto 'runtime'
  if (Test-Path -LiteralPath $runtime -PathType Container) {
    $exe = Get-ChildItem -LiteralPath $runtime -Filter 'python-*.exe' | Select-Object -First 1
    if ($exe) {
      Write-Passo 'Python 3.12 non trovato: installo quello contenuto nel pacchetto'
      $codice = Invoke-Comando @($exe.FullName, '/quiet', 'InstallAllUsers=1', 'PrependPath=1', 'Include_test=0', 'Include_launcher=1')
      if ($codice -ne 0) {
        Write-Problema "installazione Python finita con codice $codice"
      }
      Refresh-Path
      $v = Get-VersionePython @('py', '-3.12')
      if ($v) { $script:PythonCmd = @('py', '-3.12'); return $true }
      $v = Get-VersionePython @('python')
      if ($v -and $v.Maggiore -eq 3 -and $v.Minore -eq 12) { $script:PythonCmd = @('python'); return $true }
    }
  }
  # Ripiego: un Python >= 3.11 qualunque (le wheel del pacchetto sono per
  # la 3.12: se non combaciano, le dipendenze si prendono da Internet).
  foreach ($candidato in @(@('py', '-3'), @('python'))) {
    $v = Get-VersionePython $candidato
    if ($v -and (($v.Maggiore -eq 3 -and $v.Minore -ge 11) -or $v.Maggiore -gt 3)) {
      $script:PythonCmd = $candidato
      $script:PythonNon312 = $true
      Write-Problema "uso Python $($v.Maggiore).$($v.Minore) invece della 3.12: le wheel del pacchetto potrebbero non andare bene, si provera' Internet come riserva"
      return $true
    }
  }
  return $false
}

function Installa-Dipendenze {
  param([string]$Radice, [string]$RadicePacchetto)
  $venvPython = Join-Path $Radice '.venv\Scripts\python.exe'
  $ruote = Join-Path $RadicePacchetto 'wheels'
  $argomenti = @('-m', 'pip', 'install', '--quiet', '-e', "$Radice[dev]")
  if ((Test-Path -LiteralPath $ruote -PathType Container) -and (-not $script:PythonNon312)) {
    Write-Host '  installo le dipendenze dalle wheel del pacchetto (senza Internet)...'
    $conRuote = @('-m', 'pip', 'install', '--quiet', '--no-index', '--find-links', $ruote, '-e', "$Radice[dev]")
    if ((Invoke-Comando (@($venvPython) + $conRuote) -NascondiOutput) -eq 0) {
      Write-Ok 'Dipendenze installate dalle wheel del pacchetto.'
      return $true
    }
    Write-Problema 'le wheel del pacchetto non sono bastate: provo Internet come riserva.'
  }
  if ($NonInterattivo) {
    Write-Problema 'modalita'' non interattiva: niente riserva Internet, installazione dipendenze rimandata a mano.'
    return $false
  }
  Write-Host '  installo le dipendenze da Internet (riserva)...'
  if ((Invoke-Comando (@($venvPython) + $argomenti) -NascondiOutput) -eq 0) {
    Write-Ok 'Dipendenze installate da Internet.'
    return $true
  }
  return $false
}

# --- elevazione -------------------------------------------------------------

if ((-not (Test-Admin)) -and (-not $NonInterattivo) -and (-not $env:MAGAZZINO_ELEVATO)) {
  Write-Host ''
  Write-Host 'Servono i privilegi di amministratore (firewall, certificati, cartella C:\).'
  Write-Host 'Si aprira'' la richiesta di Windows: scegli "Si".'
  $parms = @{}
  foreach ($nome in @('Destinazione', 'NomeAzienda', 'IndirizzoIp')) {
    $valore = Get-Variable -Name $nome -ErrorAction SilentlyContinue
    if ($valore -and $valore.Value) { $parms[$nome] = $valore.Value }
  }
  foreach ($nome in @('SenzaCertificati', 'SenzaCollegamenti', 'SenzaAvvio', 'NonInterattivo')) {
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
Write-Host 'INSTALLAZIONE GESTIONE MAGAZZINO (da pacchetto)' -ForegroundColor White
Write-Host '================================================' -ForegroundColor White
Write-Host "  Destinazione: $Destinazione"

$pacchetto = Trova-Pacchetto
if (-not $pacchetto.NelPacchetto) {
  Write-Problema 'questo script non e'' nella cartella di un pacchetto estratto.'
  Write-Host 'Estrai lo zip del pacchetto e lancia installa_magazzino.bat dalla sua radice.'
  if ($NonInterattivo) { exit 1 }
}
$radicePacchetto = $pacchetto.Radice
$sorgente = $pacchetto.Sorgente

# --- 1. verifica del pacchetto ---------------------------------------------

Write-Passo 'Verifica del pacchetto'
if ($pacchetto.NelPacchetto) {
  $verifica = Join-Path $sorgente 'script\verifica_pacchetto.ps1'
  & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $verifica -CartellaPacchetto $radicePacchetto
  if ($LASTEXITCODE -ne 0) {
    Write-Host 'Pacchetto non valido: installazione interrotta, nessuna modifica fatta.' -ForegroundColor Red
    exit 1
  }
}

# --- 2. Python ---------------------------------------------------------------

if (-not (Trova-Python $radicePacchetto)) {
  Write-Host ''
  Write-Host 'ERRORE: Python non trovato e nessun installer nel pacchetto.' -ForegroundColor Red
  Write-Host 'Installa Python 3.12 da https://www.python.org (spunta "Add python.exe to PATH"),'
  Write-Host 'poi rilancia questo script. Oppure ricostruisci il pacchetto includendo il runtime.'
  exit 1
}
$versioneUsata = Get-VersionePython $script:PythonCmd
Write-Ok "Python $($versioneUsata.Maggiore).$($versioneUsata.Minore).$($versioneUsata.Patch) disponibile."

# --- 3. copia del codice ------------------------------------------------------

Write-Passo 'Copia del programma'
if (-not (Test-Path -LiteralPath $Destinazione)) {
  New-Item -ItemType Directory -Path $Destinazione -Force | Out-Null
}
$motore = Join-Path $sorgente 'script\pacchetto.py'
$comando = @($script:PythonCmd) + @('-B', $motore, 'installa', $radicePacchetto, $Destinazione)
if ((Invoke-Comando $comando) -ne 0) {
  Write-Host 'Copia del programma fallita: nessuna modifica a dati, .env e certificati.' -ForegroundColor Red
  exit 1
}
foreach ($cartella in @('dati', 'certificati', 'backup')) {
  New-Item -ItemType Directory -Path (Join-Path $Destinazione $cartella) -Force | Out-Null
}
Write-Ok 'Programma copiato.'

# --- 4. ambiente Python e dipendenze ------------------------------------------

Write-Passo 'Ambiente Python e dipendenze'
$venvPython = Join-Path $Destinazione '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) {
  $comando = @($script:PythonCmd) + @('-m', 'venv', (Join-Path $Destinazione '.venv'))
  if ((Invoke-Comando $comando -NascondiOutput) -ne 0) {
    Write-Host 'Creazione dell''ambiente Python fallita.' -ForegroundColor Red
    exit 1
  }
}
if (-not (Installa-Dipendenze $Destinazione $radicePacchetto)) {
  Write-Host 'Installazione delle dipendenze non riuscita.' -ForegroundColor Red
  Write-Host 'Il codice e'' copiato: rilancia questo script con Internet collegato, oppure controlla'
  Write-Host 'che la cartella wheels\ del pacchetto ci sia (pacchetto ricostruito male?).'
  exit 1
}

# --- 5. mkcert ------------------------------------------------------------------

$mkcertPacchetto = Join-Path $radicePacchetto 'strumenti\mkcert.exe'
if (Test-Path -LiteralPath $mkcertPacchetto) {
  $strumenti = Join-Path $Destinazione 'strumenti'
  New-Item -ItemType Directory -Path $strumenti -Force | Out-Null
  Copy-Item -LiteralPath $mkcertPacchetto -Destination (Join-Path $strumenti 'mkcert.exe') -Force
  Write-Ok 'mkcert copiato in strumenti\ (verra'' usato per i certificati).'
} else {
  Write-Problema 'mkcert non e'' nel pacchetto: per i certificati serve mkcert nel PATH (una volta sola).'
}

# --- 6. .env ---------------------------------------------------------------------

Write-Passo 'Configurazione (.env)'
$envPath = Join-Path $Destinazione '.env'
if (-not (Test-Path -LiteralPath $envPath)) {
  Copy-Item -LiteralPath (Join-Path $Destinazione '.env.example') -Destination $envPath
  Write-Ok 'Creato .env da .env.example.'
  if (-not $NomeAzienda -and -not $NonInterattivo) {
    $NomeAzienda = Read-Host 'Nome azienda per le stampe (Invio per lasciare vuoto)'
  }
  if ($NomeAzienda) {
    $contenuto = [IO.File]::ReadAllText($envPath)
    $contenuto = [regex]::Replace($contenuto, '(?m)^NOME_AZIENDA=[^\r\n]*', "NOME_AZIENDA=$NomeAzienda")
    [IO.File]::WriteAllText($envPath, $contenuto, (New-Object System.Text.UTF8Encoding($false)))
    Write-Ok "NOME_AZIENDA=$NomeAzienda"
  }
} else {
  Write-Ok '.env esistente conservato.'
}

# --- 7. certificati e firewall -----------------------------------------------------

if (-not $SenzaCertificati) {
  Write-Passo 'Certificati HTTPS e porta del firewall'
  $scriptCert = Join-Path $Destinazione 'script\prepara_certificati.ps1'
  $argCert = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $scriptCert)
  if ($IndirizzoIp) { $argCert += @('-IndirizzoIp', $IndirizzoIp) }
  & powershell.exe @argCert
  if ($LASTEXITCODE -ne 0) {
    Write-Host 'Generazione certificati non riuscita: il programma e'' installato, i certificati' -ForegroundColor Red
    Write-Host 'vanno rifatti a mano (vedi deploy\ISTRUZIONI_AGGIORNAMENTO.md, "Se qualcosa non va").'
    exit 1
  }
  & netsh advfirewall firewall delete rule name="Gestione Magazzino" 2>$null | Out-Null
  & netsh advfirewall firewall add rule name="Gestione Magazzino" dir=in action=allow protocol=TCP localport=8443 profile=private,domain | Out-Null
  if ($LASTEXITCODE -eq 0) { Write-Ok 'Porta 8443 aperta nel firewall (profili privato e dominio).' }
  else { Write-Problema 'regola firewall non creata: apri script\apri_porta.bat come amministratore.' }
}

# --- 8. collegamenti e avvio automatico ----------------------------------------------

if (-not $SenzaCollegamenti) {
  Write-Passo 'Collegamenti e avvio automatico'
  try {
    $avvio = Join-Path $Destinazione 'script\avvia_server.bat'
    $scriptAvvio = Join-Path $Destinazione 'script\avvio_automatico.ps1'
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $scriptAvvio -Destinazione $Destinazione
    if ($LASTEXITCODE -eq 0) { Write-Ok 'Avvio automatico all''accensione configurato (senza finestra).' }
    else { Write-Problema 'avvio automatico non creato: rilancia da amministratore script\avvio_automatico.bat oppure vedi deploy\ISTRUZIONI_PC_AZIENDALE.md sezione 8.' }
    $shell = New-Object -ComObject WScript.Shell
    $desktop = [Environment]::GetFolderPath('Desktop')
    $collegamento = $shell.CreateShortcut((Join-Path $desktop 'Gestione Magazzino.lnk'))
    $collegamento.TargetPath = $avvio
    $collegamento.WorkingDirectory = $Destinazione
    $collegamento.Description = 'Avvia il server Gestione Magazzino'
    $collegamento.Save()
    Write-Ok 'Collegamento sul Desktop creato.'
  } catch {
    Write-Problema "collegamenti non creati: $($_.Exception.Message)"
  }
}

# --- 9. database e avvio ---------------------------------------------------------------

Write-Passo 'Database'
$comando = @($venvPython, (Join-Path $Destinazione 'script\migra_schema.py'))
if ((Invoke-Comando $comando -NascondiOutput) -eq 0) {
  Write-Ok 'Database pronto (creato vuoto al primo avvio, se non esisteva).'
} else {
  Write-Problema 'allineamento database con avvisi: apri /diagnostica dopo l''avvio.'
}

if (-not $SenzaAvvio) {
  Write-Passo 'Avvio del server'
  $pythonw = Join-Path $Destinazione '.venv\Scripts\pythonw.exe'
  if (Test-Path -LiteralPath $pythonw -PathType Leaf) {
    Start-Process -FilePath $pythonw -ArgumentList @('-m', 'app.server') -WorkingDirectory $Destinazione -WindowStyle Hidden
  } else {
    Start-Process -FilePath (Join-Path $Destinazione 'script\avvia_server.bat') -WorkingDirectory $Destinazione
  }
  Start-Sleep -Seconds 3
}

Write-Host ''
Write-Host 'INSTALLAZIONE COMPLETATA' -ForegroundColor Green
Write-Host '========================' -ForegroundColor Green
$ipMostrato = $null
$fileIp = Join-Path $Destinazione 'certificati\ip-servizio.txt'
if (Test-Path -LiteralPath $fileIp) { $ipMostrato = (Get-Content -LiteralPath $fileIp -Raw).Trim() }
if (-not $ipMostrato) {
  $ipMostrato = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike '127.*' } | Select-Object -First 1 -ExpandProperty IPAddress)
}
Write-Host ''
Write-Host '  Da questo PC apri:    https://localhost:8443'
if ($ipMostrato) { Write-Host "  Dal telefono apri:    https://${ipMostrato}:8443" }
Write-Host '  Diagnostica:          https://localhost:8443/diagnostica'
Write-Host ''
Write-Host '  Sul telefono va installato (una volta sola) questo file come certificato CA:'
Write-Host "    $(Join-Path $Destinazione 'certificati\rootCA.pem')"
Write-Host ''
Write-Host '  Dettagli completi: deploy\ISTRUZIONI_PC_AZIENDALE.md e deploy\ISTRUZIONI_AGGIORNAMENTO.md'
Write-Host ''

exit 0
