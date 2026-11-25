# SPEC — Software Gestione Magazzino, Ricambi e Sotto Assemblaggi

Versione 1.2 · 15/10/2026
Documento di specifica per la realizzazione dell'applicazione.

*Rev. 1.1 — fotocamera Android resa requisito irrinunciabile (HTTPS con CA locale), regole di scarico/montaggio degli assemblaggi reali e gestione della giacenza negativa definite, decisioni raccolte in § 9.*
*Rev. 1.2 — stack frontend confermato (HTMX), telefono di riferimento Redmi 14C con procedura di installazione CA specifica per HyperOS, modello macchina confermato in Fase 3. Tutte le decisioni di prodotto sono ora definite.*

---

## 1. Obiettivi e perimetro

### 1.1 Cosa deve risolvere

1. **Il magazziniere** deve poter leggere un codice a barre, identificare l'oggetto e aggiornare la giacenza in pochi secondi, senza tastiera e senza errori di digitazione.
2. **L'amministrazione** deve poter sapere, quando una macchina viene venduta, se tutte le parti e i sotto assemblaggi sono disponibili, e poi ridurre le giacenze quando la macchina viene assemblata e consegnata.
3. La **fonte dati unica** sostituisce l'Excel attuale, con la possibilità di esportare comunque un file di giacenze da condividere.

### 1.2 Cosa NON è in perimetro (fuori scopo esplicito)

- Multi-sede / multi-magazzino / multi-aziendale
- Gestione di magazzino depositato o comodato d'uso presso il cliente
- Unità di misura multiple (kg, metro, anno, litro): il sistema lavora **solo a singolo pezzo**
- Tracciamento di lotti, seriali, scadenze
- Tracciamento della macchina installata (matricola, cliente finale, assistenza)
- Collegamento a gestionale/fatturazione esterno (standalone)
- Creazione/stampa di etichette barcode
- Gestione di ordini a fornitore (aperte, data prevista di arrivo, arrivi parziali)
- Multi-utente con ruoli e permessi (l'utenza prevista è di fatto unidimensionale)

---

## 2. Architettura e piattaforma

### 2.1 Scelta: web app locale su PC Windows "server"

Un unico PC Windows, sempre acceso, ospita l'applicazione e il database. PC e smartphone si collegano via browser alla rete locale (Wi-Fi di stabilimento).

| Componente | Scelta |
|---|---|
| Server applicazione | PC Windows fisso, IP locale **fisso** (DHCP reservation sul router) |
| Backend | Python 3.12 + FastAPI, servito in **HTTPS** con certificato locale (vedi § 2.3) |
| Database | SQLite in modalità WAL — **un unico file** `magazzino.db` (backup banale) |
| Frontend | PWA ( Progressive Web App), una sola base di codice per PC e Android |
| Lettura codici | `BarcodeDetector` nativa su Android, fallback ZXing/WASM su PC, sempre inserimento manuale (vedi § 2.3) |
| Stampe | `window.print()` con CSS `@media print` → PDF o carta, nessuna dipendenza |
| Accesso da smartphone | Chrome su Android, installabile come app dalla home (manifest + service worker), fotocamera abilitata |

Nessun hosting esterno, nessun abbonamento, nessun Cloud. I dati restano fisicamente sull'azienda.

### 2.2 Stack frontend — DECIDIDO: HTMX

**Decisione confermata: HTMX.**

- Server-side rendering con FastAPI + Jinja2, Tailwind per il layout, un thin layer di JavaScript vanilla per lo scanner.
- **Un solo linguaggio lato server (Python)**, nessuna catena di build Node, nessun `npm install` per mettere in piedi o aggiornare il progetto.
- Il software resta manutenibile da qualunque sviluppatore Python, che è il vincolo reale per un software destinato a durare anni in una sola azienda.
- La complessità di stato delle schermate di movimento (scanner, lista in continuo, quantità) è contenuta: non richiede un framework SPA completo.

### 2.3 La fotocamera su Android: HTTPS con certificato locale (requisito irrinunciabile)

**Requisito dichiarato:** la lettura dei codici a barre tramite fotocamera **deve funzionare da Android**. Non è una feature opzionale.

#### Il vincolo tecnico

I browser concedono l'accesso alla fotocamera (`getUserMedia`) **solo in un "contesto sicuro"**: `https://` oppure `localhost`.
Uno smartphone Android che apre `http://192.168.1.50:8080` **non potrà usare la fotocamera**: il browser blocca la chiamata senza nemmeno mostrare la richiesta di permesso.

Di conseguenza **HTTPS è un requisito tecnico, non una scelta di sicurezza**: senza, l'app su Android è inutilizzabile.

#### La soluzione: certificato HTTPS locale (CA interna), senza costi e senza internet

**Chrome su Android accetta e onora i certificati installati dall'utente** (a differenza delle app native, che su Android 7+ ignorano le CA utente). Questo rende la strada del certificato locale affidabile, non un workaround fragile.

Procedura, una tantum, circa 15 minuti:

1. Sul PC server si genera una **CA locale** con **[mkcert](https://github.com/FiloSottile/mkcert)** (strumento gratuito, open source). mkcert installa automaticamente la CA anche negli archivi di fiducia di Windows, così il PC non mostra avvisi.
2. Con la stessa CA si emette un certificato per il server, includendo come SAN **l'indirizzo IP del PC** (es. `192.168.1.50`) — obbligatorio, altrimenti il telefono rifiuta la connessione.
3. Il file `rootCA.pem` viene trasferito sul telefono (via cavo USB, Bluetooth o scaricandolo da un link) e installato. Vedi la procedura specifica per il Redmi 14C qui sotto.
4. Il server passa ad ascoltare in HTTPS (porto 8443). L'app si apre da Chrome su `https://192.168.1.50:8443`.

**Requisito implicito già confermato:** l'IP del PC server **deve essere fisso** (DHCP reservation sul router). Se l'IP cambiasse, il certificato non corrisponderebbe più e il telefono mostrerebbe di nuovo un avviso di sicurezza.

**Nessun costo, nessun abbonamento, nessun servizio esterno, nessun passaggio di dati fuori dall'azienda.**

#### Procedura specifica per il Redmi 14C (Android 14 / HyperOS)

Il telefono di riferimento è un **Xiaomi Redmi 14C**, con Android 14 e HyperOS, dotato di Google Play Services (indispensabili per `BarcodeDetector`).

**Prerequisito obbligatorio, spesso ignorato:** Android **non permette di installare un certificato CA se il dispositivo non ha un blocco schermo** (PIN, pattern o password; lo "swipe" non è sufficiente). Senza, l'installazione fallisce silenziosamente o con un errore fuorviante. Prima di iniziare, impostare un PIN.

Percorso di installazione su HyperOS:

1. Scaricare il file `rootCA.pem` sul telefono.
2. *Impostazioni → Sicurezza → Altre impostazioni di sicurezza → Cifratura e credenziali → Installa un certificato → **Certificato CA*** → "Installa comunque" → scegliere il file.
   - *Nota:* HyperOS sposta e rinomina these voci fra un aggiornamento e l'altro. Se il percorso non corrisponde, cercare "certificato" direttamente nella **barra di ricerca delle Impostazioni**: è il modo più rapido e robusto.
3. Verifica: *Impostazioni → Sicurezza → Altre impostazioni di sicurezza → Credenziali attendibili → scheda **USER*** deve mostrare la CA installata.

**Secondo prerequisito, specifico di Xiaomi:** disattivare l'**ottimizzazione batteria** per Chrome
(*Impostazioni → App → Chrome → Risparmio batteria → Non limitare*) e abilitare l'**avvio automatico** seHyperOS lo richiede.
Se non lo si fa, HyperOS può congelare Chrome in background: il telefono si blocca apparentemente "congelato" mentre si è in magazzino, e si perde tempo a diagnosticare un problema che non esiste.

**Limite hardware da tenere presente:** lo schermo è un LCD da 6,88" ma solo **720×1640 px con luminosità di 450 nit**. Ne discendono due requisiti di progetto:
- il riquadro di ripresa della fotocamera deve essere grande e ad alto contrasto, con bordi marcati sul codice da leggere;
- l'interfaccia va disegnata con **contrasto elevato** (fondo scuro, testo chiaro), perché con 450 nit in un magazzino ben illuminato uno schema a colori chiari su bianco è difficile da leggere.

Se la lettura in magazzino si rivelasse faticosa per la luminosità dello schermo, è un ulteriore argomento a favore del lettore barcode hardware (§ 2.3, metodo su PC).

#### Piano B (da attivare solo se un dispositivo non collabora)

Se su un telefono specifico l'installazione della CA non funziona (accade su alcuni Android 14+ di produttori), esiste un'alternativa **più affidabile e senza alcuna configurazione sul telefono**: pubblicare la stessa web app dentro una **piccola app Android nativa** (contenitore Capacitor/Cordova) che usa lo **scanner ML Kit di Google**. In quel caso:

- la fotocamera è usata tramite API nativa di Android, che **non richiedono HTTPS** → il telefono si collega in HTTP semplice alla rete locale;
- l'affidabilità della lettura è massima (ML Kit è lo stesso motore di Google Lens, con lettura istantanea e messa a fuoco assistita);
- la base di codice resta condivisa: è la stessa web app, solo racchiusa.

Il Piano B comporta un passaggio in più di sviluppo (build Android) e si attiva **solo se necessario**, non a caldo.

> *Sul Redmi 14C il Piano B non dovrebbe servire:* il telefono è Android 14 con Google Play Services e HyperOS, che accetta l'installazione della CA utente. Il Piano B resta previsto per gli eventuali altri telefoni che dovessero entrare in uso.

#### Lettura su PC: il lettore barcode hardware è il metodo previsto
Su PC la webcam **non** è il metodo previsto: non esiste `BarcodeDetector` su Chrome Windows, e la webcam del PC è scomoda in magazzino. Il modo previsto è un **lettore barcode USB in modalità tastiera** (30–80 €), che digita il codice in qualsiasi campo della web app, senza modifiche al software. Se non se ne ha uno, i livelli 1–2 della tabella seguente restano comunque implementati come alternativa.

#### Lettura del codice: tre livelli, con degradazione automatica

Il software non deve mai trovarsi nella situazione di non poter identificare un articolo. La catena è:

| Livello | Tecnologia | Quando si usa | Piattaforma |
|---|---|---|---|
| **1. Nativo** | Web API `BarcodeDetector` | Sempre, se disponibile | **Chrome Android** (dal 83, richiede Google Play Services), Samsung Internet, WebView |
| **2. Fallback JS** | ZXing in WASM (~300 KB, caricato in modo pigro solo se il livello 1 manca) | Se `BarcodeDetector` non esiste | **PC** — dove non è disponibile — e telefoni senza Google Play Services |
| **3. Manuale** | Campo di testo per digitare/inoltrare il codice, sempre presente | Se la fotocamera è negata, non disponibile, o l'articolo non ha barcode | Tutte |

Formati supportati dai livelli 1 e 2: Code 128, EAN-13, EAN-8, UPC-A, UPC-E, Code 39, Code 93, ITF, Codabar, QR code. `BarcodeDetector.getSupportedFormats()` viene interrogato all'avvio per adattare il campo di ricerca ai formati realmente supportati dal dispositivo.

### 2.4 Preparazione del PC server (operativa)

- Assegnare **IP fisso** al PC tramite DHCP reservation sul router. *Requisito doppio: assicura che i client si connettano sempre allo stesso indirizzo e che il certificato HTTPS resti valido.*
- **Disattivare sospensione e ibernazione** nella configurazione energetica: se il PC dorme, il server non risponde. Impostazione da "Prestazioni → avanzate" o tramite `powercfg`. *(confermato: nessun problema)*
- Generare CA e certificato con **mkcert**, includendo l'IP del PC fra i SAN (§ 2.3).
- Esporre la porta HTTPS (es. 8443) nel firewall Windows, **solo per la rete privata**.
- Avvio automatico all'accensione del PC tramite **Operazioni pianificate** (all'avvio, con privilegi) che avvia il servizio.
- Il servizio gira in background senza finestra (`pythonw` / NSSM) per non esporre credenziali in chiaro su un PC condiviso dagli uffici.
- Documento di consegna: "come si apre il programma dal telefono", con i passi di installazione del certificato scritti in chiaro, perché l'operazione vada rifatta se si cambia telefono.

### 2.5 Backup

- **Backup tecnico:** copia del file `magazzino.db` (dopo checkpoint WAL) in una cartella datata, una volta al giorno, automatico. Il database è un file singolo: si può anche copiare a mano prima di un'operazione rischiosa.
- **Backup logico per l'utente:** export Excel/CSV di giacenze e movimenti, scaricabile e invibile via email — questo soddisfa la richiesta "esportare un file da condividere con altri".
- Ripristino = sostituire il file `.db` (procedura documentata in 30 secondi).

---

## 3. Modello dei dati

### 3.1 Due (tre) concetti chiave

**Articolo (PARTE)** — il ricambio singolo. Esiste fisicamente in magazzino, ha giacenza propria, è ciò che si legge col barcode. Esempio: `basamento`, `esterno`, `interno`, `vite M8x30`.

**Sotto assemblaggio (ASSEMBLAGGIO)** — un insieme definito da una **distinta base** (lista di componenti con quantità). Non viene usato per "contare", serve a scalare più pezzi con un'unica operazione. La distinta può contenere sia PARTE sia altri ASSEMBLAGGI (composizione annidata, qualunque profondità).

Il terzo livello — la **macchina completa** — non è un oggetto gestito a stock. È una descrizione: "n sotto assemblaggi, ognuno formato da x parti". Vedi § 7 ( Fase 3).

### 3.2 Tabella `oggetto` (unica per parti e assemblaggi)

Un'unica tabella per entrambi i tipi semplifica ricerca, scansione e movimenti.

| Campo | Tipo | Note |
|---|---|---|
| `id` | int PK | |
| `codice` | text UNIQUE | Codice interno, obbligatorio, non modificabile dopo i movimenti |
| `barcode` | text UNIQUE NULL | Codice letto dallo scanner. **Facoltativo**: esistono articoli senza barcode |
| `descrizione` | text | |
| `descrizione_lunga` | text NULL | |
| `tipo` | enum | `PARTE` \| `ASSEMBLAGGIO` |
| `stoccato` | bool | Solo per ASSEMBLAGGIO. `false` = "fantasma" (kit virtuale, mai a stock) |
| `attivo` | bool | Se `false` non compare nei picking ma resta nella storia |
| `giacenza` | int | Materializzata, aggiornata in transazione. Vedi § 3.4 |
| `scorta_minima` | int NULL | Per gli alert di dashboard (facoltativo) |
| `prezzo` | float NULL | Prezzo unitario di riferimento dell'articolo (facoltativo) |
| `fornitore` | text NULL | Nome del fornitore abituale (facoltativo) |
| `note` | text NULL | |
| `creato_il` / `aggiornato_il` | datetime | |

**Vincoli:**
- `stoccato = false` ⟹ non ammette carichi (mai giacenza propria).
- Un ASSEMBLAGGIO non può contenere sé stesso, né transitivamente (controllo cicli all'uso della gerarchia).
- `barcode` unico: due articoli non possono condividere lo stesso codice.

### 3.3 I due comportamenti degli assemblaggi (punto chiave del modello)

Gli assemblaggi sono di **due nature diverse**, ed è la ragione per cui il modello prevede il flag `stoccato`:

**A) Sotto assemblaggio FANTASMA (`stoccato = false`) — "scorciatoia di prelievo"**
Non esiste fisicamente in magazzino. È solo un modo rapido per scalare più pezzi diversi insieme.
- Non si carica mai.
- **Scaricarlo** scala **automaticamente e ricorsivamente** tutti i componenti secondo la distinta.
- Ha una **disponibilità teorica** calcolata = *minimo* fra i componenti (`giacenza_componente / quantità_richiesta`), con la ricorsione sugli assemblaggi fantasma annidati. Mostra anche **quale componente è il limitante**.
- Esempio: `telaio` = `basamento` ×1, `esterno` ×1, `interno` ×2 → scaricare 1 telaio scala 1 basamento, 1 esterno, 2 interni. La stessa cosa la fa un software gestionale, ma in un solo comando invece di 4.

**B) Sotto assemblaggio REALE (`stoccato = true`)**
Esiste fisicamente: o è acquistato pronto da un fornitore, o viene **saldato in casa** da pezzi di taglio laser ordinati.
- Può essere **caricato** (entra dalla porta con +N pezzi).
- Può essere **scaricato** (consumo per macchina venduta): **scala solo se stesso**, non i componenti.
- Può essere **montato** in casa: quando l'assemblaggio *A* viene composto, **tutte le parti singole che lo compongono vengono scalate dal magazzino** e l'assemblaggio *A* viene caricato come giacenza propria.
- La **distinta base resta comunque consultabile e stampabile** in ogni momento: serve per andare a prendere fisicamente i pezzi quando si monta *A*.

> *Decisione confermata:* lo scarico di un assemblaggio reale **non** esplode nei componenti. Il flag `esplode_su_scarico` **non serve** e viene rimosso dal modello: la semplificazione rende il sistema più prevedibile.

**Riepilogo dei tre modi in cui un assemblaggio reale esce dal magazzino:**

| Operazione | Effetto su giacenze | Quando si usa |
|---|---|---|
| **CARICO** | `telaio +N` | Arriva un telaio già pronto dal fornitore |
| **MONTAGGIO** | `basamento −1, esterno −1, interno −2, telaio +1` | L'azienda salda il telaio in casa usando i pezzi di magazzino |
| **SCARICO** | `telaio −N` | Il telaio viene usato per una macchina venduta |

In ogni caso, **la distinta base è sempre visibile a schermo e stampabile**, per poter fisicamente andare a prendere: `basamento ×1, esterno ×1, interno ×2`.

### 3.4 Giacenza: come viene calcolata e mantenuta

- Il **movimento è la verità** (registro append-only). La colonna `giacenza` è un valore materializzato, aggiornato nella stessa transazione del movimento: a una scala di qualche migliaio di righe l'impatto è trascurabile e i report diventano semplici e veloci.
- Funzione di manutenzione **"Ricalcola giacenze"** che ricalcola tutto dal registro dei movimenti: da usare se un utente modifica direttamente il database o in caso di sospetto di disallineamento.
- La giacenza degli assemblaggi fantasma non esiste: è sempre calcolata al momento della richiesta.

### 3.5 Tabella `componente` (distinta base)

| Campo | Tipo | Note |
|---|---|---|
| `id` | int PK | |
| `padre_id` | int FK → `oggetto` | Deve essere di tipo ASSEMBLAGGIO |
| `figlio_id` | int FK → `oggetto` | Qualsiasi tipo |
| `quantita` | int > 0 | |
| `posizione` | int | Ordine di prelievo nella distinta stampata |
| `note` | text NULL | |

UNIQUE su (`padre_id`, `figlio_id`): un componente non può comparire due volte nella stessa distinta (le quantità si sommano in un'unica riga).

### 3.6 Tabella `movimento` e `movimento_riga`

**`movimento`** — l'intestazione del documento di magazzino:

| Campo | Tipo | Note |
|---|---|---|
| `id` | int PK | |
| `data` | datetime | |
| `tipo` | enum | `CARICO` \| `SCARICO` \| `MONTAGGIO` \| `GIUSTIFICAZIONE` |
| `causale` | enum | Per i carichi: `ARRIVO_MERCE` \| `RITORNO_CLIENTE` |
| `riferimento` | text NULL | Testo libero: nome cliente, numero ordine, DDT |
| `note` | text NULL | |
| `origine` | enum | `MANUALE` \| `SCAN` \| `IMPORT` |
| `creato_il` | datetime | Timestamp (eqs. "chi", quando c'è un solo utente) |

**`movimento_riga`** — le righe, con una sola tabella auto-referenziata che registra **sia l'intento dell'utente sia l'effetto reale sulle giacenze**:

| Campo | Tipo | Note |
|---|---|---|
| `id` | int PK | |
| `movimento_id` | int FK | |
| `riga_padre_id` | int FK NULL | `NULL` = riga di primo livello (quello che l'utente ha scelto). Valorizzato = riga generata dall'esplosione |
| `oggetto_id` | int FK | |
| `quantita` | int (con segno) | Positivo = carico, negativo = scarico |
| `esplosione` | bool | `true` se generata automaticamente dalla distinta |

**Perché due livelli in una tabella sola:** quando l'utente scarica 1 `telaio`, la riga di primo livello dice `telaio −1` (cosa ha chiesto), le righe figlie dicono `basamento −1, esterno −1, interno −2` (cosa è successo davvero). Stampando il movimento si vedono entrambi, e in futuro si può risalire dall'effetto alla richiesta. Il registro delle giacenze si muove **solo** sulle righe effettive.

I movimenti non vengono mai modificati né cancellati (append-only). Le correzioni si fanno con **STORNO** (che genera un movimento inverso collegato all'originale) o con una **GIUSTIFICAZIONE** (rettifica di giacenza con causale obbligatoria).

### 3.7 Riepilogo entità

```
oggetto (PARTE | ASSEMBLAGGIO)
   ├── componente (padre_id -> oggetto, figlio_id -> oggetto)   [distinta base, annidabile]
   └── movimento_riga

movimento ──< movimento_riga ──> oggetto
   └── movimento_riga.riga_padre_id -> movimento_riga (auto-riferimento per l'esplosione)

macchina (modello, Fase 3)
   └── macchina_componente (macchina_id -> macchina, oggetto_id -> oggetto)   [distinta del modello]
```

**Nessuna entità "magazzino", "fornitore", "cliente", "utente"**: magazzino unico, fornitori/clienti sono testo libero, utente unico.

La **macchina** è l'unica eccezione, ed è voluta: non è un oggetto di
stock, quindi non ha giacenza, non ha barcode e non compare fra le righe di
movimento. Il suo scarico registra i pezzi che la compongono, come uno
scarico di assemblaggio fantasma.

---

## 4. Operazioni di magazzino

### 4.1 CARICO — ingresso merce

> Caso d'uso reale: "è arrivato un pacco, si aumenta la giacenza".

- Causale: `ARRIVO_MERCE` (ordine dal fornitore) o `RITORNO_CLIENTE` (reso). Per il rientro dal cliente la giacenza torna disponibile subito: non è previsto uno stato di quarantena/verifica.
- Modalità: scelta articoli con scanner (continuo, uno dopo l'altro) **oppure** ricerca e selezione multipla.
- Non esistono ordini a fornitore aperti: si registra solo l'ingresso effettivo.

### 4.2 SCARICO — uscita per vendita/consumo

- Modalità identica al carico.
- **Preventivo distinta automatico:** prima di confermare viene mostrato l'elenco dei componenti che verranno scalati, con la giacenza attuale di ciascuno. Se un componente non è sufficiente, l'operazione viene **bloccata** con messaggio esplicito su quale componente manca e di quanto.
- Su un assemblaggio fantasma lo scarico scala sempre i componenti; su uno reale scala se stesso ed eventualmente i componenti, secondo il flag (§ 3.3).

### 4.3 MONTAGGIO — costruzione di un assemblaggio reale in casa

> Caso d'uso reale: "vengono creati saldando pezzi di taglio laser che ordiniamo".

- Si sceglie l'assemblaggio e la quantità da montare.
- Il sistema mostra la distinta moltiplicata per la quantità, con verifica di disponibilità.
- Alla conferma genera **un unico movimento di tipo `MONTAGGIO`** con righe a segno misto: `basamento −1, esterno −1, interno −2, telaio +1`.
- Equivalente a: uno scarico dei componenti + un carico dell'assemblaggio, in un solo documento e con una sola verifica di disponibilità.

### 4.4 GIUSTIFICAZIONE — rettifica di giacenza

Correzione manuale dopo un conteggio fisico, con causale/testo **obbligatorio**. Tracciata come movimento a sé.

### 4.5 STORNO — annullamento di un movimento

Unico modo per correggere un errore senza toccare il registro. Genera un movimento inverso con gli stessi effetti di segno opposto, collegato all'originale. Lo storico mostra sempre entrambi, con badge "STORNO DI #123".

### 4.6 Giacenza negativa

**Decisione confermata: blocco con forzatura esplicita.**
Uno scarico che renderebbe la giacenza negativa viene **bloccato**, con messaggio esplicito che indica quale componente è insufficiente e di quanto. L'utente può forzare l'operazione con un pulsante dedicato ("Forza e registra"): il movimento viene comunque registrato, a giacenza negativa, e marcato come forzato, così la situazione resta visibile in dashboard e storico e non si perde nel tempo. La forzatura è utile anche in avvio del sistema, per allineare le giacenze a un conteggio reale in una sola operazione. I carichi possono sempre rendere positiva la giacenza: è la via corretta per i rientri e le correzioni.

*Questa scelta risponde anche all'esigenza espressa in fase di analisi: "se si prova a scaricare una macchina il software dà errore se mancano gli assemblaggi".*

---

## 5. Interfaccia utente

### 5.1 Navigazione

Applicazione web unica, **responsive**, con due layout:
- **Desktop (≥ 1024px):** barra laterale di navigazione fissa + area di lavoro ampia, tabelle dense, operazioni in blocco.
- **Smartphone:** navigazione a schede in basso, pulsanti grandi, anteprima a schermo intero dopo la scansione, campi grandi.

### 5.2 Schermate

#### Dashboard (PC e mobile)
- Totale articoli, valore indicativo (se i prezzi vengono aggiunti in futuro), movimenti di oggi.
- Dashboard: alert anche sui **movimenti forzati**, che non devono passare inosservati.
- Totale articoli, valore indicativo (se i prezzi vengono aggiunti in futuro), movimenti di oggi.
- Alert: articoli sotto scorta minima; assemblaggi fantasma non disponibili.
- Ultimi 10 movimenti.
- Su mobile: un solo grande pulsante **"SCAN"** in evidenza.

#### Schermata di movimento — Carico / Scarico (cuore dell'app, ottimizzata per smartphone)
1. **Modalità** selezionata in precedenza: Carico o Scarico (due grandi tab).
2. **Scanner**: inquadrare il codice → identificazione immediata dell'articolo. Al primo utilizzo su un telefono l'app chiede il permesso fotocamera con una spiegazione chiara; in caso di rifiuto il campo di inserimento manuale resta comunque utilizzabile.
3. **Scheda articolo a schermo intero**: descrizione, codice, **giacenza attuale in grande**, e se è un assemblaggio, l'elenco dei componenti con le quantità che verranno scalate.
4. **Azioni**: `+` e `−` con quantità rapida (1 / quantità in giacenza / tastiera numerica).
5. **Modalità continua**: dopo aver aggiunto l'articolo alla lista, si torna immediatamente allo scanner per il pezzo successivo — indispensabile per prelevare un intero assemblaggio in una sola passata.
6. Riepilogo in fondo alla lista, campo quantità, **Conferma** → messaggio di conferma breve.
7. Se la lista è vuota: pulsante **"Scegli articolo a mano"** → ricerca per descrizione/codice, utile per articoli senza barcode.
8. Blocco in conferma se qualche riga non è eseguibile, con indicazione della riga problematica e della quantità mancante. In quel caso è offerta la **forzatura** esplicita (§ 4.6).

#### Lista picking (con scelta multipla e quantità)
Ricerca per descrizione/codice, filtro per tipo e per stato; selezione multipla; assegnazione quantità; conferma. Utilissima dal PC per preparare un ordine grande.

#### Anagrafica articoli
- Elenco con ricerca e filtri; colonne codice, descrizione, tipo, barcode, giacenza (per gli assemblaggi fantasma: **disponibilità calcolata**, con indicazione del componente limitante).
- Dettaglio/creazione/modifica articolo.
- **Editor distinta base**: gestione dei componenti con quantità, visualizzazione ad albero espanso, anteprima del foglio di prelievo, pulsante **Stampa distinta**.
- Blocchi e avvisi: un assemblaggio non può contenere sé stesso; un barcode duplicato viene respinto.

#### Storico movimenti
Filtri per intervallo date, oggetto, tipo di movimento, testo del riferimento. Colonne: data, tipo, riga principale, q.tà, esito, riferimento. Dettaglio con tutte le righe (richieste ed effetti). **Stampa** ed **export**.

#### Inventario
Genera un **piano di conteggio**: data di riferimento, elenco degli articoli attivi stampabile con spazio per la quantità contata e la differenza. Import del foglio compilato → genera i movimenti di giustificazione delle differenze.

#### Report e stampe
- **Giacenze di magazzino** (articoli in giacenza, con assemblaggi e disponibilità calcolata)
- **Giacenze per macchina / per modello** (vedi Fase 3)
- **Distinta base di un assemblaggio** — foglio di prelievo stampabile
- **Storico movimenti** per periodo
- **Piano di inventario**
- Tutte le stampe ottimizzate A4, con logo/nome azienda in intestazione
- **Export Excel (.xlsx) e CSV** di ogni elenco, per condivisione

#### Importazione iniziale da Excel
Wizard guidato: caricamento del foglio → mappatura delle colonne (codice, descrizione, barcode, quantità, eventuale tipo) → anteprima degli errori (codici duplicati, righe non riconosciute) → importazione con generazione automatica del movimento di carico iniziale datato. Importabile più volte (es. per aggiornare le giacenze a inizio progetto).

#### Impostazioni / Backup
Dati azienda per le stampe; configurazione del comportamento su giacenza negativa; **backup manuale** e download del file `.db`; **ripristino**; **ricalcola giacenze**; informazioni di sistema.

### 5.3 Usabilità in magazzino (requisiti non funzionali chiave)

- **Nessuna conferma superflua:** le operazioni reversabili (carico/scarico) si confermano in modo rapido; l'utente non viene bloccato da modale ogni volta.
- **Feedback immediato:** ogni operazione confermata mostra esito e giacenza risultante per 2 secondi.
- **Anti-errore:** il barcode identifica l'oggetto, non serve digitare; il software rifiuta quantità non valide e giacenze insufficienti.
- **Nessun vicolo cieco nella scansione:** la catena `BarcodeDetector` → fallback JS → inserimento manuale (§ 2.3) garantisce che esista sempre un modo per identificare un articolo, anche senza fotocamera o senza permesso concesso.
- **Flessibilità in sala:** quantità rapida "tutto" (prelevare l'intera giacenza con un tocco), utile quando si sa che si consuma tutto.
- **Funzionamento anche senza rete:** se il telefono perde il Wi-Fi, il server non è raggiungibile. Le operazioni non vengono perse in silenzio: l'app mostra chiaramente che il server non è raggiungibile prima di permettere qualsiasi movimento (nessuna coda offline in v1: per un singolo magazzino con un solo server locale non vale la pena complicare).

---

## 6. Report e stampe — elenco definitivo

| # | Stampa | Contenuto | Quando |
|---|---|---|---|
| 1 | **Giacenze di magazzino** | Codice, descrizione, tipo, barcode, quantità a stock; per gli assemblaggi fantasma la disponibilità calcolata e il componente limitante | A richiesta, mensile |
| 2 | **Distinta base / foglio di prelievo** | Elenco dei componenti con quantità, pronto da stampare e portare in magazzino | Ogni volta che si preleva un assemblaggio |
| 3 | **Storico movimenti** | Periodo selezionato, con dettaglio righe di carico/scarico e causali | A richiesta, per l'amministrazione |
| 4 | **Piano di inventario** | Elenco articoli attivi da contare, con colonne per quantità contata e differenza | Ad ogni inventario periodico |
| 5 | **Giacenze per macchina** | Elenco dei componenti necessari per una macchina, confronto con la disponibilità attuale e indicazione dei mancanti | Prima della consegna (Fase 3) |
| 6 | **Export Excel/CSV** | Giacenze, anagrafiche, storico | Condivisione dati |

---

## 7. Piano di sviluppo a fasi

### Fase 0 — Fondamenta
Setup del progetto e dell'ambiente di sviluppo; **prima verifica tecnica della fotocamera su Android** (§ 2.3), da fare sul telefono reale prima di scrivere il resto, perché è il requisito più rischioso; configurazione HTTPS del PC server con mkcert e IP fisso; definizione dello schema del database; anagrafica articoli e sotto assemblaggi con distinte base.

**Risultato:** la fotocamera **è già stata verificata e funziona** dal telefono di lavoro; il magazzino è "digitato" nel sistema (articoli, assemblaggi, componenti) e la distinta base è visibile e stampabile.

### Fase 1 — Nucleo operativo (MVP): **completata**

- carico, scarico e montaggio con anteprima dei pezzi scalati prima della conferma
- schermata da telefono: scanner in modalità continua, quantità rapida,
  ricerca a mano per gli articoli senza etichetta
- blocco su giacenza insufficiente con **forzatura esplicita**; il blocco
  indica il **pezzo** che manca, non l'assemblaggio
- storico movimenti con filtri, stampa e annullamento (storno)
- dashboard con numeri del giorno e allarmi
- report giacenze a schermo, stampabile, ed export CSV

Verificato con 116 test automatici e 43 controlli funzionali su HTTPS reale.

### Fase 2 — Consolidamento

Importazione iniziale da Excel (che deve generare un movimento di carico, non
scrivere il campo giacenza), inventario guidato, export Excel oltre al CSV.
**Risultato:** sistema completo per l'uso quotidiano di magazzino e amministrazione.

### Fase 3 — Verifica macchina (confermata): **completata**

Il "tipo macchina" (modello) come entità leggera, usata **solo** per:
- controllo di disponibilità: "per la macchina Modello X mancano: 2 esterni, 1 interno"
- scarico rapido dell'intera macchina con verifica preventiva (che dà errore se qualcosa manca, e permette la forzatura esplicita come per ogni altro scarico)
- report/stampa "giacenze per macchina"

**Non** prevede seriali, matricole, macchine installate o assistenza: resta un elenco di modelli con la propria distinta base.

La verifica ricalca esattamente il meccanismo già usato per gli assemblaggi fantasma: è la stessa logica di esplosione ricorsiva, applicata a un livello più in alto. Serve quindi a costo quasi nullo una volta implementato il motore delle distinte.

> **FATTO il 19/10/2026.** Il modello macchina è un'entità a sé
> (`macchina` + `macchina_componente`), non un oggetto di magazzino: non ha
> barcode, non ha giacenza, non si scansiona. La sua verifica scende fino ai
> ricambi come quella degli assemblaggi fantasma, e lo scarico della macchina
> intera si registra come uno scarico qualsiasi, con lo stesso blocco sulla
> giacenza insufficiente e la stessa forzatura esplicita.

### Fase 4 (opzionale, da valutare solo se emergerà la necessità)
Creazione e stampa di etichette barcode per articoli nuovi; gestione di ordini a fornitore con arrivo atteso; più utenti con permessi.

---

## 8. Requisiti non funzionali

| Area | Requisito |
|---|---|
| **Installazione** | Un solo PC Windows; nessun server esterno, nessun abbonamento |
| **Sicurezza del trasporto** | HTTPS con certificato locale; la fotocamera su Android dipende da questo requisito tecnico |
| **Prestazioni** | Ogni operazione di magazzino (scan → conferma) sotto 1 secondo; report fino a 10.000 righe in pochi secondi |
| **Affidabilità** | Un errore durante un movimento non deve mai lasciare giacenze incoerenti: transazione atomica per ogni conferma |
| **Offline** | Solo per la consultazione/ricerca locale in sviluppo; in produzione il PC server deve essere sempre raggiungibile (Wi-Fi di stabilimento) |
| **Lingua** | Interfaccia interamente in italiano |
| **Dispositivi** | PC Windows (Chrome/Edge) e **Xiaomi Redmi 14C** (Android 14, HyperOS, con Google Play Services) come riferimento. iOS non previsto |
| **Leggibilità** | Progettata per uno schermo 720×1640 a 450 nit: contrasto elevato, riquadro fotocamera ampio, nessuna informazione affidata al solo colore |
| **Accessibilità** | Pulsanti grandi e leggibili in magazzino, uso con guanti: target minimo 48px |
| **Manutenzione** | Documentazione del codice e delle procedure; comandi di backup e ripristino documentati |
| **Lingua tecnica** | Un solo linguaggio lato server; nessuna dipendenza esterna a runtime oltre al database |

---

## 9. Decisioni prese e punti ancora aperti

### 9.1 Decisioni già confermate

| Tema | Decisione |
|---|---|
| Piattaforma | Web app locale su PC Windows server, una sola base di codice per PC e Android |
| Stack frontend | **HTMX + Tailwind, server-side rendering** (Python unico, nessuna build step) |
| Telefono di riferimento | **Xiaomi Redmi 14C** — Android 14 / HyperOS, con Google Play Services |
| Fotocamera su Android | **Requisito irrinunciabile** → HTTPS con certificato locale, con Piano B (app nativa ML Kit) di riserva |
| IP fisso e disattivazione standby del PC server | Nessun problema, si fa |
| Scarico di un assemblaggio reale | Scala **solo l'assemblaggio**, non i componenti |
| Composizione in casa di un assemblaggio | Scala tutte le parti singole e carica l'assemblaggio (operazione `MONTAGGIO`) |
| Giacenza negativa | **Blocco con forzatura esplicita**; i movimenti forzati restano tracciati |
| Modello macchina | **Entra in Fase 3** come elenco di modelli per la sola verifica di disponibilità e scarico |
| Importazione da Excel | Sì, ma non è bloccante: si definisce quando il foglio sarà disponibile |
| Ruoli e multi-utente | Un solo utente effettivo |

### 9.2 Punti ancora da decidere

1. **Formato del file Excel attuale:** da definire quando sarà disponibile il foglio, per calibrare il wizard di importazione iniziale (si partirà comunque da un importatore generico con mappatura delle colonne).
2. **Lettore barcode hardware su PC:** la fotocamera del telefono copre il magazzino. Sul PC resta comunque consigliato un lettore USB in modalità tastiera (30–80 €), che rende la scansione immediata e senza errori di digitazione. Decisione di acquisto, non tecnica.

### 9.3 Da verificare per prime, in Fase 0

1. **La catena HTTPS + lettura barcode sul Redmi 14C reale** (§ 2.3): è il punto del progetto con il rischio maggiore e va provato prima di scrivere il resto dell'applicazione.
2. **La leggibilità dell'interfaccia** sullo schermo 720×1640 a 450 nit del Redmi 14C, in un magazzino con illuminazione reale: da valutare con l'utente sul posto, non a tavolino.

---

## 10. Stato di avanzamento

### Fase 0 — Fondamenta: **completata**

Realizzato in `magazzino/`:

| Voce | Stato |
|---|---|
| Schema database: `oggetto`, `componente`, `movimento`, `movimento_riga` | fatto |
| Motore delle distinte: esplosione ricorsiva, disponibilità calcolata, componente limitante | fatto |
| Controllo dei cicli nelle distinte, con percorso spiegato all'utente | fatto |
| Anagrafica: elenco con ricerca e filtri, dettaglio, creazione, modifica, eliminazione protetta | fatto |
| Editor distinte base con ricerca componenti e somma quantità | fatto |
| Foglio di prelievo stampabile A4, con espansione dei sotto assemblaggi | fatto |
| Server HTTPS con certificato locale (mkcert) e avvio automatico su Windows | fatto |
| Script di backup e ripristino del database | fatto |
| Layout responsive per PC e telefono, pensato per lo schermo del Redmi 14C | fatto |
| Test: 41 automatici + verifica funzionale sul server reale | fatto |

**Da fare prima della Fase 1:** la prova della fotocamera sul Redmi 14C reale
(§ 9.3 punto 1).

> **FATTO il 16/10/2026, con esito positivo.** La catena HTTPS con CA locale
> fa aprire la pagina dal telefono senza avvisi, la fotocamera del Redmi 14C
> legge un codice a barre con il lettore nativo `BarcodeDetector`, e dal PC la
> pagina di diagnosi rileva correttamente l'assenza di webcam. Il requisito
> irrinunciabile di § 2.3 è soddisfatto.
>
> Resta da valutare sul posto la leggibilità dell'interfaccia in un magazzino
> con luce forte (§ 9.3 punto 2): se risultasse scarsa si alza il contrasto,
> che è una modifica di CSS e non di logica.
