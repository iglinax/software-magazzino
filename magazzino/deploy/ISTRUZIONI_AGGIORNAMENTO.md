# Installazione e aggiornamento senza GitHub (pacchetto locale)

Metodo di produzione per il PC aziendale: un **pacchetto zip
autosufficiente** costruito sul PC di casa, portato in azienda su
chiavetta o cartella di rete. Sul PC aziendale non servono Git,
account GitHub, Python, Node né mkcert installati a mano: il
pacchetto contiene codice, dipendenze (wheelhouse), installer
Python 3.12 e mkcert. Funziona anche senza Internet.

Il repository GitHub resta sul PC di casa come posto di sviluppo e
di backup del codice; può tornare **privato** senza influire sul
PC aziendale.

---

## 1. Costruire il pacchetto (PC di casa)

Prerequisiti sul PC di casa: repository pulito (tutto committato),
`.venv` del progetto presente (serve per scaricare le wheel),
Internet per scaricare wheel e installer Python.

```powershell
cd magazzino
.\script\crea_pacchetto.ps1
```

Risultato in `_archivio\pacchetti\`:

```
magazzino-AAAA.MM.GG-<commit>.zip
magazzino-AAAA.MM.GG-<commit>.zip.sha256
```

Cosa fa lo script:

1. verifica che il repository sia pulito e prende commit e data
   (versione `AAAA.MM.GG-<commit>`);
2. estrae il codice **dal commit** (non dalla cartella di lavoro),
   escludendo tutto ciò che è locale;
3. scarica le wheel di `requirements.lock` per Windows/Python 3.12
   in `wheels\`, più `setuptools`;
4. include l'installer ufficiale Python 3.12 in `runtime\` e
   `mkcert.exe` in `strumenti\` (se trovato nel PATH);
5. scrive `VERSION` e `manifest.json` con l'hash SHA-256 di ogni
   file, poi **verifica il pacchetto appena costruito**;
6. comprime lo zip e scrive il file `.sha256` a fianco.

Opzioni utili: `-DaWorktree` (prova dalla cartella di lavoro, mai
per produzione), `-SenzaRuntime`, `-SenzaMkcert`, `-SenzaWheels`
(solo prove di contenuto), `-OutputDir <cartella>`.

### requirements.lock

Le versioni bloccate stanno in `magazzino\requirements.lock`.
Per rigenerarle dall'ambiente di sviluppo (dopo aver aggiornato le
dipendenze in `.venv`):

```powershell
.venv\Scripts\python -m pip freeze | Where-Object { $_ -notmatch '^-e ' } |
  Set-Content requirements.lock -Encoding utf8
```

Poi fai commit di `requirements.lock` **prima** di creare il
pacchetto: il pacchetto si costruisce dal commit.

---

## 2. Trasporto e controllo di integrità

Copia **entrambi** i file (zip e `.sha256`) su chiavetta o cartella
di rete. Sul PC aziendale:

1. copia i due file in una cartella qualsiasi (es. `C:\Temp`);
2. controlla l'hash dello zip:

   ```powershell
   Get-FileHash .\magazzino-AAAA.MM.GG-xxxxxxx.zip -Algorithm SHA256
   ```

   Il valore deve coincidere con il contenuto del file `.sha256`;
3. estrai lo zip (tasto destro → *Estrai tutto*).

Altri controlli in qualsiasi momento, prima di installare:

```powershell
powershell -File .\verifica_pacchetto.ps1
```

---

## 3. Prima installazione (PC aziendale)

Doppio clic su **`installa_magazzino.bat`** alla radice del
pacchetto estratto. Windows chiederà privilegi di amministratore:
scegli *Sì*.

Lo script, in ordine:

1. verifica il pacchetto (manifest, hash, nessun file vietato);
2. trova Python 3.12 oppure installa in silenzio quello nel pacchetto;
3. copia il codice in `C:\SoftwareMagazzino\magazzino`;
4. crea `.venv` e installa le dipendenze **dalle wheel del pacchetto**
   (Internet è solo una riserva se le wheel non bastano);
5. copia `mkcert.exe` in `strumenti\`;
6. crea `.env` da `.env.example` e chiede il nome azienda;
7. genera i certificati HTTPS sul posto e apre la porta 8443;
8. crea il collegamento sul Desktop e l'**avvio automatico
   all'accensione del PC, senza finestra**: attività pianificata
   `Gestione Magazzino` (utente `SYSTEM`, `pythonw.exe`, parte anche
   senza login);
9. crea il database vuoto e avvia il server (senza finestra).

Poi: installa `certificati\rootCA.pem` sul telefono come certificato
CA (vedi `ISTRUZIONI_PC_AZIENDALE.md` sezione 6) e apri
`https://<IP-del-PC>:8443`. Imposta subito la password in
`/diagnostica`.

Dettagli completi (IP fisso, telefono, avvio automatico, backup):
`ISTRUZIONI_PC_AZIENDALE.md`.

---

## 4. Aggiornamento di un'installazione esistente

Doppio clic su **`aggiorna_magazzino.bat`** alla radice del pacchetto
nuovo estratto. Lo script:

1. verifica il pacchetto; si ferma se la versione è uguale o più
   vecchia di quella installata (rilanciarlo non fa danni);
2. ferma il server e fa un backup del database in `backup\`;
3. salva uno snapshot del codice attuale in
   `backup\codice-precedente-<data>` (per il rollback);
4. sostituisce **solo** codice e script: `.env`, `dati\`,
   `certificati\`, `backup\` e `.venv` restano intatti;
5. reinstalla le dipendenze dalle wheel del pacchetto;
6. allinea lo schema del database (`migra_schema.py`, non tocca
   le righe esistenti);
7. esegue i test automatici (smoke test);
8. configura/ripara l'avvio automatico all'accensione del PC, senza
   finestra (attività pianificata `Gestione Magazzino`: `SYSTEM`,
   `pythonw.exe`, anche senza login; vale anche per installazioni
   precedenti che avevano l'avvio all'accesso con la finestra);
9. riavvia il server senza finestra.

Se un passaggio fallisce dopo la copia, lo script **ripristina
codice e database precedenti**, riavvia la versione vecchia e
spiega il motivo. Lo snapshot resta in `backup\` per eventuali
ripristini manuali.

I nomi consueti `script\aggiorna.bat` / `script\aggiorna.ps1`
restano per abitudini: dentro un pacchetto rimandano a questo metodo;
in un'installazione storica copia del repository GitHub eseguono
l'aggiornamento con `git pull` e configurano l'avvio automatico
all'accensione (`installazione_pc_aziendale\aggiorna_da_github.ps1`).
Il metodo storico richiede accesso al repository su GitHub.

### Adozione di una vecchia installazione (clone Git)

Se sul PC aziendale esiste già `C:\SoftwareMagazzino` con `.git`,
il primo aggiornamento da pacchetto lo adotta: lascia dov'è tutto
ciò che è locale (`.env`, `dati\`, `certificati\`, `.venv\`) e
sostituisce il codice. Da quel momento la cartella `.git` non
serve più: può restare inattiva oppure essere cancellata dopo
aver verificato che tutto funzioni. Prima dell'adozione esegui
un backup manuale (`script\backup.bat`).

### Parametri utili

```powershell
powershell -File .\magazzino\script\aggiorna_pacchetto.ps1 -SenzaTest     # salta i test
powershell -File .\magazzino\script\aggiorna_pacchetto.ps1 -SenzaRiavvio  # non riavviare
powershell -File .\magazzino\script\aggiorna_pacchetto.ps1 -Forza         # ripara anche a parita' di versione
```

---

## 5. Struttura sul PC aziendale

```
C:\SoftwareMagazzino\
  magazzino\
    app\  script\  deploy\  tests\     <- sostituiti a ogni aggiornamento
    pyproject.toml  requirements.lock  VERSION
    .venv\                              <- creato sul posto, mai copiato
    .env                                <- creato all'installazione, poi conservato
    strumenti\mkcert.exe                <- copiato dal pacchetto
    dati\magazzino.db                   <- mai toccato se non dalla migrazione
    certificati\                        <- generati sul posto
    backup\                             <- backup database + snapshot del codice
```

Nel pacchetto non entrano mai: `.git`, `.venv`, `.env`, `dati\`,
`certificati\`, `backup\`, `node_modules`, `__pycache__`.

---

## 6. Se qualcosa non va

| Sintomo | Cosa fare |
|---|---|
| "Pacchetto non valido" alla verifica | Ricopia zip e `.sha256` (copia corrotta o file manomesso). Confronta l'hash con `Get-FileHash`. |
| "versione già installata" | Normale: quel pacchetto è già attivo. Per riprovare (riparazione) usa `-Forza`. |
| Aggiornamento fallito con rollback | Leggi il motivo a schermo. Correggi la causa (es. porta occupata, disco pieno) e rilancia. Database e codice vecchi sono già ripristinati. |
| Python non trovato | Il pacchetto senza runtime va ricostruito, oppure installa Python 3.12 a mano (spunta *Add python.exe to PATH*) e rilancia. |
| Dipendenze: ha usato Internet | Succede solo se le wheel non sono bastate (Python diverso dalla 3.12). Non è un problema, ma controlla che il server sia quello giusto. |
| Certificati non generati | mkcert deve esserci nel PATH o in `strumenti\`. Rifai i certificati con `script\prepara_certificati.bat` come amministratore (vedi guida PC aziendale, sezione 4). |
| Telefono non si collega dopo aggiornamento | I certificati non si rigenerano da soli: se l'IP è cambiato rifali (sezione 4 della guida PC aziendale). |
| L'avvio automatico non parte al riavvio | Apri PowerShell come amministratore e lancia `magazzino\script\avvio_automatico.bat` (oppure `powershell -File .\magazzino\script\avvio_automatico.ps1`): ricrea l'attività `Gestione Magazzino`. |

---

## 7. Repository privato (solo dopo il primo pacchetto provato)

L'ordine conta: costruisci e prova almeno un pacchetto (installazione
e aggiornamento) **prima** di cambiare la visibilità. Il PC di casa
non è influenzato dal cambio.

```powershell
gh repo edit iglinax/software-magazzino --visibility private
gh repo view iglinax/software-magazzino --json visibility,isPrivate
# atteso: {"isPrivate":true,"visibility":"PRIVATE"}
```

Verifiche: una chiamata non autenticata a
`https://api.github.com/repos/iglinax/software-magazzino` deve dare
404; sul PC di casa `git fetch origin` e `git push --dry-run origin
master` continuano a funzionare con le credenziali esistenti.
Sul PC aziendale non cambia nulla: non usa GitHub.

Nota: il vecchio metodo di installazione guidata
(`installazione_pc_aziendale\01`–`04` e il vecchio `aggiorna.bat`)
scaricava da GitHub e **non funziona più** con repository privato.
È conservato solo come riferimento storico.

---

## 8. Fase 2 prevista: installer .exe (Inno Setup)

Quando il pacchetto zip sarà collaudato, potrà essere incapsulato
da Inno Setup in `MagazzinoSetup-<versione>.exe` (installazione) e
`MagazzinoUpdate-<versione>.exe` (aggiornamento) con la stessa
logica. Bozza dello script: `deploy\magazzino.iss`. L'exe non
firmato fa comparire l'avviso SmartScreen "Windows ha protetto il
PC": *Ulteriori informazioni → Esegui comunque*. Per uso interno
va bene.
