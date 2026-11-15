# Stato del progetto — dove siamo e da dove ripartire

Documento di passaggio di consegne. **Leggere questo per primo.**

Aggiornato al 16/10/2026 · **Fase 1 completata**.

---

## 1. In una riga

Software standalone, in italiano, per gestire magazzino ricambi e sotto
assemblaggi di macchinari. Web app locale: un PC Windows fa da server, telefono
e PC si collegano via browser sulla rete locale. Nessun abbonamento, nessun
servizio esterno, i dati restano sull'azienda.

Utente unico. Magazzino unico. Solo pezzi singoli (niente unità di misura).

---

## 1-bis. Cosa c'è adesso

**Fase 0 e Fase 1 sono completate.** Il magazziniere può già, dal telefono,
scansionare un codice e registrare carichi e scarichi; l'amministrazione vede
lo storico, le giacenze e può annullare un documento sbagliato.

Da fare prima della Fase 2: **provare con le mani** lo scarico dal telefono e
verificare che l'anteprima sia leggibile mentre si sta in magazzino.

---

## 2. Dove si trovano le cose

| Cosa | Dove |
|---|---|
| Specifica completa (il documento di riferimento) | `../SPEC.md` |
| Istruzioni per il PC aziendale | `magazzino/deploy/ISTRUZIONI_PC_AZIENDALE.md` |
| Istruzioni di sviluppo | `magazzino/README.md` |
| Questo documento | `STATO.md` |
| Il codice | `magazzino/` |

Tutto dentro `magazzino/`: un solo progetto Python (FastAPI + Jinja2 + HTMX),
database SQLite in un file.

---

## 3. Stato: Fase 0 e Fase 1 completate

**Fatto e verificato:**

- schema del database (`oggetto`, `componente`, `movimento`, `movimento_riga`)
- motore delle distinte: esplosione ricorsiva, disponibilità calcolata con
  indicazione del componente limitante, controllo dei cicli
- anagrafica articoli: elenco con ricerca e filtri, dettaglio, creazione,
  modifica, eliminazione protetta
- editor distinte base, con somma delle quantità e spiegazione dei cicli
- foglio di prelievo stampabile A4, con espansione dei sotto assemblaggi
- **movimenti**: carico, scarico, montaggio, giustificazione, storno, forzatura
- **schermata di movimento da telefono**: scanner in modalità continua,
  anteprima dei pezzi scalati prima di confermare, ricerca a mano
- storico movimenti con filtri, stampa e annullamento
- dashboard con numeri del giorno e allarmi (forzature, assemblaggi non
  disponibili, sotto scorta minima, articoli senza barcode)
- **barra di navigazione apribile**: dashboard, scarico, carico e giacenze
  sempre in vista, tutto il resto in un menu (vedi §6); sulla dashboard il
  blocco "da sistemare" sta in fondo e si apre con la freccia
- report giacenze a schermo, stampabile, e **export CSV**
- server HTTPS con certificato locale, script per avvio, backup, ripristino e
  firewall
- **pagina `/diagnostica`**: verifica in loco della catena fotocamera
- 147 test automatici + `script/verifica_funzionale.py` (43 controlli su
  HTTPS reale) + `script/servizio_verifica.py`, che avvia il server da solo

**Validato sul dispositivo reale** (16/10/2026, Xiaomi Redmi 14C):

- la catena HTTPS con CA locale fa aprire la pagina dal telefono senza avvisi
- la fotocamera del telefono legge un codice a barre con il lettore **nativo**
- dal PC la pagina di diagnosi rileva correttamente l'assenza di webcam e non
  prova a fingere che funzioni

È la verifica che chiudeva il rischio principale del progetto: senza HTTPS la
lettura dal telefono sarebbe stata impossibile, e con essa buona parte della
Fase 1.

**Fase 3 — fatta il 19/10/2026.** Il modello macchina c'è ed è operativo:

- anagrafica dei modelli con la propria distinta base (tabelle `macchina` e
  `macchina_componente`)
- **verifica di disponibilità**: quanti pezzi mancano per costruire una
  macchina, e quale pezzo lo impedisce
- **scarico rapido** della macchina intera, con lo stesso blocco sulla
  giacenza insufficiente e la stessa forzatura esplicita di ogni scarico
- report "giacenze per macchina" e foglio A4 dei pezzi da prelevare

**Non ancora fatto:**

- **Fase 2** — montaggio assistito, procedure di inventario guidate, export
  Excel (oltre al CSV), storico dei soli movimenti per macchina
- **Fase 4 (facoltativa)** — etichette, ordini a fornitore, più utenti

**Una cosa da decidere prima della Fase 2:** l'importazione iniziale da Excel.
Oggi non esiste, e le giacenze si inseriscono a mano con i carichi. Quando
avrai il foglio, l'import dovrà **generare un movimento di carico** e non
scrivere il campo giacenza: vedi § 6.

---

## 4. Il modello di dominio, in breve

Tre livelli:

1. **PARTE** — il ricambio singolo, con giacenza propria e barcode.
2. **ASSEMBLAGGIO** — una distinta base (componenti con quantità). Due nature:
   - **fantasma** (`stoccato = false`): non sta a stock. Scaricarlo scala i
     componenti ricorsivamente. Ha una disponibilità *calcolata*.
   - **reale** (`stoccato = true`): esiste fisicamente. Si carica, si scarica,
     e si "monta" (scala i componenti e carica l'assemblaggio).
3. **MACCHINA** — non è un oggetto gestito a stock: non ha barcode, non ha
   giacenza, non si scansiona né si carica. È un **modello** con la propria
   distinta base, e serve a verificare che i pezzi ci siano prima di
   consegnare e a scaricarli tutti in un colpo solo (Fase 3).

Regole decise e **da non riaprire** senza parlare con l'utente:

- scaricare un assemblaggio **reale** scala **solo se stesso**, non i componenti
- comporre un assemblaggio in casa scala **tutte le parti singole**
- giacenza negativa: **blocco con forzatura esplicita**, i movimenti forzati
  restano tracciati e visibili in dashboard
- i movimenti sono **append-only**: si correggono con storni, non cancellando
- ogni riga di movimento registra **sia cosa l'utente ha chiesto** sia
  **l'effetto reale** sulle giacenze (esplosione della distinta)

### Il criterio che rende il registro coerente

In `movimento_riga` ci sono due livelli, e la distinzione è un solo campo:

- `riga_padre_id IS NULL` → **richiesta**: cosa ha scritto l'operatore.
  Non muove niente.
- `esplosione = True` → **effetto**: le uniche righe che spostano le giacenze.

Sommare solo le seconde. Il criterio è in un solo posto
(`movimenti._sono_effetto`) perché non possa divergere dal resto del modulo:
un doppio conteggio qui non darebbe errori, darebbe solo numeri sbagliati.

### Lo stock iniziale entra sempre da un movimento

`ricalcola_giacenze` ricostruisce le giacenze **unicamente dal registro**. Se
uno stock iniziale fosse scritto direttamente sul campo `oggetto.giacenza`,
andrebbe perso.

Quindi: l'importazione dei dati iniziali dovrà generare un movimento di carico,
come già fa `script/carica_esempio.py`.

---

## 5. Decisioni tecniche prese, con il perché

Questa sezione è quella che non si ricava leggendo il codice.

### Web app locale, non app nativa

Un solo PC Windows ospita tutto; telefono e PC si collegano via browser.
Nessun hosting, nessun canone, i dati non escono dall'azienda.

### HTTPS è un requisito tecnico, non una scelta di sicurezza

I browser concedono la fotocamera (`getUserMedia`) **solo in contesto
sicuro**. Su `http://192.168.x.x:8443` dal telefono la fotocamera è bloccata
**senza mostrare nemmeno la richiesta di permesso**.

Soluzione adottata: **CA locale con mkcert**. mkcert installa la CA negli
archivi di fiducia di Windows (così il PC non mostra avvisi) e basta copiare
`rootCA.pem` sul telefono. Chrome su Android **onora i certificati installati
dall'utente**, quindi la strada è affidabile e non un workaround.

Alternativa tenuta in serbo (Piano B, da attivare solo se serve): app nativa
Android con ML Kit, che usa la fotocamera senza richiedere HTTPS.

### Lettura codici a barre: tre livelli con degradazione automatica

| Livello | Tecnologia | Dove |
|---|---|---|
| 1 | `BarcodeDetector` nativo | Chrome **Android** (richiede Google Play Services) |
| 2 | **ZXing in WASM** (336 KB, `app/static/js/zxing.min.js`) | **Chrome Windows** — l nativo **non esiste** lì |
| 3 | inserimento manuale | sempre, ovunque |

Il codice è in `app/static/js/lettore-barcode.js` ed è **già pronto e
riutilizzabile** in Fase 1. Il livello 3 non è un ripiego: è la garanzia che
in magazzino non ci si trovi mai davanti un articolo non identificabile.

### Telefono di riferimento: Xiaomi Redmi 14C (Android 14, HyperOS)

Tre cose specifiche, tutte scoperte verificando:

1. **Android non installa un certificato CA se il telefono non ha un blocco
   schermo.** Serve un PIN/password/pattern. Errore fuorviante se manca.
2. **Disattivare il risparmio batteria per Chrome.** HyperOS congela Chrome in
   background: il telefono sembra bloccato proprio mentre si lavora in
   magazzino.
3. **Schermo 720×1640 con 450 nit.** Da qui l'interfaccia ad alto contrasto,
   bersagli grandi (minimo 48px) e riquadro fotocamera ampio.

### Stack: HTMX + Tailwind, CSS compilato e committato

Python unico, nessuna catena di build in produzione. Il CSS in
`app/static/css/app.css` è **generato** e committato: Node serve solo in
sviluppo (`npm run css`). htmx è in locale, niente CDN: il PC può essere senza
internet.

### Percorsi in `.env` risolti relativi alla cartella progetto

Così `.env` e i file `.bat` funzionano indipendentemente dalla directory da cui
parte il server.

### I blocchi richiudibili stanno in un modulo solo
Un bottone con la freccina che apre e chiude una sezione serve in più posti:
"perche' entra" nella schermata di movimento, "da sistemare" sulla dashboard.
Il comportamento sta in `app/static/js/richiudibile.js` (`Richiudibile.collega`),
non in ogni pagina: una sola implementazione, un solo posto da correggere.

Lo stato iniziale lo decide il template (l'attributo `hidden` sulla sezione) e
il bottone si mette d'accordo: `aria-expanded` dice la verità anche quando la
sezione parte chiusa.

### La macchina è un modello, non un oggetto

La macchina **non sta nella tabella `oggetto`**: non ha barcode, non ha
giacenza, non si scansiona e non si carica. Se fosse un oggetto, si
porterebbe dietro un sacco di complicazioni inutili (il check del barcode
unico, la scelta se sia un assemblaggio reale o fantasma, la domanda "ma
questa roba la scanno?").

Stanno invece in due tabelle proprie, `macchina` e `macchina_componente`, e
la sua distinta ha la stessa forma di quella di un assemblaggio. Per questo
l'esplosione è la stessa identica meccanica: `esplodi_righe` in
`servizi/distinte.py` riceve le righe da fuori invece di leggerle dalla
distinta di un oggetto.

**Lezione:** un terzo livello che non è stock non deve passare dal tavolo
del primo. Ha regole diverse — e regole diverse vanno in tabelle diverse.

---

## 6. Bug trovati e lezioni (non ripeterli)

### Il controllo dei cicli aveva gli argomenti invertiti

`contiene(radice, bersaglio)` chiedeva "il bersaglio sta sotto la radice",
mentre la domanda utile è "**il padre** sta sotto **il figlio**?". Con i due
argomenti scambiati veniva vietato di sommare la quantità di un componente già
presente nella distinta.

Sintomo subdolo: la riga sparisce dopo l'aggiunta e l'utente la riaggiunge
credendo che non sia andata. Corretto in `app/routes/oggetti.py` (route
aggiungi e cerca) e documentato nel docstring di `contiene`.

**Lezione:** la semantica di una funzione va espressa nel nome e nei test, non
solo nella logica interna.

### Le collection in cache mostravano il vecchio stato

Dopo aver aggiunto un componente, il template mostrava ancora la lista di
prima: `componenti` era già stato caricato con `selectinload`. Serve
`sessione.expire(padre, ["componenti"])` prima di rendere.

**Lezione:** in SQLAlchemy, invalidare esplicitamente le relazioni dopo una
scrittura se il template le rende.

### Lo script per gli accenti ha rotto il codice — due volte

Il testo italiano era stato scritto senza accenti. Uno script di sostituzione
testuale l'ha corretto e ha **rotto il progetto**:

- ha trasformato `quantita` in `quantità` dentro nomi di attributi, parametri e
  **nomi di campi di form**: il modulo smetteva di trovare il proprio campo e
  rispondeva a zero righe **senza alcun errore**;
- una versione successiva, basata su `tokenize`, ha **duplicato ogni
  docstring** su più righe e reso il file non valido.

Entrambe le riparate, i test hanno trovato tutto.

**Lezione, ora scritta nel codice:** `script/accenta_prosa.py` tocca **solo i
token COMMENT**. In questo progetto una stringa non è mai solo prosa: è nomi
di campi, chiavi di dizionario e URL. Le stringhe di prosa vanno corrette a
mano: sono poche.

### `-ip-to-lan` non esiste in mkcert 1.4.4

Lo script dei certificati sarebbe fallito al primo tentativo sul PC aziendale.
Gli IP si passano come argomenti normali.

### mkcert scrive su stderr, PowerShell lo tratta come errore

Con `ErrorActionPreference = 'Stop'` lo script si interrompeva. Risolto con
`Invoke-Mkcert`, che intercetta i messaggi e giudica sul codice di uscita.

### L'ExecutionPolicy di PowerShell blocca gli .ps1

Su Windows con policy predefinita, eseguire uno `.ps1` è bloccato. Tutti gli
script hanno quindi un wrapper `.bat` che usa `-ExecutionPolicy Bypass` e, per
il firewall, si auto-eleva chiedendo i permessi.

### Il JavaScript non è coperto dai test — ora lo è

`lettore-barcode.js` aveva i metodi (`analizza`, `scegli`, `avvia`) scritti
**fuori da qualsiasi oggetto**: non era JavaScript valido. Il browser lo
scartava in silenzio e la pagina `/diagnostica` restava ferma su "controllo in
corso", senza fotocamera e senza chiedere permessi.

**Nessuno dei 45 test Python se ne accorse**, perché verificano il server, non
il codice che gira nel browser. È il caso peggiore: la pagina sembrava
funzionare e non faceva nulla.

Ora ci sono due controlli nuovi:

- `tests/test_javascript.py` — fa girare `node --check` su ogni file `.js` e
  verifica che l'interfaccia pubblica di `lettore-barcode.js` sia quella che
  la pagina usa. Se Node non è installato, il controllo viene saltato: non
  deve mai far fallire la suite.
- `tests/test_modulo_lettore.py` — carica il modulo in un ambiente finto e
  verifica che si esponga e che scelga il livello giusto.

**Lezione generale:** un test che verifica il server non verifica il browser.
Ogni pezzo di codice che gira sul dispositivo va controllato per conto suo.

### Non cancellare il database mentre il server è aperto

Cancellando `dati\` con un server in esecuzione, il file WAL sopravvive e i
dati ricompaiono al riavvio: sembra che il database non si azzeri mai.

**Regola:** per l'azzeramento, **chiudere prima tutti i server**
(`script\backup.bat` e `script\ripristina.ps1` lo fanno già correttamente).
Verificare con:

```powershell
Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" |
  Where-Object { $_.CommandLine -like '*app.server*' }
```

Attenzione anche a non lasciare **due server** sullo stesso file: succede se si
avvia `app.server` più volte.

### La rotta statica era nascosta da quella col parametro

Il pulsante **"Nuovo ricambio"** non faceva nulla: rispondeva `422 Unprocessable
Entity`. Il motivo era l'ordine di dichiarazione in `app/routes/oggetti.py`.

FastAPI abbina le rotte **in ordine di dichiarazione**. `/oggetti/{oggetto_id}`
era dichiarato **prima** di `/oggetti/nuovo`, quindi la rotta col parametro
intero catturava anche la parola `nuovo` e provava a convertirla in `int`,
fallendo.

Sintomo subdolo: la pagina di dettaglio di un articolo esistente funzionava
(il parametro è un numero), l'errore si vedeva solo sul pulsante "nuovo".

Corretto spostando `/oggetti/nuovo` **prima** di `/oggetti/{oggetto_id}`, con
un commento nel codice che spiega perché l'ordine lì è obbligatorio.

Mentre ci sono, il pulsante "Nuovo assemblaggio" portava a
`/oggetti?tipo=ASSEMBLAGGIO`, cioè alla lista filtrata: non creava nulla.
Ora apre il form di creazione con il tipo già impostato.

**Lezione:** le rotte statiche (`/nuovo`) vanno dichiarate **prima** di quelle
con un parametro di percorso (`/{id}`). Se l'ordine è sbagliato la rotta
parametrizzata le fagocita e risponde 422. Vale per ogni modulo, non solo per
gli articoli.

### Un nome Python dentro un file JavaScript

Il pulsante **"Conferma"** della schermata di movimento non faceva niente:
nessuna richiesta partiva, nessun messaggio compariva, la giacenza non
cambiava. Il colpevole era una parola.

In `app/static/js/movimenti.js` la variabile si chiama `tipoPagina`, ma in tre
punti era usata `tipo_pagina` — il nome con cui il campo si chiama nel
Python. `tipo_pagina` non esisteva in JavaScript, quindi:

- `aggiornaAnteprima()` moriva con `ReferenceError` e l'anteprima non si
  aggiornava mai;
- `conferma()` moriva **prima** di costruire la richiesta: il click non
  mandava niente al server.

Il peggiore: dentro una funzione `async` un errore diventa una promise
rigettata, e una promise rigettata che nessuno ascolta **scompare**. Non un
messaggio, non un log: niente. È il caso peggiore, perché la pagina sembrava
funzionare e non faceva nulla — lo stesso morbo del `lettore-barcode.js`
 (§6, "Il JavaScript non è coperto dai test").

Nello stesso file anche `riga.etichettaTipo` non coincideva con il campo
dell'API `etichetta_tipo`: l'etichetta del tipo restava vuota in ogni riga
del carrello.

Corretto, e coperto per sempre da `tests/test_modulo_movimenti.py`: il file
viene fatto girare davvero in un DOM finto (costruito leggendo gli `id` dal
template) e si ricostruisce il percorso dell'operatore — cerca, aggiunge,
preme "Conferma" — verificando che le richieste escano davvero.

**Lezione:** un `ReferenceError` dentro una funzione `async` è **invisibile**.
Le promise rigettate vanno intercettate (`catch`, `unhandledRejection`), e il
codice che gira nel browser va provato **come nel browser**, non con
`node --check` che controlla solo la sintassi.

### Il browser tiene in cache il CSS e il JavaScript

Dopo un aggiornamento il telefono continuava a eseguire il file vecchio:
sembrava che la correzione non fosse stata fatta. Il CSS e i JavaScript
statici ora si richiedono con `?v=<firma>` (`app/config.py`,
`versione_static`), dove la firma è la data di modifica più recente dei file
in `app/static`.

**Lezione:** senza una firma nell'URL, ogni aggiornamento degli asset statici
richiede una ricarica manuale della pagina — e su un telefono in magazzino
questo non è accettabile.

### Un campo che si auto-regola deve essere visibile quando si misura

I campi "riferimento" e "note" crescono da soli col testo, ma la loro altezza
si misura sul DOM: un campo dentro una sezione chiusa (`display: none`) ha
altezza **zero**. Misurandolo all'avvio, il campo restava alto 4 pixel.

Corretto misurando solo quando il campo è a schermo (`offsetParent`), e
richiamando la misura quando la sezione che lo contiene viene aperta.

**Lezione:** `scrollHeight` di un elemento nascosto non è "piccolo", è
**inesistente**. Prima di misurare, accertarsi che l'elemento sia a schermo.

### La barra in alto sul telefono era tagliata

Sulla barra di navigazione c'erano sette voci in fila. Sul Redmi 14C (360 px
di larghezza utile) non ci stanno: la barra usciva dal lato destro e metà
delle voci finiva **fuori schermo**, senza che si capisse che esistevano.

Ora la barra tiene le quattro operazioni del magazziniere — **dashboard,
scarico, carico, giacenze** — e il resto sta in un menu apribile con la
freccia: storico, articoli, diagnosi. Il menu si chiude cliccando fuori o
premendo Esc.

La voce "Magazzino" è diventata **"Dashboard"**: era la prima voce della
barra, ora è la prima e sta lì, prima di scarico e carico.

Sul telefono il pulsante del menu mostra **solo l'icona**: con cinque voci
in fila, il testo "Menu" non ci stava e il pulsante finiva a capo, sballando
la barra.

**Lezione:** su una barra di navigazione da telefono non si mettono in fila
tutte le destinazioni. Le tre operazioni principali restano in vista, le
altre entrano in un menu. E una barra che scorrerebbe fuori schermo è un
difetto, non un dettaglio estetico: metà delle voci è come se non esistesse.

---

## 7. Comandi

```bash
# test
.venv\Scripts\python -m pytest -q

# server
script\avvia_server.bat

# verifica completa: avvia il server da solo, lo prova e lo chiude
.venv\Scripts\python script\servizio_verifica.py

# verifica contro un server gia' in ascolto (per esempio quello aperto dal .bat)
.venv\Scripts\python script\verifica_funzionale.py

# dati di esempio
.venv\Scripts\python script\carica_esempio.py

# CSS (solo sviluppo, serve Node)
npm install && npm run css
```

Il server all'avvio stampa l'indirizzo da digitare sul telefono.

`servizio_verifica.py` esiste perché lanciare il server in background da un
terminale non sempre funziona (sulla mia macchina il processo veniva chiuso
insieme alla shell): avviandolo in un thread dello stesso script la verifica
è sempre eseguibile e non lascia residui.

---

## 8. Cosa serve dall'utente, prima di andare avanti

1. ~~**Il verdetto della pagina `/diagnostica` sul Redmi 14C**~~ — **fatto:
   tutto funziona**, lettura nativa compresa. Il rischio principale del
   progetto è superato.
2. **Come si legge l'interfaccia in un magazzino davvero illuminato.** Sul
   telefono in mano si vede bene; resta da valutare con luce forte e a un metro
   di distanza. Se male, si aumenta il contrasto: è una modifica di CSS, non di
   logica.
3. **Come si comporta in mano la schermata di movimento.** Scanner in modalità
   continua, anteprima dei pezzi, quantità. Va provato fisicamente: è l'unica
   parte che non si può giudicare da uno screenshot.
4. **Il file Excel attuale**, quando sarà disponibile: è il blocco principale
   della Fase 2 e serve per calibrare il wizard di importazione iniziale.
5. **Se acquistare un lettore barcode USB** per il PC (30–80 €). Su questo PC
   non c'è webcam, quindi la via prevista sul PC è il lettore: si comporta come
   una tastiera e funziona su qualsiasi campo della web app, senza modifiche al
   software. La webcam resta un ripiego (ZXing), verificata solo in teoria
   perché qui non c'è una webcam da cui provare.

---

## 9. Come riprendere la Fase 2

Ordine consigliato:

1. **Importazione iniziale da Excel.** Wizard con mappatura delle colonne,
   anteprima degli errori e generazione di un **movimento di carico** per le
   giacenze iniziali (mai scrittura diretta del campo, vedi § 4). È la cosa
   che oggi manca di più e che ti farà risparmiare ore di digitazione.
2. **Inventario guidato.** Piano di conteggio stampabile, import del foglio
   compilato, generazione delle giustificazioni per le differenze. La
   `giustifica` esiste già nel servizio, manca solo la schermata.
3. **Export Excel** oltre al CSV (oggi c'è solo il CSV, che Excel apre
   correttamente con il separatore `;`).
4. **Modello macchina** (Fase 3): verifica di disponibilità e scarico rapido.
   È la stessa meccanica di esplosione ricorsiva già scritta, applicata un
   livello più in alto: a costo quasi nullo.

I test da scrivere per primi sono quelli sull'import: una riga con codice
duplicato, una quantità non numerica, e la verifica che l'import produca
movimenti e non tocchi il campo giacenza.
