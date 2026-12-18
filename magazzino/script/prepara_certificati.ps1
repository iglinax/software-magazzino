<#
.SYNOPSIS
  Genera una CA locale e il certificato HTTPS del server con mkcert.

.DESCRIPTION
  HTTPS non e' un'opzione: i browser concedono la fotocamera solo in
  "contesto sicuro", quindi senza certificato l'app non puo' scansionare
  i codici a barre dal telefono.

  mkcert crea una piccola autorita' di certificazione (CA) locale e la
  installa gia' negli archivi di fiducia di Windows, cosi' il PC non mostra
  avvisi. La stessa CA viene usata per firmare il certificato del server.
  Sul telefono basta installare il file rootCA.pem.

  mkcert e' gratuito e open source: https://github.com/FiloSottile/mkcert

.PARAMETRO IndirizzoIp
  Indirizzo IP del PC server sulla rete locale. Se non indicato viene
  dedotto automaticamente.

.EXAMPLE
  .\script\prepara_certificati.ps1
  .\script\prepara_certificati.ps1 -IndirizzoIp 192.168.1.50
#>
[CmdletBinding()]
param(
  [string]$IndirizzoIp
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$cartellaCert = Join-Path $root 'certificati'

function Write-Passo([string]$testo) {
  Write-Host ''
  Write-Host "==> $testo" -ForegroundColor Cyan
}

function Invoke-Mkcert {
  <#
    mkcert scrive ogni messaggio su stderr. PowerShell trasformerebbe quelle
    righe in oggetti ErrorRecord che, con ErrorActionPreference = 'Stop',
    interromperebbero lo script. Qui si intercettano e si stampano come testo
    normale; l'unico giudizio sull'esito resta il codice di uscita.
  #>
  param([Parameter(Mandatory)] [string[]]$Argomenti)

  $precedente = $ErrorActionPreference
  $ErrorActionPreference = 'SilentlyContinue'
  try {
    $output = & $script:MkcertExe @Argomenti 2>&1
    $codice = $LASTEXITCODE
  } finally {
    $ErrorActionPreference = $precedente
  }

  foreach ($riga in $output) {
    if ($riga -is [System.Management.Automation.ErrorRecord]) {
      Write-Host "  $($riga.Exception.Message)"
    } else {
      Write-Host "  $riga"
    }
  }

  return $codice
}

# --- mkcert -----------------------------------------------------------------

# mkcert si cerca in ordine: copia in strumenti\ (installazione da
# pacchetto), poi PATH di sistema.
$script:MkcertExe = $null
$mkcertLocale = Join-Path $root 'strumenti\mkcert.exe'
if (Test-Path -LiteralPath $mkcertLocale) {
  $script:MkcertExe = $mkcertLocale
} else {
  $mkcertPath = Get-Command mkcert -ErrorAction SilentlyContinue
  if ($mkcertPath) { $script:MkcertExe = $mkcertPath.Source }
}

if (-not $script:MkcertExe) {
  Write-Passo 'mkcert non trovato: installazione'
  Write-Host '  Scarica mkcert per Windows: https://github.com/FiloSottile/mkcert/releases'
  Write-Host '  Estrai il file e metti mkcert.exe in una cartella del PATH,'
  Write-Host '  oppure nella cartella strumenti\ di questo programma.'
  exit 1
}

if (-not $IndirizzoIp) {
  $IndirizzoIp = (
    Get-NetIPAddress -AddressFamily IPv4 |
      Where-Object { $_.IPAddress -notlike '127.*' -and $_.InterfaceAlias -notmatch 'Loopback|vEthernet|VMware|VirtualBox' } |
      Sort-Object -Property InterfaceIndex |
      Select-Object -First 1 -ExpandProperty IPAddress
  )
}

if (-not $IndirizzoIp) {
  throw 'Impossibile determinare l''indirizzo IP di rete. Passarlo a mano con -IndirizzoIp.'
}

Write-Host ''
Write-Host "  Indirizzo IP del server: $IndirizzoIp" -ForegroundColor Green

# --- installazione della CA -------------------------------------------------

Write-Passo 'Installazione della CA locale negli archivi di fiducia di Windows'
$codice = Invoke-Mkcert @('-install')
if ($codice -ne 0) {
  throw 'mkcert -install e'' fallito. Apri PowerShell come Amministratore e riprova.'
}

# --- generazione del certificato --------------------------------------------

New-Item -ItemType Directory -Path $cartellaCert -Force | Out-Null

$certificato = Join-Path $cartellaCert 'magazzino.pem'
$chiave = Join-Path $cartellaCert 'magazzino-key.pem'
$fileCA = Join-Path $cartellaCert 'rootCA.pem'

Write-Passo 'Generazione del certificato del server'
# Gli indirizzi IP si passano come argomenti normali: mkcert li inserisce tra i
# SAN del certificato. Senza questo Chrome sul telefono rifiuta la connessione.
$tailscaleIp = & tailscale ip -4 2>$null
if ($tailscaleIp) { $tailscaleIp = $tailscaleIp.Trim() }

$argsMkcert = @(
  '-cert-file', $certificato,
  '-key-file', $chiave,
  $IndirizzoIp, 'localhost', '127.0.0.1', "$env:COMPUTERNAME.local"
)
if ($tailscaleIp) {
  $argsMkcert += $tailscaleIp
}
$codice = Invoke-Mkcert $argsMkcert

if ($codice -ne 0) {
  throw 'Generazione del certificato fallita.'
}

if (-not (Test-Path $certificato) -or -not (Test-Path $chiave)) {
  throw 'mkcert ha restituito un codice di successo ma i file non esistono.'
}

# Il file da installare sul telefono
$cartellaCA = & $script:MkcertExe -CAROOT
if (-not $cartellaCA) { throw 'Impossibile trovare la CA di mkcert.' }
Copy-Item (Join-Path $cartellaCA 'rootCA.pem') $fileCA -Force

# --- riepilogo --------------------------------------------------------------

Write-Host ''
Write-Host '  CERTIFICATI PRONTI' -ForegroundColor Green
Write-Host ''
Write-Host "  Server :  $certificato"
Write-Host "  Chiave :  $chiave"
Write-Host ''
Write-Host '  File da copiare SUL TELEFONO (solo questo):'
Write-Host "    $fileCA"
Write-Host ''
Write-Host '  Sul telefono:'
Write-Host '    1. trasferisci rootCA.pem sul telefono'
Write-Host '    2. Impostazioni -> Sicurezza -> Altre impostazioni di sicurezza'
Write-Host '       -> Cifratura e credenziali -> Installa un certificato'
Write-Host '       -> scegli "Certificato CA" -> Installa comunque -> seleziona il file'
Write-Host '    3. verifica in "Credenziali attendibili", scheda USER'
Write-Host ''
Write-Host '  NON serve installare i file del server sul telefono: la CA basta.'
Write-Host ''
Write-Host '  Ora avvia il server con script\avvia_server.bat'
Write-Host ''

# salva l'IP per chi vorrebbe rigenerare il certificato in seguito
$fileConfig = Join-Path $cartellaCert 'ip-servizio.txt'
Set-Content -Path $fileConfig -Value $IndirizzoIp -Encoding utf8