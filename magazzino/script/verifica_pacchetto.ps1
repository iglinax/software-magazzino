<#
.SYNOPSIS
  Verifica l'integrita' di un pacchetto di installazione prima di usarlo.

.DESCRIPTION
  Controlla, senza bisogno di Python:
    - che manifest.json e VERSION concordino;
    - che l'hash SHA-256 di ogni file coincida con il manifest;
    - che non ci siano file extra rispetto al manifest;
    - che non entrino nel pacchetto file locali o segreti (.env, dati,
      certificati, backup, ambienti Python);
    - che ci siano codice e wheelhouse.

  Codice di uscita 0 = pacchetto a posto. Diverso da 0 = fermarsi:
  non installare e non aggiornare con un pacchetto non verificato.

.PARAMETRO CartellaPacchetto
  Cartella del pacchetto gia' estratto. Se non indicato si usa la
  cartella due livelli sopra questo script (disposizione del pacchetto:
  <pacchetto>\magazzino\script\verifica_pacchetto.ps1).

.EXAMPLE
  .\script\verifica_pacchetto.ps1
.EXAMPLE
  .\script\verifica_pacchetto.ps1 -CartellaPacchetto C:\Temp\pacchetto
#>
[CmdletBinding()]
param(
  [string]$CartellaPacchetto
)

$ErrorActionPreference = 'Stop'

if (-not $CartellaPacchetto) {
  $CartellaPacchetto = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
}

$errori = New-Object System.Collections.Generic.List[string]

if (-not (Test-Path -LiteralPath $CartellaPacchetto -PathType Container)) {
  Write-Host "ERRORE: cartella pacchetto inesistente: $CartellaPacchetto" -ForegroundColor Red
  exit 1
}

$manifestPath = Join-Path $CartellaPacchetto 'manifest.json'
if (-not (Test-Path -LiteralPath $manifestPath)) {
  Write-Host "ERRORE: manca manifest.json in $CartellaPacchetto" -ForegroundColor Red
  exit 1
}

try {
  $manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
} catch {
  Write-Host "ERRORE: manifest.json illeggibile: $($_.Exception.Message)" -ForegroundColor Red
  exit 1
}

# VERSION deve concordare con il manifest
$versionePath = Join-Path $CartellaPacchetto 'VERSION'
if (-not (Test-Path -LiteralPath $versionePath)) {
  $errori.Add('manca il file VERSION alla radice del pacchetto')
} else {
  $versione = (Get-Content -LiteralPath $versionePath -Encoding UTF8 | Where-Object { $_ -match '\S' } | Select-Object -First 1)
  if ($versione -ne $manifest.versione) {
    $errori.Add("VERSION ($versione) e manifest.json ($($manifest.versione)) non concordano")
  }
}

$vietate = @('.git', '.venv', 'dati', 'certificati', 'backup', '__pycache__', 'node_modules', '.pytest_cache', '_archivio', 'feedback')
$blocchiVietati = New-Object System.Collections.Generic.List[string]

$presenti = @{}
Get-ChildItem -LiteralPath $CartellaPacchetto -Recurse -File | ForEach-Object {
  $rel = $_.FullName.Substring($CartellaPacchetto.Length).TrimStart('\', '/') -replace '\\', '/'
  if ($rel -eq 'manifest.json') { return }
  $presenti[$rel] = $_.FullName

  $parti = $rel -split '/'
  foreach ($parte in $parti) {
    if ($vietate -contains $parte) {
      $indice = [Array]::IndexOf($parti, $parte)
      $cartellaVietata = ($parti[0..$indice] -join '/') + '/'
      if (-not $blocchiVietati.Contains($cartellaVietata)) { $blocchiVietati.Add($cartellaVietata) }
      break
    }
  }
  if ($_.Name -eq '.env') {
    $errori.Add("file vietato nel pacchetto: $rel (.env contiene la configurazione locale)")
  }
  if ($_.Extension -eq '.pyc') {
    $errori.Add("file vietato nel pacchetto: $rel")
  }
}
foreach ($b in $blocchiVietati) {
  $errori.Add("file vietato nel pacchetto: $b")
}

$elencati = @{}
if ($manifest.file) {
  foreach ($prop in $manifest.file.PSObject.Properties) {
    $elencati[$prop.Name] = [string]$prop.Value
  }
}

foreach ($nome in $elencati.Keys) {
  if (-not $presenti.ContainsKey($nome)) {
    $errori.Add("file del manifest assente: $nome")
  } else {
    $hash = (Get-FileHash -LiteralPath $presenti[$nome] -Algorithm SHA256).Hash.ToLower()
    if ($hash -ne $elencati[$nome].ToLower()) {
      $errori.Add("hash diverso da manifest.json: $nome")
    }
  }
}
foreach ($nome in $presenti.Keys) {
  if (-not $elencati.ContainsKey($nome)) {
    $errori.Add("file non presente nel manifest: $nome")
  }
}

foreach ($necessario in @('magazzino\pyproject.toml', 'magazzino\script\pacchetto.py')) {
  if (-not (Test-Path -LiteralPath (Join-Path $CartellaPacchetto $necessario))) {
    $errori.Add("manca il file indispensabile: $($necessario -replace '\\','/')")
  }
}
if (-not (Test-Path -LiteralPath (Join-Path $CartellaPacchetto 'magazzino\app') -PathType Container)) {
  $errori.Add('manca la cartella del codice: magazzino/app')
}
$ruote = @(Get-ChildItem -LiteralPath (Join-Path $CartellaPacchetto 'wheels') -Filter '*.whl' -File -ErrorAction SilentlyContinue)
if ($ruote.Count -eq 0) {
  $errori.Add('manca la wheelhouse: wheels/ senza file .whl')
}

Write-Host ''
Write-Host 'VERIFICA PACCHETTO' -ForegroundColor White
Write-Host "  Cartella : $CartellaPacchetto"
Write-Host "  Versione : $($manifest.versione)"
Write-Host "  Commit   : $($manifest.commit)"
Write-Host "  File     : $($presenti.Count)"

if ($errori.Count -gt 0) {
  Write-Host ''
  foreach ($errore in $errori) {
    Write-Host "  ERRORE: $errore" -ForegroundColor Red
  }
  Write-Host ''
  Write-Host 'PACCHETTO NON VALIDO: non installare e non aggiornare con questa copia.' -ForegroundColor Red
  Write-Host 'Ricopia il pacchetto (chiavetta o cartella di rete) e riprova.' -ForegroundColor Red
  exit 1
}

Write-Host ''
Write-Host 'OK: pacchetto integro e completo.' -ForegroundColor Green
exit 0
