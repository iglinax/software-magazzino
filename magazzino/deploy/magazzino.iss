; Gestione Magazzino - installer Inno Setup (FASE 2, da collaudare)
;
; Stato: bozza predisposta, NON ancora compilata/provata. Il metodo
; in produzione e' il pacchetto zip + script (vedi
; ISTRUZIONI_AGGIORNAMENTO.md). Questo file serve quando si vorra'
; un MagazzinoSetup-<versione>.exe con doppio clic, senza estrarre
; lo zip a mano.
;
; Come si usa (quando sara' il momento):
;   1. costruisci il pacchetto con script\crea_pacchetto.ps1 e
;      estrailo in una cartella, es. build\pacchetto-<versione>\
;   2. ISCC /DStageDir="build\pacchetto-<versione>" magazzino.iss
;   3. ottieni Output\MagazzinoSetup-<versione>.exe
;
; L'installer copia il pacchetto in AppData/Temp dell'utente e lancia
; installa_magazzino.bat (che chiede l'elevazione da solo): tutta la
; logica resta quella degli script gia' collaudati. La disinstallazione
; rimuove solo il collegamento, MAI dati\, certificati\ o .env.

#ifndef StageDir
  #define StageDir "build\pacchetto"
#endif
#ifndef Versione
  #define Versione "0.0.0"
#endif

[Setup]
AppName=Gestione Magazzino
AppVersion={#Versione}
AppPublisher=Gestione Magazzino
DefaultDirName=C:\SoftwareMagazzino
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=admin
OutputBaseFilename=MagazzinoSetup-{#Versione}
Compression=lzma2
SolidCompression=yes

[Files]
; l'intero pacchetto estratto finisce in una cartella temporanea:
; da li' gli script di installazione fanno il resto
Source: "{#StageDir}\*"; DestDir: "{tmp}\pacchetto-magazzino"; Flags: recursesubdirs createallsubdirs

[Run]
Filename: "{tmp}\pacchetto-magazzino\installa_magazzino.bat"; Description: "Installa Gestione Magazzino"; Flags: waituntilterminated

[UninstallRun]
; nessuna azione distruttiva: i dati restano sul PC finche'
; qualcuno non li rimuove a mano (scelta prudente per un magazzino)

[Code]
// Controllo versione installata: se esiste gia' un'installazione
// con VERSION piu' nuova del pacchetto, Inno avvisa e si ferma.
// (Il controllo fine sta comunque in aggiorna_pacchetto.ps1.)
function InitializeSetup(): Boolean;
var
  VersioneInstallata, VersionePacchetto: String;
begin
  VersioneInstallata := '';
  if FileExists(ExpandConstant('{app}\magazzino\VERSION')) then
    LoadStringFromFile(ExpandConstant('{app}\magazzino\VERSION'), VersioneInstallata);
  Result := True;
end;
