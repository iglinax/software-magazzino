# Istruzioni per portare il software sul PC aziendale

> **Aggiornamento metodo (pacchetto locale).** Installazione e
> aggiornamenti sul PC aziendale avvengono con un **pacchetto zip**
> autosufficiente (codice + dipendenze + Python + mkcert), senza
> GitHub e senza strumenti preinstallati: doppio clic su
> `installa_magazzino.bat` (prima volta) o `aggiorna_magazzino.bat`
> (aggiornamenti). La procedura completa sta in
> [`ISTRUZIONI_AGGIORNAMENTO.md`](ISTRUZIONI_AGGIORNAMENTO.md).
> Le parti di questa guida su IP fisso, certificati, telefono,
> backup restano valide e invariate; l'avvio automatico (sezione 8)
> viene configurato come attività all'accensione senza finestra sia dal
> pacchetto (installazione/aggiornamento) sia dagli script storici di
> installazione/aggiornamento da GitHub; le sezioni che descrivono il
> download del codice dalla rete (sezioni 1, 3.1, 3.2 e 13) restano
> valide solo se usi quel metodo storico.

Guida completa, dalla copia dei file fino alla lettura dei codici a barre dal
telefono. Segui le sezioni in ordine: sono ~30 minuti di lavoro una volta sola.

---

## 0. In breve

| | |
|---|---|
| **Cosa serve** | Un PC Windows che resta acceso, con IP fisso sulla rete |
| **Cosa si installa** | Tutto dal pacchetto: codice, Python 3.12, dipendenze (wheelhouse) e `mkcert`. Niente da scaricare a mano |
| **Serve Node.js?** | No. Node serve solo in sviluppo, per ricompilare il CSS. Sul PC server non si installa |
| **Serve un account GitHub?** | No, mai: il PC aziendale non usa GitHub (il repository è privato; il pacchetto arriva via chiavetta o cartella di rete, vedi `ISTRUZIONI_AGGIORNAMENTO.md`) |
| **Costo** | Zero. Nessun abbonamento, nessun servizio esterno |
| **Dove finiscono i dati** | Solo in `dati\magazzino.db` sul PC server. Nessun passaggio in rete |

### I programmi da installare sul PC server

| Programma | Serve per | Come si installa |
|---|---|---|
| **Python 3.11+** | far girare il software | sezione 3.1 |
| **Git** | ricevere gli aggiornamenti da GitHub | `winget install Git.Git` |
| **mkcert** | i certificati HTTPS (senza, la fotocamera del telefono non funziona) | sezione 4.1 |
| **GitHub CLI** *oppure* un **token** | *solo* per pubblicare nuove versioni (`git push`) o contribuire; **non** serve per scaricare gli aggiornamenti | sezione 13 |

Tutti si installano con una riga di comando, senza pagare nulla. Sul PC server
di sola installazione bastano **Git** e **mkcert**; GitHub CLI è facoltativo:

```
winget install Git.Git
winget install FiloSottile.mkcert
winget install GitHub.cli
```

> Se il PC aziendale non ha mai avuto Git, la copia tramite chiavetta USB
> descritta nella sezione 1 resta valida: si puo' comunque installare il
> software a mano. Ma **senza Git non ci sono aggiornamenti automatici**:
> ogni nuova versione va ricopiata a mano. La sezione 13 spiega come si
> fa per non doverlo fare.

---

## 1. Cosa copiare sul PC aziendale

> **Nota.** Le sezioni che seguono descrivono l'installazione **copiando la
> cartella** (chiavetta USB, rete locale, pendrive). Va benissimo e resta
> il modo più semplice per una sola installazione.
>
> Se invece vuoi **aggiornare il software in automatico** quando esce una
> versione nuova, il PC server deve essere una **copia del repository
> GitHub**: il codice si scarica con `git pull` e le tabelle del database si
> aggiornano da sole. La procedura è in **sezione 13**. Il resto di questa
> guida vale identico: cambia solo da dove arrivano i file.

Copia **tutta** la cartella `magazzino` sul PC server. Puoi usare una chiavetta
USB, la rete locale o un pendrive: ~2 MB (il resto si ricrea con un comando).

```
magazzino/
  app/            il programma
  script/         avvio, certificati, backup
  tests/          i test automatici
  pyproject.toml  l'elenco delle dipendenze
  .env.example    da copiare in .env e personalizzare
```

**Da NON copiare** (si ricreano da soli):
- `.venv\` — l'ambiente Python, si rifà al passo 3
- `dati\` — il database, lo creiamo pulito sul PC aziendale
- `certificati\` — vedi: i certificati vanno generati sul PC server, non portati

> **Perché i certificati non si copiano:** sono legati a questo PC (indirizzo
> IP, nome computer) e alla sua CA. Vanno generati sul posto, al punto 4.

---

## 2. Sul PC server: IP fisso e niente sospensione

Il server deve essere sempre raggiungibile. Due impostazioni obbligatorie.

### 2.1 IP fisso

Il certificato HTTPS è valido solo per l'indirizzo IP cheave quando è stato
creato. Se l'IP cambiasse, Chrome sul telefono mostrerebbe ogni volta un avviso
di sicurezza.

Nel router di casa/ufficio cerca l'opzione **"prenotazione DHCP"**, **"DHCP
statico"** o **"IP fisso"**: indica il MAC address del PC e l'indirizzo da
assegnare (per esempio `192.168.1.50`).

Il MAC address si vede in *Impostazioni di rete → Stato → Indirizzo fisso (MAC)*.

### 2.2 Disattivare sospensione e ibernazione

Se il PC si sospende, il server smette di rispondere e in magazzino l'app
sembra "congelata".

*Impostazioni → Sistema → Risparmio energia → Schermo e sonno*
→ **quando è collegato all'alimentazione: mai** (schermo, sospensione, ibernazione).

Da riga di comando, se preferisci:

```
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
powercfg /change monitor-timeout-ac 0
```

---

## 3. Prima installazione: Python e dipendenze

### 3.1 Installare Python

- Scarica Python **3.11 o successivo** da <https://www.python.org/downloads/>
- In fase di installazione **spunta "Add python.exe to PATH"**.
- Verifica: apri il *Prompt dei comandi* e digita `python --version`.

### 3.2 Creare l'ambiente e installare il progetto

Apri il **Prompt dei comandi** nella cartella `magazzino` e digita:

```
python -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -e .
```

Deve durare un minuto circa. Non serve installare Node.js né altro.

### 3.3 Copiare la configurazione

```
copy .env.example .env
```

Apri `.env` con il Blocco Note e riempi:

```
NOME_AZIENDA=Nome della tua azienda
```

Lascia per ora `CONSENTI_HTTP=true`: ti permette di provare il programma dal
PC prima di occuparti dei certificati. **Tornerai a metterlo `false` al passo 4.**

---

## 4. Certificati: il passo che abilita la fotocamera

> **Perché serve.** I browser aprono la fotocamera solo su connessioni
> sicure (`https`). Su un indirizzo di rete locale in chiaro la fotocamera
> del telefono resta spenta, senza mostrare nemmeno la richiesta di permesso.
> Quindi HTTPS non è una scelta di sicurezza: è un requisito tecnico.

### 4.1 Installare mkcert (una volta)

Il modo più semplice, con un comando:

```
winget install FiloSottile.mkcert
```

Se `winget` non è disponibile, scarica a mano:

- Scarica `mkcert-v1.4.4-windows-amd64.exe` da
  <https://github.com/FiloSottile/mkcert/releases>
- Rinominalo in `mkcert.exe` e mettilo in una cartella comoda, per esempio
  `C:\Programmi\mkcert\`
- Aggiungi `C:\Programmi\mkcert` al PATH:
  *Impostazioni → Sistema → Informazioni di sistema → Impostazioni avanzate →
  Variabili d'ambiente → Modifica → Nuovo*

Verifica che sia andato bene:

```
mkcert -version
```

> **Attenzione:** `mkcert` va installato **solo sul PC server**, non sul
> telefono e non sugli altri PC. Crea una certificazione locale (una CA)
> che vale per questo PC: copiarla altrove non ha senso e la chiave
> privata non deve uscire dal computer che l'ha generata.

### 4.2 Generare i certificati

**Fai clic destro su `script\prepara_certificati.bat` → Esegui come
amministratore.**

Lo script:

1. rileva l'indirizzo IP del PC e lo mostra a schermo;
2. installa una piccola autorità di certificazione (CA) locale negli archivi
   di fiducia di Windows — da qui la necessità dei privilegi di amministratore;
3. genera in `certificati\` tre file:
   - `magazzino.pem` e `magazzino-key.pem` — il certificato del server
   - `rootCA.pem` — **l'unico da copiare sul telefono**
   - `ip-servizio.txt` — l'IP del PC, annotato per riferimento

L'IP mostrato a schermo è quello da usare sul telefono. Se il PC non è
collegato a una rete privata, l'indirizzo potrebbe non essere quello giusto:
in tal caso rilancia lo script con l'IP esplicito:

```
script\prepara_certificati.bat -IndirizzoIp 192.168.1.50
```

### 4.3 Riattivare HTTPS nel file .env

Nel `.env`, passa a `false`:

```
CONSENTI_HTTP=false
```

---

## 5. Avviare il server

Doppio clic su **`script\avvia_server.bat`**.

Si apre una finestra nera con l'indirizzo da usare:

```
  Gestione Magazzino in ascolto su

      https://192.168.1.50:8443      <- da digitare sul telefono
      https://localhost:8443         <- da aprire sul PC

  Fotocamera Android: ATTIVA
```

**Se la finestra si chiude subito**, apri il Prompt dei comandi nella cartella
`magazzino` e digita `.venv\Scripts\python -m app.server` per vedere
l'errore a schermo.

### 5.1 Prova dal PC

Apri Chrome su <https://localhost:8443>. Non deve comparire alcun avviso di
sicurezza: se compare, i certificati non sono stati installati correttamente.

---

## 6. Sul telefono: due passaggi

Il telefono di riferimento è un **Redmi 14C** (Android 14, HyperOS).

### 6.1 Primo prerequisito: blocco schermo

Android **non consente di installare un certificato se il telefono non ha un
blocco schermo**. Se non ce l'ha, impostane uno (PIN, password o pattern):
senza, l'installazione fallisce con un errore che non spiega la causa.

*Impostazioni → Password e sicurezza*

### 6.2 Installare la CA

1. Trasferisci `certificati\rootCA.pem` sul telefono (cavo USB, Bluetooth, o
   scaricalo da un link). Mettilo nella cartella **Download**.
2. *Impostazioni → Sicurezza → Altre impostazioni di sicurezza →
   Cifratura e credenziali → Installa un certificato*
   > HyperOS sposta e rinomina queste voci fra un aggiornamento e l'altro.
   > Se il percorso non corrisponde, cerca "certificato" direttamente nella
   > **barra di ricerca delle Impostazioni**: è il modo più rapido.
3. Scegli **"Certificato CA"** → "Installa comunque" → seleziona
   `rootCA.pem` dalla cartella Download.
4. Verifica: *Altre impostazioni di sicurezza → Credenziali attendibili →
   scheda **USER*** deve mostrare la CA.

**Non installare `magazzino.pem` e `magazzino-key.pem` sul telefono:** la CA
basta, e la chiave privata non deve mai uscire dal PC server.

### 6.3 Ottimizzazione batteria (importante su Xiaomi)

HyperOS può congelare Chrome in background. Il telefono sembra bloccato
proprio mentre si lavora in magazzino.

*Impostazioni → App → Chrome → Risparmio batteria → **Non limitare***

### 6.4 Aprire l'app

Su Chrome: `https://192.168.1.50:8443`

La prima volta comparirà il messaggio "La connessione non è privata": scegli
**Avanzate → Procedi comunque**. È normale: il certificato è firmato dalla CA
locale che hai appena installato, non da una autorità pubblica.

Poi, per averla sempre a portata di mano:

*Menu Chrome → Aggiungi a schermata Home* — comparirà l'icona dell'app.

---

## 7. Prova finale della fotocamera

Questa è la verifica che conta.

1. Apri l'app dal telefono.
2. Vai in **Anagrafica** e crea un articolo di prova, compilando il campo
   *Codice a barre*.
3. Nella schermata Anagrafica dovresti vedere l'indicatore **HTTPS** in alto a
   destra. Se dice "HTTP — fotocamera spenta", il server non sta usando i
   certificati.
4. Il pulsante di scansione con la fotocamera sarà attivo nella Fase 1: in
   Fase 0 gli articoli si scelgono a mano dalla ricerca. Per ora verifica che
   l'app si apra dal telefono e che le pagine si vedano bene.

---

## 8. Avvio automatico col PC

L'installazione e ogni aggiornamento creano (o riparano) da soli
l'attività pianificata **`Gestione Magazzino`**, sia con il pacchetto
locale (`installa_magazzino.bat` / `aggiorna_magazzino.bat`) sia con
gli script storici da GitHub (`installazione_pc_aziendale\03_installa_magazzino.bat`
e `script\aggiorna.bat` / `aggiorna.ps1`):

- parte **all'accensione** del PC, anche senza effettuare l'accesso;
- gira come **`SYSTEM`** con `pythonw.exe -m app.server` nella cartella
  dell'installazione;
- **non mostra nessuna finestra nera** di `cmd.exe`.

Non serve fare niente a mano. Per controllare o riparare l'avvio automatico
(per esempio su un'installazione vecchia), doppio clic su
`script\avvio_automatico.bat` e scegli *Sì* alla richiesta di privilegi;
lo script ricrea l'attività con gli stessi criteri. Da PowerShell come
amministratore vale anche:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File C:\SoftwareMagazzino\magazzino\script\avvio_automatico.ps1
```

Se vuoi vedere i messaggi del server (diagnosi), avvialo a mano con
`script\avvia_server.bat`: lì la finestra è voluta e mostra anche gli
eventuali errori. Il collegamento sul Desktop resta su questo `.bat`.

---

## 9. Backup

Il database è **un solo file**: `dati\magazzino.db`.

**Manuale:** doppio clic su `script\backup.bat` (chiude il server, copia il
file in `backup\magazzino-<data>.db`, lo riavvia). I backup più vecchi di 30
giorni vengono rimossi.

**Giornaliero automatico:** crea un'operazione pianificata come al punto 8,
con programma `...\script\backup.bat`, ogni giorno alle 19:00.

**Ripristino:** `script\ripristina.bat` mostra i backup disponibili;
`script\ripristina.bat ripristina backup\magazzino-2026-10-15_190000.db`
ripristina quello scelto. Il database attuale viene conservato con il
suffisso `.prima-del-ripristino`, quindi si può tornare indietro.

---

## 10. Se qualcosa non funziona

| Sintomo | Causa probabile | Cosa fare |
|---|---|---|
| Dalla webcam la fotocamera non parte | Server in HTTP | Controlla l'indicatore in alto a destra: deve dire HTTPS |
| Chrome dice "connessione non privata" | CA non installata sul telefono | Ripeti il punto 6.2 |
| Su Android 14 l'installazione della CA fallisce | Certificato senza blocco schermo | Imposta un PIN (punto 6.1) |
| Il telefono si blocca in magazzino | HyperOS congela Chrome | Disattiva il risparmio batteria (punto 6.3) |
| Il telefono non apre l'app dal Wi-Fi | Firewall Windows | vedi sotto |
| Avviso di sicurezza dopo un blackout | L'IP è cambiato | Rifai il punto 4.2 e reinstalla la CA |
| "Impossibile eliminare: ha giacenza" | Comportamento voluto | Un articolo usato non si cancella: si lascia |

### Apertura del firewall (una volta sola)

Se il telefono non si connette, apri il **Prompt dei comandi come
Amministratore** e digita:

```
netsh advfirewall firewall add rule name="Gestione Magazzino" dir=in action=allow protocol=TCP localport=8443
```

---

## 11. Promemoria per chi mette mano al PC

- Il PC **non deve mai andare in sospensione** né spegnersi.
- Se il PC viene **formattato o sostituito**, i certificati vanno rifatti
  (punto 4) e la CA reinstallata sul telefono.
- Se si cambia **router o rete**, rifare il punto 4.
- Il database (`dati\magazzino.db`) è **l'unico file da conservare** se
  dovesse succedere qualcosa: contiene tutto.

---

## 12. Prova a casa, prima di portarlo in azienda

Conviene fare una prova completa a casa: capire che cosa funziona e che cosa
no è molto più comodo con il telefono in mano, senza un magazzino in vista.
I passaggi sono gli stessi, ma senza la fretta.

### Cosa serve a casa

- il telefono (quello che userai davvero in magazzino)
- il PC e il telefono **sulla stessa rete Wi-Fi**
- il PC acceso e con la sospensione disattivata

### Procedura

1. Segui le sezioni 1, 2 e 3 (copia, IP fisso, Python e dipendenze).
   A casa l'IP del router cambia spesso: dopo averlo fissato, verifica
   che corrisponda ancora a quello stampato dallo script dei certificati.

2. Se il profilo di rete è impostato su **Pubblica**, il firewall bloccherà il
   telefono. Portalo su **Privata**:
   *Impostazioni → Rete e Internet → Wi-Fi → Proprietà della rete → Privata*
   In alternativa apri la porta con `script\apri_porta.bat`.

3. Genera i certificati e segui le sezioni da 4 a 6.

4. Avvia il server e apri dal telefono:
   `https://<IP-del-PC>:8443`

5. **Vai alla pagina `/diagnostica`.** Questa è la verifica che conta.

### La pagina di diagnosi

All'indirizzo `https://<IP>:8443/diagnostica` trovi una pagina di controllo
che accerta, uno per uno:

| Controllo | Cosa deve risultare |
|---|---|
| Contesto sicuro | Funziona |
| Server in HTTPS | Funziona |
| Certificato in uso | Funziona |
| Lettore di codici | ZXing (fallback) su PC, BarcodeDetector su Android |
| Fotocamera raggiungibile | Funziona, con il numero di fotocamere rilevate |
| Permesso concesso | Funziona |

Poi ci sono due prove vere: **avvia la fotocamera** e inquadra un codice a
barre, e **digita un codice** a mano per verificare che l'identificazione
funzioni anche senza fotocamera.

Se i sei controlli sono verdi, la parte più rischiosa del progetto è superata
e il resto è ordinaria amministrazione.

### Dati di esempio

Per vedere subito come funziona una distinta base senza dover digitare nulla:

```
.venv\Scripts\python script/carica_esempio.py
```

Crea il caso discusso in fase di analisi: `DEMO-TEL-001` è un assemblaggio
fantasma fatto di basamento ×1, esterno ×1, interno ×2; `DEMO-GRP-001` è un
assemblaggio reale. Serve a vedere l'elenco, la disponibilità calcolata e il
foglio di prelievo stampato.

---

## 13. Aggiornare il software (pacchetto locale) — sezione sostituita

> **Questa sezione descrive il metodo attuale.** Il testo storico
> che seguiva (download da GitHub con `git pull`) è superato:
> il repository è privato e il PC aziendale non accede a GitHub.
> Per costruire, trasportare e applicare un aggiornamento segui
> [`ISTRUZIONI_AGGIORNAMENTO.md`](ISTRUZIONI_AGGIORNAMENTO.md):
> in sintesi, sul PC di casa `script\crea_pacchetto.ps1`, poi sul
> PC aziendale doppio clic su `aggiorna_magazzino.bat` dalla
> radice del pacchetto estratto. I nomi `script\aggiorna.bat` /
> `aggiorna.ps1` rimandano già a questo metodo.

Il software si aggiorna da GitHub. Sul PC server, quando vuoi portare la
versione piu' recente:

```
script\aggiorna.bat
```

Lo script funziona solo se la cartella è una **copia del repository GitHub**
(cioè se contiene la cartella nascosta `.git`). Se il PC server è stato
installato copiando la cartella con la chiavetta USB, vedi sotto
*"Se il PC server non era una copia GitHub"*.

**Serve Git installato sul PC server.** Se non c'è:

```
winget install Git.Git
```

Poi riavvia il PC (o apri una nuova finestra di comando) e riprova.

Lo script, da solo:

1. controlla che git e l'ambiente Python siano al posto;
2. ferma il server;
3. fa una copia di sicurezza del database in `backup\`;
4. scarica la nuova versione (`git pull`);
5. reinstalla le dipendenze Python;
6. allinea il database al codice nuovo (aggiunge le colonne nuove, senza
   toccare i dati);
7. esegue i test automatici;
8. riavvia il server.

Se i test non passano il server **non** viene riavviato e resta attiva la
versione precedente: di solito basta leggere il messaggio di errore.

Il database `dati\magazzino.db` non e' dentro GitHub (e' escluso dal
controllo versione): gli aggiornamenti non sovrascrivono i tuoi dati.
Le copie di sicurezza restano in `backup\` e vengono pulite da sole
dopo 30 giorni.

**Se lo script non parte**, il motivo di solito e' la policy di esecuzione
di PowerShell. Il file `.bat` la aggira gia' da solo; se preferisci
lanciare lo script a mano:

```
powershell -NoProfile -ExecutionPolicy Bypass -File script\aggiorna.ps1
```

### Se il PC server non era una copia GitHub

La prima volta il PC server deve essere una copia del repository. Se
l'hai installato copiando la cartella a mano, rifai l'installazione
clonando:

```
git clone https://github.com/iglinax/software-magazzino.git SoftwareMagazzino
cd SoftwareMagazzino\magazzino
```

Il repository e' pubblico: **il clone iniziale e gli aggiornamenti successivi
non richiedono account GitHub, login, token o altre credenziali**. Serve solo
Git installato. Non e' necessario `gh auth login` né un Personal Access Token
per scaricare il software o per far funzionare `script\aggiorna.bat`.

> Le credenziali GitHub servono **solo** se devi **pubblicare** nuove versioni
> (`git push origin master` dal PC di sviluppo) o usare comandi `gh` che
> scrivono (issue/PR). Sul PC server di sola installazione non servono.

Poi segui le sezioni 3 e 4 di questa guida (ambiente Python, `.env`,
certificati). I file che restano fuori da GitHub e vanno rifatti sul posto
sono: `.venv\`, `dati\`, `certificati\` e `.env`.

**Nota sui certificati:** se l'indirizzo IP del PC server cambia, i
certificati HTTPS non valgono piu' e il telefono mostra avvisi di
sicurezza. Rigenerali con `script\prepara_certificati.bat` (serve `mkcert`,
installalo con `winget install FiloSottile.mkcert`).

### Se vuoi aggiornare in automatico

Il comando si puo' anche lanciare senza passare dal PC: si crea un'
operazione pianificata di Windows che esegue `script\aggiorna.bat` una
volta al giorno. Conviene farla in una fascia in cui il server non serve,
perche' durante l'aggiornamento resta fermo (tipicamente 1-2 minuti).

1. Apri **Task Scheduler** (Utilità di pianificazione) e scegli
   *Crea attività di base*.
2. *Generalità*: nome `Aggiorna Magazzino`, deseleziona *Esegui solo
   quando l'utente è connesso*.
3. *Trigger*: *Nuovo* → *Giornalmente*, scegli l'ora (per esempio le 5:30
   del mattino, quando il magazzino è chiuso).
4. *Azioni*: *Nuovo* → *Avvia un programma*, programma
   `C:\Programmi\SoftwareMagazzino\magazzino\script\aggiorna.bat`,
   *Avvia in*: la cartella `magazzino\script`.
5. *Condizioni*: togli *Avvia l'attività solo se il computer è collegato
   all'alimentazione*, altrimenti su un portatile l'aggiornamento salta.
6. *Impostazioni*: lascia abilitato *Se l'attività non viene avviata,
   pianificala per riavvii*.

Con la stessa finestra si puo' fare anche il **backup** del database ogni
notte, come al punto 8.

**Il PC server deve essere acceso e collegato alla rete** nelle ore in cui
l'operazione è pianificata: se è spento, l'aggiornamento semplicemente non
avviene e verrà rimesso in coda alla prima accensione successiva.

**Cosa succede a un aggiornamento automatico, in una riga:** il server si
ferma, viene fatto un backup del database, si scarica il codice nuovo, si
reinstallano le dipendenze, il database viene allineato al codice nuovo
**senza perdere i dati**, si eseguono i test e il server riparte. Se i test
falliscono il server **non** riparte e resta la versione precedente: si
vede dal PC, in `/diagnostica`, che il programma non risponde.

**Come si fa, in pratica.** Sul PC di sviluppo si pubblica la versione
nuova con tre comandi (il `git push` richiede l'accesso di scrittura su
GitHub, autenticato con `gh auth login` o un token; non riguarda il PC server):

```
git add -A
git commit -m "descrizione della modifica"
git push origin master
```

Sul PC server, il giorno dopo (o a mano con `script\aggiorna.bat`),
l'aggiornamento arriva da solo, senza credenziali.

Nessun passaggio di file, nessuna chiavetta USB, nessun rischio di
dimenticarsi di copiare una versione nuova.
