<#
.SYNOPSIS
  Costruisce il pacchetto di installazione offline (PC di sviluppo).

.DESCRIPTION
  Produce _archivio\pacchetti\magazzino-<versione>.zip piu' il file
  .sha256 a fianco. Il pacchetto contiene: codice preso dal commit
  (mai dalla cartella di lavoro, salvo -DaWorktree per le prove),
  wheelhouse per Windows/Python 3.12, installer Python 3.12 ufficiale
  e mkcert (se disponibili), piu' gli script di installazione e
  aggiornamento alla radice. NON contiene mai .env, dati, certificati,
  backup o ambienti Python.

  Versione: AAAA.MM.GG-<commit breve>, es. 2026.12.18-d0d99f0.

  Lo script non pubblica niente e non copia in rete: il trasporto
  resta manuale (chiavetta o cartella condivisa).

.PARAMETRO DaWorktree
  Solo per prove locali: costruisce dalla cartella di lavoro invece
  che dal commit, e non richiede repository pulito. Il pacchetto
  cosi' ottenuto NON va in produzione.

.PARAMETRO SenzaRuntime
  Non include l'installer Python ufficiale (27 MB circa). Sul PC
  aziendale Python dovra' esserci gia' o si installa a mano.

.PARAMETRO SenzaMkcert
  Non include mkcert.exe (se trovato nel PATH di questa macchina).

.PARAMETRO SenzaWheels
  Non scarica la wheelhouse (pacchetto non installabile offline:
  solo per prove di contenuto).

.PARAMETRO PythonTarget
  Versione di Python di destinazione delle wheel. Predefinita 3.12.

.PARAMETRO OutputDir
  Cartella di destinazione dello zip. Predefinita:
  <radice repo>\_archivio\pacchetti (ignorata dal controllo versione).

.PARAMETRO TieniStage
  Non cancella la cartella di lavoro temporanea del pacchetto.

.EXAMPLE
  .\script\crea_pacchetto.ps1
.EXAMPLE
  .\script\crea_pacchetto.ps1 -DaWorktree -SenzaRuntime
#>
[CmdletBinding()]
param(
  [switch]$DaWorktree,
  [switch]$SenzaRuntime,
  [switch]$SenzaMkcert,
  [switch]$SenzaWheels,
  [string]$PythonTarget = '3.12',
  [string]$PythonBuild,
  [string]$OutputDir,
  [switch]$TieniStage
)

$ErrorActionPreference = 'Stop'
$rootApp = Split-Path -Parent $PSScriptRoot          # magazzino\
$rootRepo = Split-Path -Parent $rootApp              # radice del repository

if (-not $OutputDir) { $OutputDir = Join-Path $rootRepo '_archivio\pacchetti' }

function Write-Passo([string]$testo) {
  Write-Host ''
  Write-Host "==> $testo" -ForegroundColor Cyan
}
function Write-Ok([string]$testo) { Write-Host "  $testo" -ForegroundColor Green }
function Write-Problema([string]$testo) { Write-Host "  ATTENZIONE: $testo" -ForegroundColor Yellow }

function Invoke-Riga {
  <# Esegue un comando esterno tollerando l'output su stderr (avvisi pip). #>
  param([Parameter(Mandatory)] [string]$Programma, [string[]]$Argomenti = @())
  $precedente = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  try {
    $output = & $Programma @Argomenti 2>&1
    $codice = $LASTEXITCODE
  } finally { $ErrorActionPreference = $precedente }
  foreach ($riga in $output) {
    if ($riga -is [System.Management.Automation.ErrorRecord]) { Write-Host "  $($riga.Exception.Message)" }
    else { Write-Host "  $riga" }
  }
  $script:UltimoCodice = $codice
  return $codice
}

function Pulisci-Stage([string]$Cartella) {
  # via i residui che un import Python puo' avere creato nella copia
  Get-ChildItem -LiteralPath $Cartella -Recurse -Directory -Force -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -eq '__pycache__' -or $_.Name -eq '.pytest_cache' } |
    ForEach-Object { Remove-Item -LiteralPath $_.FullName -Recurse -Force }
  Get-ChildItem -LiteralPath $Cartella -Recurse -File -Force -ErrorAction SilentlyContinue |
    Where-Object { $_.Extension -eq '.pyc' } |
    ForEach-Object { Remove-Item -LiteralPath $_.FullName -Force }
  foreach ($nome in @('dati', 'certificati', 'backup')) {
    $p = Join-Path $Cartella $nome
    if ((Test-Path -LiteralPath $p -PathType Container) -and -not (Get-ChildItem -LiteralPath $p -Force)) {
      Remove-Item -LiteralPath $p -Force
    }
  }
}

# --- 1. controlli sul repository -------------------------------------------------

Write-Passo 'Controlli preliminari'
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
  Write-Host 'Questo script gira sul PC di sviluppo, dove git deve esserci.' -ForegroundColor Red
  exit 1
}
$null = Invoke-Riga -Programma 'git' -Argomenti @('-C', $rootRepo, 'rev-parse', '--is-inside-work-tree')
if ($script:UltimoCodice -ne 0) {
  Write-Host 'La cartella del programma non e'' dentro un repository.' -ForegroundColor Red
  exit 1
}
$commit = (& git -C $rootRepo rev-parse HEAD).Trim()
$commitCorto = (& git -C $rootRepo rev-parse --short=7 HEAD).Trim()

if (-not $DaWorktree) {
  $sporco = (& git -C $rootRepo status --porcelain --untracked-files=no)
  if ($sporco) {
    Write-Host 'Il repository ha modifiche non committate: il pacchetto si costruisce da un commit.' -ForegroundColor Red
    $sporco | ForEach-Object { Write-Host "  $_" }
    Write-Host 'Fai commit (o usa -DaWorktree solo per una prova locale, mai per produzione).'
    exit 1
  }
} else {
  Write-Problema 'modalita'' -DaWorktree: pacchetto di prova dalla cartella di lavoro, NON per produzione.'
}

$lockPath = Join-Path $rootApp 'requirements.lock'
if (-not (Test-Path -LiteralPath $lockPath)) {
  Write-Host "Manca ${lockPath}: genera le versioni bloccate (vedi deploy\ISTRUZIONI_AGGIORNAMENTO.md)." -ForegroundColor Red
  exit 1
}

# Python per costruire (pip download + manifest): ambiente del progetto
# se esiste, altrimenti il python di sistema, oppure -PythonBuild.
if ($PythonBuild) {
  if (-not (Test-Path -LiteralPath $PythonBuild)) {
    Write-Host "Python di costruzione non trovato: $PythonBuild" -ForegroundColor Red
    exit 1
  }
  $pythonBuild = (Resolve-Path -LiteralPath $PythonBuild).Path
} else {
  $pythonBuild = Join-Path $rootApp '.venv\Scripts\python.exe'
  if (-not (Test-Path -LiteralPath $pythonBuild)) {
    $pythonBuild = (Get-Command python -ErrorAction SilentlyContinue).Source
    if (-not $pythonBuild) { $pythonBuild = 'py' }
    Write-Problema "ambiente .venv assente: uso $pythonBuild per costruire il pacchetto (servono le dipendenze del progetto per l'impronta dello schema)."
  }
}

$data = Get-Date
$versione = '{0}-{1}' -f $data.ToString('yyyy.MM.dd'), $commitCorto
Write-Ok "Versione pacchetto: $versione (commit $commitCorto)"

# --- 2. cartella di lavoro ---------------------------------------------------------

$stage = Join-Path ([IO.Path]::GetTempPath()) ("magazzino-pacchetto-$versione-" + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory -Path $stage -Force | Out-Null
Write-Ok "Cartella di lavoro: $stage"

try {
  Write-Passo 'Copia del codice'
  if ($DaWorktree) {
    $destMagazzino = Join-Path $stage 'magazzino'
    New-Item -ItemType Directory -Path $destMagazzino -Force | Out-Null
    foreach ($nome in @('app', 'script', 'deploy', 'tests')) {
      Copy-Item -LiteralPath (Join-Path $rootApp $nome) -Destination $destMagazzino -Recurse -Force
    }
    foreach ($nome in @('pyproject.toml', '.env.example', 'requirements.lock', 'README.md')) {
      Copy-Item -LiteralPath (Join-Path $rootApp $nome) -Destination $destMagazzino -Force
    }
    Pulisci-Stage $destMagazzino
  } else {
    $zipSorgente = Join-Path $stage 'sorgente.zip'
    $null = Invoke-Riga -Programma 'git' -Argomenti @('-C', $rootRepo, 'archive', '--format=zip', '-o', $zipSorgente, 'HEAD', 'magazzino')
    if ($script:UltimoCodice -ne 0) {
      Write-Host 'Estrazione del codice dal commit fallita.' -ForegroundColor Red
      exit 1
    }
    $estratto = Join-Path $stage 'estratto'
    Expand-Archive -LiteralPath $zipSorgente -DestinationPath $estratto -Force
    Move-Item -LiteralPath (Join-Path $estratto 'magazzino') -Destination (Join-Path $stage 'magazzino')
    Remove-Item -LiteralPath $zipSorgente -Force
    Remove-Item -LiteralPath $estratto -Recurse -Force
    if (-not (Test-Path -LiteralPath (Join-Path $stage 'magazzino\requirements.lock'))) {
      Write-Host 'Il commit non contiene requirements.lock: fai prima il commit dei file nuovi, poi ricrea il pacchetto.' -ForegroundColor Red
      exit 1
    }
  }
  $magazzinoStage = Join-Path $stage 'magazzino'
  Pulisci-Stage $magazzinoStage

  # --- 3. VERSION -------------------------------------------------------------------

  Write-Passo 'File VERSION'
  $contenutoVersione = @(
    $versione
    "commit=$commit"
    'data=' + $data.ToString('yyyy-MM-ddTHH:mm:ss')
  ) -join "`r`n"
  $contenutoVersione += "`r`n"
  $utf8SenzaBom = New-Object System.Text.UTF8Encoding($false)
  [IO.File]::WriteAllText((Join-Path $stage 'VERSION'), $contenutoVersione, $utf8SenzaBom)
  [IO.File]::WriteAllText((Join-Path $magazzinoStage 'VERSION'), $contenutoVersione, $utf8SenzaBom)

  # --- 4. script alla radice del pacchetto ---------------------------------------------

  Write-Passo 'Script alla radice del pacchetto'
  $batInstalla = @'
@echo off
rem Prima installazione da questo pacchetto. Doppio clic.
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0magazzino\script\installa_pacchetto.ps1" %*
set codice=%errorlevel%
echo.
if "%codice%"=="0" (echo INSTALLAZIONE COMPLETATA.) else (echo INSTALLAZIONE NON COMPLETATA. Leggi i messaggi qui sopra.)
echo.
pause
exit /b %codice%
'@
  $batAggiorna = @'
@echo off
rem Aggiorna l'installazione esistente a questo pacchetto. Doppio clic.
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0magazzino\script\aggiorna_pacchetto.ps1" %*
set codice=%errorlevel%
echo.
if "%codice%"=="0" (echo AGGIORNAMENTO COMPLETATO.) else (echo AGGIORNAMENTO NON COMPLETATO. Leggi i messaggi qui sopra.)
echo.
pause
exit /b %codice%
'@
  $psVerifica = @'
<#
  Verifica il pacchetto in questa cartella (integrita' e contenuto).
  Uso: powershell -File verifica_pacchetto.ps1 [-CartellaPacchetto <cartella>]
#>
[CmdletBinding()]
param([string]$CartellaPacchetto)
if (-not $CartellaPacchetto) { $CartellaPacchetto = $PSScriptRoot }
& (Join-Path $PSScriptRoot 'magazzino\script\verifica_pacchetto.ps1') -CartellaPacchetto $CartellaPacchetto
exit $LASTEXITCODE
'@
  Set-Content -LiteralPath (Join-Path $stage 'installa_magazzino.bat') -Value $batInstalla -Encoding ascii
  Set-Content -LiteralPath (Join-Path $stage 'aggiorna_magazzino.bat') -Value $batAggiorna -Encoding ascii
  Set-Content -LiteralPath (Join-Path $stage 'verifica_pacchetto.ps1') -Value $psVerifica -Encoding ascii

  # --- 5. wheelhouse ----------------------------------------------------------------------

  if (-not $SenzaWheels) {
    Write-Passo "Wheelhouse per Windows / Python $PythonTarget"
    $abi = 'cp' + ($PythonTarget -replace '\.', '')
    $wheels = Join-Path $stage 'wheels'
    New-Item -ItemType Directory -Path $wheels -Force | Out-Null
    $argomenti = @('-m', 'pip', 'download', '--quiet', '--dest', $wheels, '--only-binary=:all:',
      '--platform', 'win_amd64', '--python-version', $PythonTarget,
      '--implementation', 'cp', '--abi', $abi, '-r', $lockPath)
    $null = Invoke-Riga -Programma $pythonBuild -Argomenti $argomenti
    if ($script:UltimoCodice -ne 0) {
      Write-Host 'Scaricamento wheel fallito: controlla che ogni versione in requirements.lock esista per questa piattaforma.' -ForegroundColor Red
      exit 1
    }
    # setuptools serve a pip per installare il progetto senza Internet
    $null = Invoke-Riga -Programma $pythonBuild -Argomenti @('-m', 'pip', 'download', '--quiet', '--dest', $wheels, '--only-binary=:all:',
      '--platform', 'win_amd64', '--python-version', $PythonTarget,
      '--implementation', 'cp', '--abi', $abi, 'setuptools')
    if ($script:UltimoCodice -ne 0) {
      Write-Problema 'setuptools non scaricato: sul PC aziendale pip dovra'' installare il progetto con build isolation da Internet.'
    }
    $nRuote = @(Get-ChildItem -LiteralPath $wheels -Filter '*.whl').Count
    Write-Ok "Wheelhouse pronta: $nRuote file."
  } else {
    Write-Problema '-SenzaWheels: pacchetto non installabile offline.'
    New-Item -ItemType Directory -Path (Join-Path $stage 'wheels') -Force | Out-Null
  }

  # --- 6. runtime Python e mkcert --------------------------------------------------------------

  if (-not $SenzaRuntime) {
    Write-Passo "Installer Python $PythonTarget (runtime)"
    $nomeExe = "python-$PythonTarget.10-amd64.exe"
    $url = "https://www.python.org/ftp/python/$PythonTarget.10/$nomeExe"
    $cache = Join-Path $rootRepo '_archivio\runtime'
    New-Item -ItemType Directory -Path $cache -Force | Out-Null
    $fileCache = Join-Path $cache $nomeExe
    if (-not (Test-Path -LiteralPath $fileCache)) {
      Write-Host "  scarico $url"
      try {
        Invoke-WebRequest -Uri $url -OutFile $fileCache -UseBasicParsing
      } catch {
        Write-Host "Scaricamento installer Python fallito: $($_.Exception.Message)" -ForegroundColor Red
        Write-Host 'Riprova con Internet, oppure usa -SenzaRuntime e installa Python a mano sul PC aziendale.'
        exit 1
      }
    }
    $runtimeStage = Join-Path $stage 'runtime'
    New-Item -ItemType Directory -Path $runtimeStage -Force | Out-Null
    Copy-Item -LiteralPath $fileCache -Destination (Join-Path $runtimeStage $nomeExe) -Force
    Write-Ok "Installer incluso: runtime\$nomeExe"
  }

  if (-not $SenzaMkcert) {
    $mkcert = Get-Command mkcert -ErrorAction SilentlyContinue
    if ($mkcert) {
      $strumentiStage = Join-Path $stage 'strumenti'
      New-Item -ItemType Directory -Path $strumentiStage -Force | Out-Null
      Copy-Item -LiteralPath $mkcert.Source -Destination (Join-Path $strumentiStage 'mkcert.exe') -Force
      Write-Ok "mkcert incluso: strumenti\mkcert.exe ($($mkcert.Source))"
    } else {
      Write-Problema 'mkcert non trovato nel PATH di questa macchina: non incluso nel pacchetto.'
    }
  }

  # --- 7. manifest e verifica ---------------------------------------------------------------------

  Write-Passo 'Impronta schema e manifest'
  Pulisci-Stage $magazzinoStage
  $motoreStage = Join-Path $magazzinoStage 'script\pacchetto.py'
  $schema = (& $pythonBuild -B $motoreStage schema $magazzinoStage 2>$null | Out-String).Trim()
  if ($LASTEXITCODE -ne 0 -or -not $schema) {
    Write-Host 'Impossibile calcolare l''impronta dello schema dai modelli.' -ForegroundColor Red
    exit 1
  }
  Pulisci-Stage $magazzinoStage
  $null = Invoke-Riga -Programma $pythonBuild -Argomenti @('-B', $motoreStage, 'genera-manifest', $stage, $versione, $commit, $schema, $PythonTarget)
  if ($script:UltimoCodice -ne 0) {
    Write-Host 'Generazione del manifest fallita (file vietati nella cartella di lavoro?).' -ForegroundColor Red
    exit 1
  }
  $null = Invoke-Riga -Programma $pythonBuild -Argomenti @('-B', $motoreStage, 'verifica', $stage)
  if ($script:UltimoCodice -ne 0) {
    Write-Host 'Il pacchetto appena costruito NON supera la verifica: non distribuirlo.' -ForegroundColor Red
    exit 1
  }
  Write-Ok 'Manifest scritto e pacchetto verificato.'

  # --- 8. compressione ------------------------------------------------------------------------------

  Write-Passo 'Compressione'
  New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
  $zipFinale = Join-Path $OutputDir "magazzino-$versione.zip"
  if (Test-Path -LiteralPath $zipFinale) { Remove-Item -LiteralPath $zipFinale -Force }
  Compress-Archive -Path (Join-Path $stage '*') -DestinationPath $zipFinale -CompressionLevel Optimal
  $hash = (Get-FileHash -LiteralPath $zipFinale -Algorithm SHA256).Hash.ToLower()
  $fileHash = "$zipFinale.sha256"
  Set-Content -LiteralPath $fileHash -Value "$hash  $(Split-Path -Leaf $zipFinale)" -Encoding ascii
  $dimensioni = [math]::Round((Get-Item -LiteralPath $zipFinale).Length / 1MB, 1)

  Write-Host ''
  Write-Host 'PACCHETTO PRONTO' -ForegroundColor Green
  Write-Host "  File    : $zipFinale ($dimensioni MB)"
  Write-Host "  SHA-256 : $hash"
  Write-Host "  Hash in : $fileHash"
  Write-Host "  Versione: $versione"
  Write-Host ''
  Write-Host 'Trasporto: copia zip E file .sha256 su chiavetta o cartella di rete.'
  Write-Host 'Sul PC aziendale: estrai lo zip, poi installa_magazzino.bat (prima volta)'
  Write-Host 'oppure aggiorna_magazzino.bat (installazione esistente).'
  Write-Host ''
} finally {
  if (-not $TieniStage) {
    Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue
  } else {
    Write-Host "Cartella di lavoro conservata: $stage"
  }
}

exit 0
