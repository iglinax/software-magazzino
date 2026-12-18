# Gestione Magazzino, Ricambi e Sotto Assemblaggi

Software per la gestione del magazzino ricambi: anagrafica articoli, distinte
base, movimenti di carico e scarico con lettura dei codici a barre da telefono.

Web app locale: un PC Windows fa da server, telefono e PC si collegano via
browser sulla rete locale. Nessun abbonamento, nessun servizio esterno, i
dati restano sull'azienda.

---

## Stato del progetto

**Fasi 0 e 1 completate.**

Fatto:

- schema del database e motore delle distinte (esplosione ricorsiva,
  disponibilità calcolata con componente limitante, blocco dei cicli)
- anagrafica articoli e editor delle distinte base
- movimenti: carico, scarico, montaggio, giustificazione, storno e forzatura
- schermata di movimento da telefono: scanner in modalità continua, anteprima
  dei pezzi scalati prima di confermare, ricerca a mano
- storico con filtri e annullamento, dashboard con allarmi, report giacenze
  stampabile ed export CSV
- server HTTPS con certificato locale (generato con mkcert)
- pagina `/diagnostica` di verifica della catena fotocamera
- 116 test automatici, più 43 controlli funzionali su HTTPS reale

Non ancora fatto:

- **Fase 2**: importazione iniziale da Excel, inventario guidato, export Excel
- **Fase 3**: modello macchina per la verifica di disponibilità
- **Fase 4 (facoltativa)**: etichette, ordini a fornitore, più utenti

La specifica completa è in [`../SPEC.md`](../SPEC.md), lo stato di lavoro e le
lezioni apprese in [`../STATO.md`](../STATO.md).

---

## Per iniziare

```bash
python -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -e .
copy .env.example .env
.venv\Scripts\python -m app.server
```

Poi apri <https://localhost:8443> (oppure `http://localhost:8443` se non hai
ancora i certificati).

Per il PC aziendale, le istruzioni passo passo sono in
[`deploy/ISTRUZIONI_PC_AZIENDALE.md`](deploy/ISTRUZIONI_PC_AZIENDALE.md).

---

## Comandi

| Comando | A cosa serve |
|---|---|
| `script\avvia_server.bat` | Avvia il server |
| `script\prepara_certificati.bat` | Genera i certificati HTTPS (serve per la fotocamera) |
| `script\apri_porta.bat` | Apre la porta 8443 nel firewall |
| `script\backup.bat` | Copia di sicurezza del database |
| `script\ripristina.bat` | Mostra i backup / ripristina |
| `script\avvio_automatico.bat` | Crea/ripara l'avvio automatico all'accensione (senza finestra) |
| `script\crea_pacchetto.ps1` | Costruisce il pacchetto zip offline per il PC aziendale (solo PC di sviluppo) |
| `script\installa_pacchetto.bat` | Prima installazione dal pacchetto estratto |
| `script\aggiorna_pacchetto.bat` | Aggiornamento da pacchetto (backup, snapshot, rollback) |
| `script\verifica_pacchetto.ps1` | Controlla integrità e contenuto di un pacchetto |
| `script\carica_esempio.py` | Crea un esempio di anagrafiche con distinte e stock |
| `.venv\Scripts\python -m pytest` | Esegue i test |
| `.venv\Scripts\python script\servizio_verifica.py` | Avvia il server da solo, lo verifica e lo chiude |
| `.venv\Scripts\python script\verifica_funzionale.py` | Verifica un server già in ascolto, con richieste reali |

---

## Verifica rapida

Avvia il server e apri **`/diagnostica`**: una pagina accerta, uno per uno,
che HTTPS sia attivo, che la fotocamera sia concessa e che il lettore di codici
sia disponibile. Dice anche quale lettore verrà usato su quel dispositivo
(nativo su Android, ZXing con webcam su PC, manuale sempre).

È il controllo da fare per primo sul dispositivo reale: se i sei test sono
verdi, la parte più rischiosa del progetto è superata.

---

## Struttura

```
app/
  config.py          impostazioni lette da .env
  database.py        collegamento SQLite (WAL) e sessioni
  server.py          avvio di uvicorn, con HTTPS se i certificati ci sono
  main.py            applicazione FastAPI
  modelli/           tabelle: oggetto, componente, movimento
  servizi/distinte.py  motore delle distinte: esplosione e disponibilità
  routes/            pagine web
  template/          modelli Jinja2
  static/            CSS compilato, htmx, manifest PWA
script/              avvio, certificati, backup, verifica
tests/               test automatici
deploy/              istruzioni per il PC aziendale
```

---

## Sviluppo

### Test

```bash
.venv\Scripts\python -m pytest -q
```

Coprono la logica delle distinte (esplosioni, disponibilità, controllo cicli)
e l'integrità delle pagine, inclusi i casi di errore che l'utente deve
vedere.

La verifica funzionale colpisce invece il server **davvero in esecuzione**,
passando da HTTPS come farà il telefono:

```bash
.venv\Scripts\python -m app.server
.venv\Scripts\python script/verifica_funzionale.py
```

### CSS

Il CSS è compilato in `app/static/css/app.css` e committato: in produzione
non serve Node.js, che serve solo in sviluppo.

```bash
npm install                      # una volta sola
npm run css                      # ricompila
npm run css:watch                # ricompila a ogni modifica
```

### Versioni e aggiornamenti

Il codice vive in un repository GitHub **privato**, usato solo dal PC
di sviluppo (commit, push, cronologia):

```bash
git add -A
git commit -m "descrizione breve della modifica"
git push origin master
```

Il PC aziendale **non usa GitHub**: riceve un pacchetto zip
autosufficiente costruito sul PC di sviluppo (codice dal commit,
wheelhouse, Python 3.12, mkcert), portato via chiavetta o cartella
di rete. Azienda: doppio clic su `installa_magazzino.bat` (prima
volta) o `aggiorna_magazzino.bat` (aggiornamenti, con backup,
snapshot e rollback automatico). Procedura completa, costruzione
e controllo hash: [`deploy/ISTRUZIONI_AGGIORNAMENTO.md`](deploy/ISTRUZIONI_AGGIORNAMENTO.md).
I dati del magazzino non vengono mai toccati dagli aggiornamenti:
`.env`, `dati\`, `certificati\` e `backup\` restano sul PC server.

### Accenti nel testo italiano

Il testo mostrato all'utente è in italiano con accenti.

`script/accenta_prosa.py` corregge **solo i commenti** del codice, non le
stringhe. Il motivo è preciso: in questo progetto le stringhe non sono solo
prosa, sono anche nomi di campi di form (`quantita`), chiavi di dizionario
(`disponibilita`) e frammenti di URL (`/distinta/quantita/1`). Accentarle
significa che il modulo smette di trovare il proprio campo e risponde a zero
righe, senza errori evidenti. Lo stesso vale per `quantita`, che è un
identificatore e non una parola.

```bash
.venv\Scripts\python script/accenta_prosa.py            # dry run
.venv\Scripts\python script/accenta_prosa.py --applica
```

I messaggi all'utente e i testi dei template vanno corretti a mano: sono
pochi e ogni sostituzione automatica rischierebbe di toccare una chiave.