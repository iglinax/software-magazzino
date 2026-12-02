# Review visiva e di usabilità — Software Magazzino (PartFlow)

Questo file raccoglie **tre review indipendenti** dello stesso progetto, eseguite con strumenti diversi e in sessioni diverse. Le conclusioni vanno lette come confronto incrociato, non come duplicazione.

- **Report 1 — Hy4 flash Free** (subagent OpenCode, browser integrato)
- **Report 2 — Nemotron 3.5 Super VL Free** (sessione alternativa, browser integrato)
- **Report 3 — AI assistant** (sessione corrente, browser integrato `tools.browse.*`)

---

## Report 1 — Hy4 flash Free

**Firmato da:** Hy4 flash Free  
**Data:** 02/12/2026  
**Tipo:** Osservazione e proposte — nessuna modifica al codice

### 1. Metodo

- **Server**: già in esecuzione (`python.exe -m app.server`, PID 12600/13680). Non l'ho avviato io e l'ho lasciato attivo.
- **Browser**: strumenti `tools.browse.*` integrati in OpenCode, in modalità Code Mode. Tab gruppo `ui-review`, chiuso a fine review; emulazione resettata.
- **URL visitati**: `/`, `/oggetti`, `/oggetti/12` (scheda articolo), `/oggetti/12/distinta`, `/oggetti/nuovo`, `/movimenti/carico`, `/movimenti/scarico` (incluso pannello «Cerca a mano» con ricerca `MV-BAS`), `/storico`, `/macchine`, `/report/giacenze`, `/diagnostica`, menu hamburger, pannello «Da sistemare» della dashboard.
- **Viewport**: desktop **1440×900** (DSF 1) e smartphone **390×844** (DSF 3, `mobile=true`, touch attivo). Prova aggiuntiva con `prefers-color-scheme: dark` e con emulazione stampa.
- **Certificato**: nessun avviso; `https://localhost:8443` risponde 200. Non ho modificato `.env`.
- **Console/rete**: 210 risposte capturate, **0 failure**, **0 errori console**, nessun 404 o risorsa sospetta. Ho evitato azioni scriventi: nessun salvataggio, storno, azzeramento, riavvio o impostazione password.
- **Nota**: `/diagnostica` mostrava «Area riservata» con campo password. Non ho inserito nulla e ho solo segnalato lo stato, come richiesto.

> **Nota aggiunta dopo la review:** il server era stato avviato prima dell'aggiornamento che rimuove la password hardcoded dalla diagnostica. Con il codice attuale e dopo un riavvio, `/diagnostica` è accessibile senza password. Il resto della review (CSS, template, layout) resta valido.

### 2. Cosa ho visto

Cartella screenshot: `C:\Users\iglin\AppData\Local\Temp\opencode\ui-review\`

- **PC**: `pc-dashboard.png`, `pc-oggetti.png`, `pc-oggetti-nuovo.png`, `pc-articolo.png`, `pc-distinta.png`, `pc-carico.png`, `pc-scarico.png`, `pc-scarico-cerca.png`, `pc-scarico-risultati.png`, `pc-storico.png`, `pc-macchine.png`, `pc-report-giacenze.png`, `pc-diagnostica.png`, `pc-menu.png`, `pc-da-sistemare.png`, `pc-da-sistemare-open.png`.
- **Smartphone**: `mobile-dashboard.png`, `mobile-oggetti.png`, `mobile-oggetti-nuovo.png`, `mobile-articolo.png`, `mobile-distinta.png`, `mobile-carico.png`, `mobile-scarico.png`, `mobile-scarico-cerca.png`, `mobile-storico.png`, `mobile-macchine.png`, `mobile-report-giacenze.png`, `mobile-diagnostica.png`, `mobile-dark.png`.
- `pc-print-giacenze.png` è stato preso con emulazione stampa ma ancora a viewport mobile: NON è un riferimento affidabile per la stampa (esistono template dedicati `report/giacenze_stampa*.html`, da verificare a parte).

Stato attuale: interfaccia solida, sobria e già molto vicina a MD3 (token violette, superfici chiare, chip, card, bottoni 48px). La gerarchia è chiara su desktop; i problemi principali emergono su mobile (tabelle, target, perdita di informazioni) e nel tema scuro.

### 3. PC — punti forti / punti deboli

**Punti forti**
- Header compatto e coerente su tutte le pagine: logo, 4 voci principali, hamburger per il resto.
- Tipografia ben scalata: `h1` 26px/800, `h2` 18px/800, body 16px; intestazioni di tabella 12px maiuscole e spaziate.
- Dashboard immediata: tre azioni rapide colorate (scarico rosso, carico verde, montaggio viola), KPI grandi, tabella ultimi movimenti con chip `Carico`/`Scarico`.
- Pannello «Da sistemare 2» con badge rosso e dettaglio espandibile: buon esempio di alert contestuale e azionabile.
- Form di nuovo articolo: griglia a 4 colonne, campi obbligatori marcati, helper testuali sotto i campi, chiaro primario/secondario.
- Scheda articolo e distinta: breadcrumb, badge di tipo, «Disponibilità calcolata» e «Componente limitante» spiegati bene; informativa su assemblaggi fantasma molto utile.
- Storico movimenti in card leggibili con chip di tipo e note.

**Punti deboli**
- **Nessuno stato attivo nella navigazione**: su `/diagnostica` o `/storico` l'utente non vede quale voce è selezionata.
- **Schermate movimento molto vuote**: «Da registrare» e «Anteprima» sono solo due frasi, con molto spazio bianco e nessuna illustrazione o prossimo passo.
- **Iberarchia delle azioni piatta**: nella scheda articolo tre bottoni simili («Modifica distinta», «Stampa distinta», «Modifica anagrafica»); in storico, carico e scarico «Storico» e «Dashboard» sono due outline bottoni dello stesso peso.
- **Tab scure** (`Scarico/Carico/Montaggio`) con selezionato quasi nero: stona con il primary viola usato altrove.
- **«Annulla» in storico significa storno**, non annullamento dell'operazione: etichetta pericolosamente ambigua, specialmente accanto a «Azzera» dei filtri e ai bottoni «Righe».
- Tabelle dense (20 righe) con header 12px e ripetizione di «Apri» in ogni riga; fatica visiva nel report giacenze.
- Footer ripetuto su ogni pagina, con testo molto piccolo.

### 4. Smartphone — punti forti / punti deboli

**Punti forti**
- Layout responsive effettivo: header si impila, KPI passano a 2×2, form a colonna singola, card di dettaglio impilate, bottoni a larghezza piena.
- Nessun overflow dell'intera pagina (`scrollWidth = 390` su tutte le pagine provate).
- Campi e bottoni `.btn` sono da 48px, con focus ring viola evidente (visibile nella barra di ricerca).
- La ricerca in basso nei movimenti è comoda: input focalizzato, risultati subito sotto, «Aggiungi» raggiungibile con il pollice.
- Storico usa card invece di righe di tabella: buona scelta.
- La distinta mostra una barra di scorrimento orizzontale visibile (a differenza di altre tabelle).

**Punti deboli**
- **Target sotto i 48px**: voci di navigazione 40px, pulsante Menu circa 36px di larghezza, bottoni di riga («Apri», «Righe», «Storna», «Togli») 40px.
- **Tabelle orizzontali senza indicazione**: `/oggetti` larga ~488px, `/report/giacenze` ~576px dentro un contenitore scrollabile; su giacenze l'header «GIACE…» è tagliato a metà e la colonna azioni è fuori schermo. Non è chiaro che si debba scorrere.
- **Colonne nascoste**: regola mobile `display:none` su `.col-tipo` e `.col-barcode`. Su `/dashboard` spariscono i badge `Carico`/`Scarico` (restano solo i segni `+`/`−`), su anagrafica e report sparisce il tipo articolo.
- **Codici spezzati**: `E2E-BAS-163301` va a capo a metà token (`E2E-BAS-` / `163301`), righe altissime e codice difficile da riconoscere a colpo d'occhio.
- **«Annulla» a larghezza piena sopra il form**, duplicato in fondo: occupa il punto migliore della schermata e sembra l'azione principale.
- Tab scure e status «pronto» minuscolo; poca gerarchia tra azioni secondarie.
- **Tema scuro rotto**: con preferenza dark i numeri KPI (20, 0, 284) diventano invisibili (testo scuro su card scura) e le etichette 12px sono quasi leggibili male.
- Barra di ricerca bassa copre il footer e parte di «Da registrare»; «Chiudi» e «Aggiungi» sono ~40px.
- Nessuna bottom navigation: la barra superiore a due righe ruba spazio pregiato e non c'è indicazione della pagina corrente.

### 5. Problemi concreti

1. **Dark mode inutilizzabile** — `magazzino/app/template/base.html:19` imposta `bg-slate-100 text-slate-900`, che sovrascrive i token definiti in `magazzino/app/static/css/sorgente.css:51-78` e `85-88`. Anche `.riquadro-etichetta` usa `#475569` hardcoded (`sorgente.css:1418`). Vedi `mobile-dark.png`.
2. **Touch target non conformi allo standard MD3/PIANO** — `.nav-voce min-height: 40px` (`sorgente.css:162-173`), `.btn-bottone min-height: 40px` (`sorgente.css:353-364`), Menu 36px su mobile (`sorgente.css:1674-1679`). Il target dichiarato nel piano è ≥48px.
3. **Perdita di informazioni su mobile** — `.col-tipo, .col-barcode { display: none }` (`sorgente.css:1690-1694`): sul dashboard sparisce il tipo movimento; in anagrafica/report sparisce il tipo articolo e il barcode.
4. **Affordance di scorrimento mancante** — `.tabella-contenitore { overflow-x: auto }` (`sorgente.css:512-517`) senza gradiente, ombra o etichetta «scorri →». L'utente vede «Apri» tagliato e non sa che può scorrere.
5. **Etichette di azioni rischiose** — «Annulla» = storno in `magazzino/app/template/movimenti/storico.html`, vicino a «Righe» e a «Azzera» filtri. Nessuna conferma o annulla-azione osservata. Stessa ambiguità nei bottoni «Togli» della distinta.
6. **Gerarchia e coerenza** — nessun `aria-current` nelle voci attive (`base.html:42-59`); tab con selezionato nero invece del primary container; tre CTA equivalenti nella scheda articolo; «Annulla» doppio nel form.
7. **Stati vuoti e caricamento** — stringhe brevi e poco accoglienti in `movimenti/schermata.html`; nessuno stato di loading visibile durante la ricerca a mano (i risultati compaiono senza feedback intermedio).
8. **Codici non monotoken** — nessuna regola `white-space: nowrap`/ellissi per le colonne codice in tabella, con wrap a metà identificativo su mobile.
9. **Contrasto** — header tabella 12px `#475569` su `#f1f5f9` e etichette KPI 12px: leggibili in light, critici in dark e su dispositivi a bassa luminosità (il piano cita Redmi 14C a 450 nit).
10. **Stampa non verificabile con emulazione** — esistono template dedicati; la prova con `media: print` non ha mostrato differenze nel viewport mobile, quindi va rifatta con il flusso reale «Stampa».

### 6. Suggerimenti prioritizzati

#### P0 — bloccanti / rapidi da correggere

| Cosa cambiare | Dove | Perché | Sforzo |
|---|---|---|---|
| Rimuovere le classi Tailwind hardcoded dal `<body>` e usare le variabili già definite per sfondo/testo; allineare anche l'etichetta KPI | `app/template/base.html:19`, `app/static/css/sorgente.css:1416-1419` | Ripristina leggibilità in dark mode: oggi i numeri delle KPI sono invisibili | Basso |
| Portare a 48px `min-height` di `.nav-voce` e `.btn-bottone`, e a 48px la larghezza del pulsante Menu mobile | `app/static/css/sorgente.css:162-173`, `353-364`, `1674-1679` | Allinea il repo al vincolo esplicito del PIANO e ai polpastrelli in magazzino | Basso |
| Rinominare «Annulla» (storno) in «Storna» o «Storna documento», con conferma; rinominare «Azzera» in «Azzera filtri» | `app/template/movimenti/storico.html` | Evita errori distruttivi per ambiguità lessicale | Basso |
| Non nascondere il tipo movimento su mobile: spostare il badge `Carico/Scarico` dentro la colonna «Contenuto» (o rendere visibile solo `.col-tipo` nella tabella dashboard) | `app/template/dashboard.html`, `app/static/css/sorgente.css:1690-1694` | Il segno `+`/`−` non basta a capire la natura del movimento | Basso |

#### P1 — miglioramento evidente

| Cosa cambiare | Dove | Perché | Sforzo |
|---|---|---|---|
| Sostituire la barra nav superiore mobile con una **Navigation Bar** MD3 in basso (4 destinazioni + «Altro»), mantenendo top bar desktop | `app/template/base.html`, `sorgente.css:155-176`, `1649-1679` | Libera spazio verticale, target grandi, coerenza con Fase 3/4 del piano | Medio |
| Trasformare le tabelle mobile in **card**: codice + descrizione in alto, badge tipo/giacenza, CTA «Apri» 48px | `app/template/oggetti/lista.html`, `app/template/report/giacenze.html`, CSS | Elimina lo scroll orizzontale e i codici spezzati | Medio/Alto |
| Aggiungere affordance di scorrimento alle tabelle che restano scrollabili (gradiente laterale + «Scorri →») | `.tabella-contenitore`, `sorgente.css:512-517` | Rende scopribili le azioni fuori schermo | Basso |
| Rendere espliciti i pannelli mobili di ricerca come dialog/sheet: backdrop, `Esc`, focus intrappolato, chiusura 48px | `movimenti/schermata.html`, JS/CSS associati | Evita che l'utente perda il contesto o resti intrappolato | Medio |
| Ridurre a **un solo primario** per vista; spostare «Dashboard»/«Storico» in breadcrumb o menu; trasformare le due voci di navigazione in link testuali secondari | `dashboard.html`, `oggetti/dettaglio.html`, `oggetti/lista.html`, `movimenti/storico.html`, `macchine/lista.html` | Gerarchia d'azione più chiara, specialmente su mobile | Basso/Medio |
| Aggiungere `aria-current="page"` alla voce attiva e allineare lo stile dei tab al primary container invece del nero | `base.html:42-59`, CSS tab | Orientamento e coerenza MD3 | Basso |
| Stati vuoti più umani con icona, frase di contesto e link all'azione successiva («Cerca a mano», «Nuovo ricambio») | `app/template/movimenti/schermata.html`, `oggetti/lista.html`, `macchine/lista.html` | Riduce l'incertezza del primo utilizzo | Basso |
| `white-space: nowrap` + ellissi controllata sulle colonne codice | `sorgente.css` colonne `.col-codice`/schedule | Codici leggibili e righe più basse | Basso |

#### P2 — revisione più ampia

| Cosa cambiare | Dove | Perché | Sforzo |
|---|---|---|---|
| Completare adozione token MD3: scala tipografica, elevation, shape, motion e `prefers-reduced-motion` | `sorgente.css`, `base.html`, template — seguire `PIANO_STILE_MD3.md` Fasi 1-4 | Coerenza sistemica invece di ritocchi spot | Alto |
| Sistema unificato di feedback: snackbar per successi, errori inline nei campi, skeleton/loading | CSS/JS condivisi + partial HTMX (`movimenti/_errore.html`, `_esito.html`, `_anteprima.html`) | Riduce ansia da «ho premuto o no?» | Medio/Alto |
| Audit accessibilità completa: ordine di focus, etichette, annunci HTMX (`aria-live`), contrasto su entrambi i temi | template + CSS | Conformità e uso con lettori di schermo | Medio |
| Verifica reale del flusso di stampa con i template dedicati: intestazione con data, numeri pagina, ripetizione header, spazi A4 | `app/template/report/giacenze_stampa*.html`, `movimenti/storico_stampa.html`, `@media print` | Report più professionali | Medio |
| Rivedere il tema scuro su tutte le pagine dopo il fix P0 | `sorgente.css` + test su device | Evita che altri colori hardcoded rompano il contrasto | Medio |

### 7. Quick win (massimo effetto, poco lavoro)

1. **Fix dark mode in una riga**: togliere `bg-slate-100 text-slate-900` da `base.html:19` e lasciare fare ai token CSS (`--carta`, `--inchiostro`).
2. **Tre righe CSS**: `.nav-voce` e `.btn-bottone` a 48px, Menu min 48px di larghezza.
3. **Riportare il badge Carico/Scarico nella tabella mobile della dashboard** invece di nasconderlo con `.col-tipo { display: none }`.
4. **Rinominare «Annulla» → «Storna»** e «Azzera» → «Azzera filtri» nello storico, con conferma.
5. **Aggiungere `aria-current`** alla voce di menu attiva e una piccola gradiente/etichetta «Scorri →» sui contenitori tabella.

### 8. Non fare

- **Non usare «Annulla» per lo storno** e non mettere azioni distruttive («Togli», «Storna») accanto ad azioni neutre senza conferma: è il modo più rapido per generare errori in magazzino.
- **Non continuare a nascondere colonne con `display:none` su mobile**: si perde il tipo articolo e il tipo movimento. Meglio card o informazione inline.
- **Non risolvere il dark mode con `!important` o colori fissi aggiuntivi**: usa i token MD3 già presenti, altrimenti il problema si sposta solo di pagina.
- **Non aggiungere dipendenze runtime** (vincolo esplicito del `PIANO_STILE_MD3.md`): HTMX + Tailwind/CSS bastano.
- **Non allargare ulteriormente il padding delle tabelle** per far stare i bottoni: peggiora lo scroll orizzontale già critico.
- **Non toccare la diagnostica** (`/diagnostica`, password, azzeramenti/riavvii/aggiornamenti) e non scrivere sul DB durante la review: la pagina è rimasta così come l'ho trovata.

Nessun file del repository è stato modificato e nessun commit/push eseguito dal review agent.

---

## Report 2 — Nemotron 3.5 Super VL Free

**Firmato da:** Nemotron 3.5 Super VL Free  
**Data:** 02/12/2026  
**Tipo:** Osservazione e proposte — nessuna modifica al codice

### 1. Metodo

- **Server:** avviato da me con `.venv\Scripts\python -m app.server` dalla cartella `magazzino` (PID 10216), poi fermato al termine della sessione. Non era in esecuzione prima.
- **URL base:** `https://localhost:8443` (certificato mkcert già presente, HTTPS attivo).
- **Certificato:** nessun blocco. La pagina di diagnostica conferma "Contesto sicuro", "Server in HTTPS", "Certificato in uso magazzino.pem". Nessun avviso certificato significativo oltre al fatto che è un certificato locale mkcert (non pubblico).
- **Viewport usati:**
  - PC: `1440x900` (finestra effettiva ~1425×739).
  - Smartphone: `390x844`, `mobile=true`, `deviceScaleFactor=3`, `touch=true` (emulato via `tools.browse.emulate`).
- **Pagine visitate (PC + mobile):** `/`, `/oggetti`, `/oggetti/nuovo`, `/movimenti/carico`, `/movimenti/scarico`, `/storico`, `/macchine`, `/report/giacenze`, `/diagnostica`. Aperte anche: una scheda articolo (AssFan1), una distinta base, una schermata movimento (carico/scarico) e la diagnostica.
- **Console / network:** console senza voci (nessun errore JS); network: 8 risposte, 0 failure, nessun 404.
- **Screenshot salvati** in `C:\Users\iglin\AppData\Local\Temp\opencode\ui-review\`:
  - PC: `pc-dashboard.png`, `pc-oggetti.png`, `pc-oggetti-nuovo.png`, `pc-movimenti-carico.png`, `pc-movimenti-scarico.png`, `pc-storico.png`, `pc-macchine.png`, `pc-report-giacenze.png`, `pc-diagnostica.png`, `pc-scheda-articolo.png`, `pc-distinta.png`
  - Mobile: `mobile-dashboard.png`, `mobile-oggetti.png`, `mobile-oggetti-nuovo.png`, `mobile-movimenti-carico.png`, `mobile-movimenti-scarico.png`, `mobile-storico.png`, `mobile-macchine.png`, `mobile-report-giacenze.png`, `mobile-diagnostica.png`, `mobile-scheda-articolo.png`, `mobile-distinta.png`

---

### 2. Cosa ho visto — stato attuale

L'applicazione è un gestionale magazzino ("PartFlow") con una struttura coerente e già abbastanza curata: header con marchio e navigazione principale, sezione contenuto centrata (max-width 1400px), titoli di pagina, tabelle, card, pulsanti, avvisi e stati vuoti. Il CSS (`sorgente.css`) dichiara già token Material Design 3 (colori, forme, elevazione) e una base di classi componenti (`.btn`, `.campo`, `.tabella`, `.scheda`, `.avviso`, `.pill`, `.etichetta`, ecc.). Il linguaggio è italiano, tono operativo adatto al magazzino.

Tutte le rotte richieste restituiscono HTTP 200. Non ci sono errori in console né risorse mancanti. L'impianto è funzionale e navigabile sia da PC che da telefono.

---

### 3. PC — punti forti / punti deboli

#### Punti forti
- Layout stabile e centrato, max-width 1400px che evita linee di testo troppo lunghe.
- Header coerente su tutte le pagine con marchio, nav principale e indicatore HTTPS.
- Pulsanti principali già a min-height 48px (rispetto target touch), con stati hover.
- Tabelle con intestazioni maiuscole, righe ben spaziate, colonne a larghezza fissa per codici/giacenze.
- Stati vuoti (`.vuoto`) presenti con testo esplicativo.
- Avvisi colorati per errore/info/ok con bordi e sfondo tonale.
- Focus visibile (`:focus-visible` con outline accent) e link "salta al contenuto".

#### Punti deboli
- **Gerarchia visiva debole:** i titoli di pagina (`h1`, 26px, peso 800) competono con l'header; mancano breadcrumb, l'utente non sa sempre dove si trova (es. in una scheda articolo si legge solo "Anagrafica / AssFan1" come piccolo paragrafo).
- **Tipografia poco scalata:** molte dimensioni hardcoded in px (11px, 12px, 13px, 14px, 15px, 19px, 20px, 22px, 26px, 30px) senza una vera scala tipografica MD3; testi secondari e etichette scheda (11px) risultano piccoli su schermi ad alta risoluzione.
- **Contrasto borderline:** etichette secondarie e testo di aiuto usano grigi su bianco/surface (es. `#64748b`, `#475569`) che in ambienti luminosi (magazzino) possono affaticare; il piano stile richiede "massimo contrasto di luminanza".
- **Stati interattivi incompleti:** pulsanti hanno hover ma non stati `:active`/pressed evidenti; i campi input non mostrano focus distinto oltre all'outline globale; mancano stati "loading" visibili durante le operazioni (es. dopo "Scansiona" o "Crea articolo").
- **Tabelle non ottimizzate:** su PC vanno bene, ma le colonne fisse (barcode 200px, fornitore 160px) con `white-space: nowrap` e `text-overflow` possono troncare dati lunghi senza indicazione visiva.
- **Poco uso di icone/gerarchia azioni:** le azioni primarie sono link testuali o bordini; manca una chiara distinzione visiva tra azione primaria (es. "Crea articolo") e secondarie.

---

### 4. Smartphone — punti forti / punti deboli

#### Punti forti
- Il layout si adatta: griglia a singola colonna (`.scheda-griglia` → `1fr`), titolo ridotto a 22px, padding ridotto.
- Navigazione principale si comprime (voci strette, testo nascosto) per stare nella barra.
- Tab "Scarico/Carico/Montaggio" grandi (min-height 52px), adatte al pollice.
- Pulsanti `.btn` mantengono i 48px minimi anche su mobile.
- Tabelle scorrono orizzontalmente (`.tabella-contenitore`) e colonne non essenziali si nascondono (tipo, barcode).
- Target touch rispettati in generale (campi 48px, pulsanti 48px, voci lista controllo 52px).

#### Punti deboli
- **Assenza di bottom navigation mobile:** MD3 prevede una bottom nav su telefono; qui la nav resta in alto, meno raggiungibile col pollice.
- **Tabelle molto strette:** su 390px le tabelle (giacenze, storico, oggetto) scorrono orizzontalmente; righe con molte colonne (8+ in giacenze) diventano difficili da leggere, meglio passare a card per riga su mobile.
- **Form lunghi:** la pagina "Nuovo articolo" ha molti campi in colonna; su mobile richiede molto scroll, senza raggruppamento in sezioni richiudibili.
- **Etichette piccole:** `.etichetta-scheda` (11px) e testo aiuto (12px) faticosi da leggere su schermo piccolo, specialmente all'aperto.
- **Diagnostica fotocamera:** su questo dispositivo nessuna fotocamera trovata (previsto in ambienti di test), ma il pulsante "Avvia fotocamera" è piccolo e non c'è fallback visivo chiaro oltre al campo di testo.
- **Nessuna indicazione di caricamento:** le azioni (scansione, salvataggio) non mostrano spinner o stato "in attesa".

---

### 5. Problemi concreti

| Area | Problema | Impatto |
|------|----------|---------|
| Orientamento | Nessun breadcrumb; percorso di navigazione debole | Utente disorientato nelle pagine annidate (scheda, distinta, storico) |
| Tipografia | Dimensioni hardcoded sparse, scala non coerente | Ritmo visivo disomogeneo, difficile manutenzione |
| Contrasto | Grigi secondari su sfondo chiaro | Leggibilità ridotta in ambienti luminosi (requisito piano stile) |
| Stati interattivi | Assenti `:active`, focus campo, loading | Feedback incerto su touch e durante operazioni |
| Mobile tabelle | Scorrimento orizzontale su 8+ colonne | Difficile lettura dati su telefono |
| Mobile nav | Nav in alto, no bottom bar | Raggiungibilità col pollice ridotta |
| Accessibilità | Etichette 11px, nessun ingrandimento testo | Difficile per ipovedenti e uso in magazzino |
| Micro-interazioni | Nessuno stato di attesa dopo azioni | Utente non sa se l'operazione è in corso |
| Coerenza MD3 | Token dichiarati ma non pienamente applicati ovunque | Grafica non uniforme tra dashboard, anagrafica, movimenti |

---

### 6. Suggerimenti prioritari

#### P0 — bloccanti / rapidi da correggere

1. **Aggiungere breadcrumb su tutte le pagine interne**
   - Dove: template base + template pagine (`oggetti`, `movimenti`, `macchine`, `report`, scheda articolo, distinta).
   - Perché: orientamento immediato, riduce il disorientamento.
   - Sforzo: basso.

2. **Aggiungere stato `:active`/pressed ai pulsanti e focus visibile ai campi**
   - Dove: `sorgente.css` (`.btn`, `.campo input`, `.nav-voce`).
   - Perché: feedback tattile visibile su touch e tastiera.
   - Sforzo: basso.

3. **Aggiungere indicatore di caricamento (spinner/skeleton) sulle azioni principali**
   - Dove: pagine movimenti (scansione), form nuovo articolo, diagnostica.
   - Perché: evitare doppi invii e incertezza.
   - Sforzo: basso/medio.

4. **Aumentare contrasto dei testi secondari e etichette**
   - Dove: `sorgente.css` (`.aiuto`, `.etichetta-scheda`, `.sottotitolo`, testo tabelle).
   - Perché: requisito esplicito del piano stile (alto contrasto in magazzino).
   - Sforzo: basso.

#### P1 — miglioramento evidente

5. **Definire e applicare una scala tipografica MD3 coerente**
   - Dove: `sorgente.css` (variabili `--md-sys-type-*`) + sostituire dimensioni hardcoded in tutti i template.
   - Perché: ritmo visivo professionale, manutenibilità.
   - Sforzo: medio.

6. **Convertire tabelle in card su mobile (< 640px)**
   - Dove: `sorgente.css` media query + template tabelle (giacenze, storico, oggetto).
   - Perché: leggibilità su schermo stretto senza scorrimento orizzontale.
   - Sforzo: medio.

7. **Aggiungere bottom navigation mobile**
   - Dove: `base.html` + `sorgente.css`.
   - Perché: MD3 standard, raggiungibilità col pollice.
   - Sforzo: medio.

8. **Ragruppare i form lunghi in sezioni richiudibili**
   - Dove: `oggetti/nuovo`, movimenti.
   - Perché: riduce lo scroll su mobile.
   - Sforzo: medio.

#### P2 — revisione più ampia

9. **Implementare dark theme opzionale (toggle o `prefers-color-scheme`)**
   - Dove: `sorgente.css` (già parzialmente presente), `base.html`.
   - Perché: usabilità in diverse condizioni di luce, previsto nel piano stile (Fase 5).
   - Sforzo: alto.

10. **Rivedere la gerarchia delle azioni primarie con icone e colori più distintivi**
    - Dove: template azioni rapide, pulsanti principali.
    - Perché: scansione visiva più veloce in magazzino.
    - Sforzo: medio/alto.

11. **Curare i report/stampa (CSS `@media print`)**
    - Dove: `sorgente.css` sezione stampa.
    - Perché: documenti cartacei più professionali.
    - Sforzo: medio.

---

### 7. Quick win (3-5 modifiche, massimo effetto, poco lavoro)

1. **Breadcrumb in tutte le pagine interne** — poche righe di markup, grande guadagno di orientamento.
2. **Stati `:active` e focus campi** — poche regole CSS, feedback immediato su touch.
3. **Contrasto testi secondari** — cambiare pochi colori grigi in più scuri, migliora leggibilità in magazzino.
4. **Indicatore di caricamento su "Scansiona" e "Crea articolo"** — evita incertezza dell'utente.
5. **Tabelle → card su mobile** — media query già esistente, basta riorganizzare le righe più importanti.

---

### 8. Non fare

- **Non toccare `.env` né il certificato:** l'HTTPS funziona e la diagnostica ne dipende; modificare potrebbe rompere l'accesso.
- **Non installare nuove dipendenze runtime:** il piano stile vincola a CSS/Tailwind; nessuna libreria JS aggiuntiva.
- **Non usare credenziali GitHub né fare commit/push:** repository pubblico, nessuna modifica richiesta in questa review.
- **Non usare azioni distruttive:** niente azzera/riavvia/imposta-password/storna/elimina; la diagnostica è rimasta senza password e accessibile.
- **Non aprire browser esterni:** tutto è stato fatto con gli strumenti integrati di OpenCode.
- **Non rimuovere il supporto stampa esistente:** la sezione `@media print` è già curata, va migliorata non sostituita.

---

Nota: il server locale che ho avviato è stato fermato al termine della review, come previsto dalla procedura. Nessun file è stato modificato né committato.

---

## Report 3 — AI assistant

**Firmato da:** AI assistant  
**Data:** 02/12/2026  
**Tipo:** Osservazione e proposte — nessuna modifica al codice applicativo

### 1. Metodo

- **URL base:** `https://localhost:8443`.
- **Server locale:** controllato se fosse già attivo un processo `python/pythonw` con `app.server` in CommandLine; non c’erano, quindi avviato da `magazzino` con `.venv\Scripts\python -m app.server`. Server sulla porta `8443`. Alla fine **ho fermato solo il PID avviato da me (`7220`)**.
- **Browser:** solo strumenti integrati OpenCode `tools.browse.*` via Code Mode/execute. Verificato `tools.browse.status`. Il browser era inizialmente `paired-offline`; dopo conferma utente è risultato `connected`. Nessun browser esterno. Nessuna credenziale GitHub.
- **Viewport PC:** `1440x900`, `mobile=false`, `deviceScaleFactor=1`, touch disattivato. Screenshot viewport PC spesso `1425x900` per la scrollbar; alcune pagine senza overflow `1440x900`.
- **Viewport smartphone:** `390x844`, `mobile=true`, `deviceScaleFactor=3`, **touch attivo**. Screenshot salvati a risoluzione device `1170x2532`. Pagina ricaricata in modalità mobile.
- **Tema scuro:** verificato separatamente con `emulate colorScheme=dark` su dashboard mobile. Poi `emulate ... reset`, `touch=false`, `offline=false`, `viewport=reset`, `colorScheme=reset`. Tab aperta da me **chiusa**.
- **Diagnostica:** aperta `/diagnostica`, **non** impostata password, **non** cliccato `/diagnostica/imposta-password`, `/diagnostica/sblocca`, `/diagnostica/blocca`, `/diagnostica/azione/*`, inclusi `azzera`, `riavvia`, `aggiorna`, `integrita`, `ricalcola`, `vacuum`, `backup`. **Non** si è resa visibile la schermata `Area riservata`; la pagina è risultata accessibile. Nel template `diagnostica.html` `Area riservata` esiste solo se `not autenticato`; con nessuna password impostata vale `Senza password impostata la pagina resta accessibile`.
- **Sicurezza:** non modificato alcun file applicativo, non commit/push, non installato nulla, non scritto sul DB. Non cliccato azioni distruttive né conferme form. Non usato `fill` per inviare dati. Non letti/reportati token o segreti. Non cliccato `Annulla`/storno, `Togli`, `Rimuovi Forzato`, `Crea articolo`, `Conferma`, `Forza e registra`, `Svuota tutto`. `Cerca a mano`, `Menu`, `Righe` non testati come azioni distruttive: sono read-only nella UI, ma comunque non ho inviato form. Nota: su distinta l’input `quantita` ha `onchange="...requestSubmit()"`; **non** ho cambiato valori, ma lo segnalo come rischio.
- **Certificato:** `https://localhost:8443` carica con HTTP `200`, nessun avviso certificato nel browser integrato. `/diagnostica` mostra `Funziona Server in HTTPS`, `Certificato in uso magazzino.pem`, `Contesto sicuro`. Non servito provare `http://localhost:8443`. Non modificato `.env`.
- **Console/network:** attivati `tools.browse.console` e `tools.browse.network`, poi `read/stop`. Nessun errore console, nessun `404`, nessuna richiesta fallita nel campione. `network.stop` capture PC ~92 exchange senza transport error; verifica read-only su dashboard `/`: `8` request, `failedCount=0`, `noStatusCount=0`. URL riportati senza query/segreti. `/diagnostica` in ambiente corrente non ha fotocamera: `Nessuna fotocamera trovata`, `Permesso concesso Nessuna fotocamera trovata`. Non cliccato `Avvia fotocamera`.
- **Riferimenti stile letti:** `PIANO_STILE_MD3.md`, `magazzino/app/static/css/sorgente.css`, `magazzino/app/static/css/app.css`, `magazzino/app/template/base.html`, `magazzino/app/static/js/menu.js`, `richiudibile.js`, `movimenti.js`, `diagnostica.js`, `dashboard.js`. `app.css` risulta CSS compilato da Tailwind; `sorgente.css` è sorgente. Il piano prevede MD3, target ≥48px, Roboto/Roboto Flex, token, bottom navigation mobile, dark opzionale, stampa, `prefers-reduced-motion`, `app.css` rigenerato + `versione_static` in `app/config.py`.
- **Pagine visitate PC + smartphone:** `/`, `/oggetti`, `/oggetti/nuovo`, `/movimenti/carico`, `/movimenti/scarico`, `/storico`, `/macchine`, `/report/giacenze`, `/diagnostica`, `/oggetti/12`, `/oggetti/12/distinta`. La tab `Montaggio` `/movimenti/montaggio` è presente in `movimenti/schermata.html`, ma non inclusa nell’elenco minimo richiesto; non l’ho usata come azione. Articolo e distinta aperti con `click` da `/oggetti`, poi `snapshot`. Su `/movimenti/carico` PC cliccato `Cerca a mano`, che apre `Codice o descrizione…` + `Chiudi`; su mobile `Menu` apre `Storico`, `Anagrafica`, `Macchine`, `Diagnosi`. `Stampa`, `Scarica CSV`, `Stampa distinta`, `Stampa foglio di prelievo`, `Giacenze per macchina`, `Modifica anagrafica`, `Modifica distinta` osservati ma non cliccati dove avrebbero aperto nuove pagine/write; stampa non verificata in `media=print`.

### 2. Cosa ho visto

Applicazione **PartFlow**, italiano, `base.html` con `lang="it"`, header, nav `aria-label="Navigazione principale"`, skip link `Vai al contenuto`, `main#contenuto`, footer `Server locale · database su questo PC · nessun dato esce dall'azienda`.

- **Dashboard `/`:** h1 `Dashboard`; quick actions `Scarico prelievo e vendita`, `Carico arrivi e resi`, `Montaggio componi in casa`; sezione `Numeri di oggi` con `articoli in anagrafica`, `movimenti oggi`, `in forzatura`, `pezzi in magazzino`, link `Vedi lo storico`; `Ultimi movimenti` tabella `Quando/Tipo/Contenuto/Riferimento`, link codici, chip `Carico`, `Scarico`, `Forzato`, `Da sistemare 2` chiuso di default. Dati esempio reali letti, non scritti.
- **Anagrafica `/oggetti`:** h1 `Anagrafica`, `20 articoli`, `Nuovo assemblaggio`, `Nuovo ricambio`, `Cerca per codice, descrizione o codice a barre…`, `tipo`, `Cerca`; tabella `Codice`, `Descrizione`, `Tipo`, `Codice a barre`, `Giacenza`, azioni `Distinta`/`Apri`. `Ricambio`, `Ass. reale`, `Ass. fantasma`, `0`, `N`, `N disponibili`, `manca: ...`. Su `onchange` `tipo` auto-submit GET. Empty state `Nessun articolo trovato`.
- **Nuovo articolo `/oggetti/nuovo`:** h1 `Nuovo articolo`, `Annulla`, campi `Codice interno *`, `Descrizione *`, `Codice a barre`, `Tipo *`, `Scorta minima`, `Prezzo unitario`, `Fornitore`, `Descrizione estesa`, `Note interne`, `Crea articolo`. Note umane per campi facoltativi. Non inviato.
- **Movimenti `/movimenti/carico`, `/movimenti/scarico`:** h1 `Carico`/`Scarico`; `Materiale che entra in magazzino.` / `Materiale che esce. Su un assemblaggio scalano i pezzi componenti.`; `Storico`, `Dashboard`; `role=tablist` `Scarico/Carico/Montaggio`; `Scanner` `pronto`, `Scansiona`, `Cerca a mano`, `Ferma` hidden; `Da registrare` vuoto `Nessun articolo...`; `Anteprima` `Conferma solo dopo aver visto cosa viene scalato.`; `Conferma`, `Forza e registra`, `Causale`, `Riferimento`, `Note`. `_anteprima.html` tabella `Qta'/Codice/Descrizione/Giacenza ora/Dopo`, `Operazione bloccata`, `ne mancano`, `Puoi...forzare`, `Riepilogo`. `Cerca a mano` apre `area-ricerca` con `Codice o descrizione…`, `Chiudi`.
- **Storico `/storico`:** h1 `Storico movimenti`, `12 documenti`, `Stampa`, `Dashboard`, filtri `Dal giorno`, `Al giorno`, `Codice articolo`, `Tipo`, `Filtra`, `Azzera`. Documenti `n.`, data, `Carico/Scarico/Montaggio/Giustificazione`, `Forzato`, `storno del n.`, causale, riferimento, note; `Righe` chiude/apre `Qta'/Codice/Descrizione/Effetto`, `richiesta`, `scalato da`. `Annulla` = storno `POST /movimenti/id/storna` con `confirm`, **non cliccato**. `Rimuovi Forzato`, **non cliccato**. Empty `Nessun movimento in questo periodo`.
- **Macchine `/macchine`:** h1 `Macchine`, `N modelli`, `Giacenze per macchina`, `Nuovo modello`, avviso `non è un articolo di magazzino`, tabella `Codice/Descrizione/Componenti/Apri`, `eco5+2inox`, `Cimatrice Eco 5 + 2 inox`, `3`. `macchine/lista.html`.
- **Giacenze `/report/giacenze`:** h1 `Giacenze di magazzino`, `20 articoli · 02/12/2026`, `Scarica CSV`, `Stampa`, `Anagrafica`; tabella `Codice/Descrizione/Tipo/Codice a barre/Fornitore/Giacenza/Disponibile/Prezzo`; `€`, `—`, `Ass. fantasma`, `Ass. reale`, `manca:`. Stampa `report/giacenze_stampa*.html`. CSV `/report/giacenze.csv`.
- **Diagnostica `/diagnostica`:** h1 `Prova fotocamera e codici a barre`, title `Diagnosi fotocamera · PartFlow`, `Torna all'anagrafica`; `1. Come si vede questa pagina`, `2. Prova di lettura`, `3. Cosa significa per la lettura`, `Protezione accesso`, `Strumenti power-user`. `Funziona`/`Non funziona`; `ZXing (fallback)`, `Nativo BarcodeDetector`, `Manuale sempre attivo`; `Oppure digita il codice`, `Codice a barre o codice articolo`, `Identifica`. `Protezione accesso` dice che senza password la pagina resta accessibile; `Per ora la pagina e' aperta` / `Per ora la pagina richiede password`. **Non** settata password. `Area riservata` non renderizzata. `Commit`, `DB`, `Python`.
- **Scheda articolo `/oggetti/12`:** breadcrumb `Anagrafica / AssFan1`; h1 descrizione `Assemblaggio di comp 1 e comp 2`; codice `AssFan1`; `Modifica distinta`, `Stampa distinta`, `Modifica anagrafica`; scheda `Tipo`, `Codice a barre`, `Disponibilita' calcolata`, `Componente limitante`, `Scorta minima`, `Prezzo unitario`, `Fornitore`, `Descrizione estesa`, `Note interne`; `Distinta base`, `Modifica`, `Qta'`, `Codice`, `Descrizione`, `Tipo`, `Materiale necessario`, `1 × Componente1`, `1 × Componente2`.
- **Distinta `/oggetti/12/distinta`:** breadcrumb `Anagrafica / AssFan1 / distinta`; h1 `Distinta base`; `assemblaggio fantasma`; `Stampa foglio di prelievo`; `Questo assemblaggio non ha giacenza propria...`; `Componenti`, `Qta' per pezzo`, `Codice`, `Descrizione`, `Tipo`, `Azioni`, `Togli`, `Aggiungi un componente`, `Cerca un ricambio o un altro assemblaggio…`, `Scrivi almeno due lettere...`. `input number value=1 min=1 max=10000`, `onchange requestSubmit`, `hx-post`, `Togli` `hx-confirm`. **Non** modificato.
- **MD3 reale:** `sorgente.css` definisce token `--md-sys-color-*`, `--md-sys-shape-corner-*`, `--md-sys-elevation-*`, `@media (prefers-color-scheme: dark)`, `.btn` `min-height:48`, `.btn-grande`56, campi `min-height:48`, `.tabella-contenitore overflow-x:auto`, `:focus-visible`, `@media print`, `@media max-width:640`. Ma implementazione parziale.

#### Screenshot salvati

Directory: `C:\Users\iglin\AppData\Local\Temp\opencode\ui-review\`.

**PC `pc-*.png`:** `pc-dashboard.png`, `pc-oggetti.png`, `pc-oggetti-nuovo.png`, `pc-movimenti-carico.png`, `pc-movimenti-scarico.png`, `pc-storico.png`, `pc-macchine.png`, `pc-report-giacenze.png`, `pc-diagnostica.png`, `pc-articolo.png`, `pc-distinta.png`.

**Smartphone `mobile-*.png`:** `mobile-dashboard.png`, `mobile-oggetti.png`, `mobile-oggetti-nuovo.png`, `mobile-movimenti-carico.png`, `mobile-movimenti-scarico.png`, `mobile-storico.png`, `mobile-macchine.png`, `mobile-report-giacenze.png`, `mobile-diagnostica.png`, `mobile-articolo.png`, `mobile-distinta.png`, `mobile-menu.png`, `mobile-dark-dashboard.png`.

### 3. PC — punti forti / punti deboli

**Punti forti PC**
- **Shell chiara:** `PartFlow`, `Dashboard`, `Scarico`, `Carico`, `Giacenze`, `Menu`, `Vai al contenuto`, `@media max-width:640`, `order`. Su 1440x900 pagine leggibili.
- **Semantica solida:** `header`, `nav`, `main`, `footer`, `h1/h2/h3`, `label`, `aria-label`, `aria-expanded`, `aria-selected`, `role=tablist`, `role=tab`, `hidden`. `base.html`, `menu.js`, `richiudibile.js`, `movimenti/schermata.html`.
- **MD3 base presente:** token in `sorgente.css`, `Roboto`, fallback, `.btn`, chip, schede, `.tabella`, `.tabella-contenitore`, `.avviso`, `.scheda`, `.vuoto`, focus `3px`. `PIANO_STILE_MD3.md`.
- **Micro-interazioni utili:** `menu.js` `Esc`, click fuori, `aria-expanded`, restituisce focus; `richiudibile.js` `Da sistemare`, `Perche' entra`; `movimenti.js` disabilita `Conferma` in invio; `hx-confirm` su storno/rimozione; `Cerca a mano`.
- **Safe workflow movimenti:** `Scanner`, `Da registrare`, `Anteprima`, `Conferma solo dopo aver visto cosa viene scalato`, `Giacenza ora/Dopo`, `Operazione bloccata`, `Forza e registra`, `Registrato in forzatura`, `Puoi...forzare`.
- **Tabelle PC:** `.tabella`, `overflow-x:auto`, header, divider, `Pill`, `mono`; storico documenti; giacenze; distinta.
- **Empty/error humani:** `Nessun articolo trovato`, `Nessun movimento in questo periodo`, `Distinta base vuota`, `Nessun componente...`, `Nessun modello di macchina`, `Nessun articolo in anagrafica`, `Operazione non riuscita`, `Operazione non possibile`, `ne mancano`, `confirm`.
- **Stampa:** `@media print`, `@page A4`, `tabella thead`, `Stampa`, `Stampa distinta`, `Stampa foglio di prelievo`, `Giacenze di magazzino`, `storico_stampa`, `giacenze_stampa`, `stampa/distinta`.
- **Diagnostica trasparente:** `Funziona/Non funziona`, fallback manuale, no-camera, `Protezione accesso`, `Senza password...accessibile`, `Area riservata` condizionale.
- **No console/404:** campione pulito.

**Punti deboli PC**
- **MD3 non completo:** `.btn-bottone` `min-height:40`, `.nav-voce` `min-height:40`, `.menu-navigazione .nav-voce`44, `.salta-al-contenuto` piccolo, `.percorso`12, `.aiuto`12, `.pie`12. `PIANO_STILE_MD3` vuole ≥48.
- **Typography hardcoded:** `.titolo-pagina`26, `.sottotitolo`14, `.tabella`14, `.tabella thead th`12, `.btn`14, `.btn-bottone`13, `.pie`12. Scala MD3 `text-*` non applicata. `Roboto` richiesta in CSS ma non vedo `<link>` font in `base.html`; fallback `Segoe UI/system-ui`.
- **Dark parziale:** `@media prefers-color-scheme dark` c’è, ma `base.html` ha `body class="min-h-full bg-slate-100 text-slate-900..."`, `.pie`/`.sottotitolo`/`.aiuto` hardcoded `#e2e8f0/#475569`, `.btn-bottone:hover #f1f5f9`, `.btn-bottone-pericolo #fca5a5`. In dark test `body` resta chiaro `oklch(0.968...)`, testo scuro `oklch(0.208...)`, header scuro, `main` eredita. `theme-color` fisso `#4f46e5`. `color-scheme` assente.
- **`prefers-reduced-motion` assente:** `.nav-voce`, `.btn`, `Richiudibile`, `htmx`, `movimenti` non riducono animazioni/settle. `PIANO_STILE_MD3` Fase 1.
- **Storico denso:** 12 documenti, `Righe`+`Annulla`, storno, `Forzato`, `riga-effetto`, `riga-richiesta`, tabelle; `Righe` inline JS senza `aria-expanded`, `aria-controls`. `.btn-bottone`40.
- **Diagnostica pericolosa:** `Imposta password`, `Verifica integrita`, `Ricalcola`, `VACUUM`, `Backup`, `Aggiorna da GitHub`, `Riavvia`, `Azzera` stesso livello `Strumenti power-user`; `/diagnostica/azione/azzera`, `/riavvia`, `/aggiorna`, `/imposta-password`. Nessun `hx-confirm` su tutti; `Azzera` richiede digitare `AZZERA`. Noi non cliccati.
- **Inconsistenze:** `Anagrafica` vs `/oggetti`; `Diagnosi` vs `/diagnostica`; `Modifica distinta` vs pagina `Distinta base`; `Qta'`; `Ass. fantasma/reale`; `non è disponibile` vs `non disponibile`; `operazione...non riuscita/possibile`; `Riavvia`/`Riavvia server`.
- **Focus/loading:** focus CSS buono; `hx-indicator` non usato, nessun `aria-busy`, `hx-disabled`; `htmx-indicator` di HTMX non collegato. `movimenti.js` disabilita ma feedback visivo non chiaro.
- **Area ricerca:** `area-ricerca` `hidden`, non `role=dialog`, `aria-modal`, no focus trap; `Cerca a mano`. `menu.js` invece gestisce Esc.
- **Dati sensibili in diagnostica:** `Commit`, `DB`, `Python`; ok per locale ma separare da uso corrente. Non riporto dati sensibili.

### 4. Smartphone — punti forti / punti deboli

**Punti forti smartphone**
- **Viewport:** `width=device-width, initial-scale=1, viewport-fit=cover` in `base.html`. `@media max-width:640`.
- **No overflow generale:** su `/`, `/oggetti`, `/oggetti/nuovo`, `/movimenti/carico`, `/movimenti/scarico`, `/storico`, `/macchine`, `/report/giacenze`, `/oggetti/12`, `/oggetti/12/distinta` `scrollWidth == clientWidth == 390`.
- **Navigazione compatta:** `@media max-width:640` `order:3`, `gap:2`, `nav-voce` padding 7, `font-size:13`, `.testo-pulsante display:none`, `Menu` icona. `menu.js`.
- **Menu raggiungibile:** `Menu` apre `Storico`, `Anagrafica`, `Macchine`, `Diagnosi`; `aria-expanded`; `Esc`.
- **Form:** `.scheda-griglia 1fr`, `@media max-width:640`, `.campo`, `.campo-ricerca`, `.campo-filtro`, `.campo input/select/textarea`, `font-size:16`, `min-height:48`, `width:100%`, `.azioni-modulo`, `.riga-azioni`. `Nuovo articolo` usabile.
- **Movimenti mobile:** `.btn-grande`56, `Scansiona`, `Cerca a mano`, `Ferma`, `Conferma`, `Forza e registra`, `area-video`, `mirino`, `input 16`, `textarea-cresce`, `Cerca a mano`. Fallback manuale esplicito.
- **Tabelle mobile:** `.tabella-contenitore overflow-x:auto`, `@media max-width:640`, horizontal scroll. `Righe`, `Apri`, `Distinta`, `Print`.
- **Touch reachability:** `role=tab`, `hidden`, `Menu`, `Cerca a mano`, `Chiudi`, `Identifica`, `Filtra`, `Azzera`, `Stampa`, `Scarica CSV`.
- **Dark optional:** `@media prefers-color-scheme dark`, token dark; screenshot.

**Punti deboli smartphone**
- **Nessun bottom bar reale:** header in `base.html`, `@media max-width:640 order:3`; no bottom nav `<nav>`. `menu.js` parla di pollice ma non posiziona bottom. `PIANO_STILE_MD3` Fase 3 vuole MD3 Navigation Bar mobile. `Storico/Anagrafica/Macchine/Diagnosi` dietro `Menu`.
- **Target <48px:** `.nav-voce`40, `Menu` misurato 36x40, `.menu-navigazione .nav-voce`44, `.btn-bottone`40, `Righe`/`Annulla`/`Togli`/`Apri`/`Distinta`40, `.input-quantita` misurato 84x40, `.salta-al-contenuto`114x24. `.link-codice`, `.albero-codice`, `.percorso a`, `Anagrafica`, `AssFan1`, `Componente1`, `eco5+2inox`, link in `Materiale necessario` spesso `h=15/16/20`, `link-codice` `h=15/37`. `@media max-width:640` `.testo-pulsante display:none`.
- **Tabelle strette/no card:** `@media max-width:640` hides `.col-tipo`, `.col-barcode {display:none}`. Su `/oggetti`, `/report/giacenze`, `/oggetti/12`, `/oggetti/12/distinta` info `Tipo`, `Codice a barre`, `Tipo`, `Qta` ridotti. `storico` table + `Righe`; `report` 8 colonne; `giacenze`. `@media print` non mobile.
- **Overflow concreto `/diagnostica`:** `.tabella` `Dispositivo/Lettore che verra' usato/Affidabilita'` non in `.tabella-contenitore`. `documentElement.scrollWidth=446`, `bodyScrollWidth=446`, `clientWidth=390`, `window.innerWidth=446`, `visualViewport.width=390`. Offender `table.tabella` `width=415`, `thead`, `tbody`, `tr`, `td`, `th`, `Affidabilita'`. Noi non cliccato tool pericolosi.
- **Diagnostica mobile incompleta:** `Strumenti power-user`, `Azzera`, etc. sotto tabella; no separazione; `Area riservata` condizionale; `Imposta password`.
- **Distinta mobile rischiosa:** `input-quantita`, `onchange=requestSubmit`, `hx-post`, `Togli`, `hx-confirm`, no explicit `Salva`, no `aria-live`. Touch può essere accidentale; input `min-height:40`.
- **Storico mobile:** `Righe`+`Annulla`, storno, `confirm`, no `aria-expanded`; `Annulla` 40px; `Annulla` in `/storico` vs `Annulla` form.
- **Area ricerca:** `area-ricerca`, `hidden`, no `role=dialog`, `aria-modal`, focus trap; no `Esc` handler in template; `menu.js` solo menu.
- **Loading:** no `hx-indicator`, `aria-busy`, disabilitazione persistente chiara; `Cerca a mano` `hx-trigger`, distinta `refresh-distinta`, storico `hx-post` senza indicatore. `movimenti.js` disabilita `Conferma` ma no spinner.
- **Navigation duplicata:** header `Scarico/Carico/Giacenze`, quick actions dashboard, `Montaggio`, `Storico`, `Anagrafica`, etc.
- **Safe-area:** `viewport-fit=cover`, no `env(safe-area-inset-*)`.

### 5. Problemi concreti

1. **Dashboard empty-state link errato** — `magazzino/app/template/dashboard.html` righe ~105-108: testo `scarico` punta a `/movimenti/carico`. **Correzione proposta:** `href="/movimenti/scarico"`. Non visto perché in DB ci sono movimenti, ma bug di markup.
2. **Overflow `/diagnostica` mobile** — `magazzino/app/template/diagnostica.html` righe ~96-118 `<table class="tabella">` senza `.tabella-contenitore`; `@media max-width:640` hides `.col-tipo`/`.col-barcode`. `scrollWidth 446 > clientWidth 390`.
3. **`@media max-width:640` hides data** — `magazzino/app/static/css/sorgente.css` ~1690-1694 `.col-tipo,.col-barcode{display:none}`.
4. **Auto-submit su distinta** — `magazzino/app/template/oggetti/_righe_distinta.html` `<input type=number ... onchange="this.form.requestSubmit()">` + `hx-post="/oggetti/.../distinta/quantita/..."`. Scrittura senza pulsante `Salva`, no `aria-live`. Noi non ha innescato, ma rischio UX/accessibilità.
5. **Touch target <48** — `sorgente.css` `.nav-voce`40, `.nav-pulsante` `nav-voce`, `.menu-navigazione .nav-voce`44, `.btn-bottone`40, `.btn-bottone-pericolo`, `.salta-al-contenuto`, `.link-codice`, `.albero-codice`, `.percorso`, `.input-quantita`. `PIANO_STILE_MD3` richiede ≥48.
6. **Storico `Righe` inaccessible toggle** — `magazzino/app/template/movimenti/storico.html` `<button ... onclick="...hidden=...">Righe</button>` no `aria-expanded`, `aria-controls`, no `Richiudibile`.
7. **Storico `Annulla` = storno pericoloso** — `storico.html` `POST /movimenti/id/storna`, `hx-post`, `onsubmit confirm`, `.btn-bottone-pericolo`40. Noi non cliccato. Label `Annulla` poco esplicito rispetto a `Storno`.
8. **Storico `Rimuovi Forzato`** — `POST /movimenti/id/rimuovi-forzatura`, `confirm`, noi non cliccato.
9. **`Codice articolo` filter mismatch** — `storico.html` `name=oggetto`, `type=number`, `min=1`, `aria-label=Codice articolo`, placeholder `id articolo`. Non filtra codici testuali `AssFan1`. `oggetti` ha `id`.
10. **`Togli` distinta** — `_righe_distinta.html` `POST /oggetti/id/distinta/rimuovi/...`, `hx-confirm`, `.btn-bottone-pericolo`, noi non cliccato.
11. **Dark mode body conflict** — `base.html` `bg-slate-100 text-slate-900`; `sorgente.css` `@media prefers-color-scheme dark`, `body background var(--carta) color var(--inchiostro)`. `app/template/base.html`.
12. **Dark hardcoded colors** — `.sottotitolo`, `.pie`, `.aiuto`, `.azioni-modulo`, `.btn-bottone:hover`, `.btn-bottone-pericolo`, `@media print`.
13. **No `prefers-reduced-motion`** — `sorgente.css` transitions `.nav-voce`, `.btn`; `htmx` `defaultSwapDelay`, `defaultSettleDelay`; `menu.js`; `Richiudibile`. `PIANO_STILE_MD3` Fase 1.
14. **Loading states insufficient** — no `hx-indicator`, `aria-busy`, `hx-disabled` in templates; `movimenti.js` disables `Conferma`/`Forza`, `Scansiona`, etc.; `distinta` `hx-trigger refresh-distinta`, `Cerca a mano` `hx-trigger input changed delay:250ms`.
15. **Modal `area-ricerca` not semantic modal** — `movimenti/schermata.html` `area-ricerca hidden`, `btn-chiudi-ricerca`, no `role=dialog`, `aria-modal`, focus trap, Escape, restore focus.
16. **`Diagnostica` `Area riservata`** — `diagnostica.html` if `not autenticato`; `/diagnostica/sblocca`; no rendering now. Noi non impostata password. `Azzera` `/diagnostica/azione/azzera`.
17. **Power-user separation** — `diagnostica.html` `Protezione accesso`, `Strumenti power-user`, `Azzera database`, no `<hr>`, no `btn-pericolo` for all dangerous, `Aggiorna da GitHub` `btn-primario`. Noi non cliccato.
18. **MD3 incomplete** — tokens presenti in `sorgente.css`, `app.css`, `base.html`; `btn-bottone`, `nav-voce`, `.percorso`, `.pie`, `.sottotitolo`, `.aiuto`, hardcoded hex; `.titolo-pagina`26/22.
19. **Roboto not visibly loaded** — CSS `font-family:"Roboto","Segoe UI",system-ui...`; `base.html` no font `<link>`. Not a 404 in capture.
20. **No bottom nav** — `base.html`, `menu.js`, `@media max-width:640`.
21. **No safe area** — `viewport-fit=cover`, no `env(safe-area-inset-*)`.
22. **Print not verified** — `@media print`, `@page`, `.tabella thead`, print templates; no `media=print` screenshot.
23. **`Cerca a mano` modal `aria`** — `area-ricerca`, `hx-target`, `hx-swap`, no focus.
24. **`onchange` auto GET `/oggetti`** — `oggetti/lista.html` `onchange=this.form.submit()`. Not data-write but can be intrusive on mobile; `Cerca` also present.
25. **`Qta' per pezzo` snapshot vs value** — `_righe_distinta.html` `value=componente.quantita`, compact snapshot can hide value; input h=40.

### 6. Suggerimenti prioritizzati

#### P0 — bloccanti / rapidi da correggere

1. **Correggere empty-state link `scarico`.**  
   - **Cosa:** in `magazzino/app/template/dashboard.html`, cambiare `<a href="/movimenti/carico">scarico</a>` in `<a href="/movimenti/scarico">scarico</a>`.  
   - **Dove:** `magazzino/app/template/dashboard.html`, blocco `Ancora nessun movimento`.  
   - **Perché:** oggi utente senza movimenti clicca `scarico` e finisce su `Carico`. Errore di orientamento e sicurezza workflow.  
   - **Sforzo:** basso.

2. **Rimuovere auto-submit su quantità distinta; richiedere salvataggio esplicito.**  
   - **Cosa:** in `magazzino/app/template/oggetti/_righe_distinta.html`, togliere `onchange="this.form.requestSubmit()"`; aggiungere `Salva`/`Aggiorna quantità`; mantenere `min=1`; aggiungere `aria-live="polite"` e `hx-indicator`. Non inviare `POST` su `change`.  
   - **Dove:** `magazzino/app/template/oggetti/_righe_distinta.html`; eventuale `magazzino/app/static/js/richiudibile.js` o nuovo `distinta.js` (ma non logica backend).  
   - **Perché:** su mobile touch/accidental `change` può scrivere su distinta senza conferma visibile. `Togli` ha già `hx-confirm`, ma `quantita` no.  
   - **Sforzo:** medio.

3. **Correggere `/diagnostica` mobile table overflow + non nascondere colonne.**  
   - **Cosa:** wrappare `<table class="tabella">` in `<div class="tabella-contenitore">`; o convertire in card; non `display:none` `Tipo`/`Codice a barre`. Per `/diagnostica`, card `Dispositivo/Lettore/Affidabilita'`.  
   - **Dove:** `magazzino/app/template/diagnostica.html`; `magazzino/app/static/css/sorgente.css` `@media max-width:640`; `magazzino/app/template/oggetti/lista.html`; `magazzino/app/template/report/giacenze.html`.  
   - **Perché:** `/diagnostica` `scrollWidth=446 > 390`; `@media` hides data.  
   - **Sforzo:** basso/medio.

4. **Riparare dark mode body.**  
   - **Cosa:** `base.html` `<body class="min-h-full antialiased">` senza `bg-slate-100 text-slate-900`; `@layer base body{background:var(--carta);color:var(--inchiostro)}`; `color-scheme: light dark`. `theme-color` light/dark. `@media print` `#fff !important`.  
   - **Dove:** `magazzino/app/template/base.html`; `magazzino/app/static/css/sorgente.css`.  
   - **Perché:** dark tokens oggi cancellati da utility; `body` resta chiaro, testo scuro.  
   - **Sforzo:** basso.

#### P1 — miglioramento evidente

1. **Target touch ≥48px ovunque.**  
   - **Cosa:** `.nav-voce{min-height:48}`, `.nav-pulsante`, `.menu-navigazione .nav-voce`, `.btn-bottone`, `.btn-bottone-pericolo`, `.link-codice`, `.albero-codice`, `.percorso a`, `.salta-al-contenuto`, `.input-quantita`, `.btn-bottone` `Righe/Annulla/Togli/Apri/Distinta`. `@media max-width:640 .testo-pulsante` no; `Menu` no icona-only senza nome.  
   - **Dove:** `magazzino/app/static/css/sorgente.css`; `magazzino/app/template/base.html`; `magazzino/app/template/movimenti/storico.html`; `_righe_distinta.html`; `oggetti/lista.html`.  
   - **Perché:** misurati 24/36/40/44/h15/h16/h20 <48. `PIANO_STILE_MD3` richiede ≥48, uso con mani occupate.  
   - **Sforzo:** basso.

2. **`Righe` accessible toggle; usare `Richiudibile`.**  
   - **Cosa:** `Richiudibile.collega('doc-btn-id','doc-id')`, `aria-expanded`, `aria-controls`, class `.btn-bottone`, no inline `onclick`.  
   - **Dove:** `magazzino/app/template/movimenti/storico.html`; `magazzino/app/static/js/richiudibile.js`.  
   - **Perché:** screen reader non sa se `doc-id` è aperto.  
   - **Sforzo:** basso.

3. **`Codice articolo` filter usare codice reale, non numeric `id`.**  
   - **Cosa:** `<input type="search" name="codice">`, non `number`, label `Codice articolo`, placeholder `Codice`, backend filtra su `oggetto.codice`; mantenere `name=oggetto` id se serve.  
   - **Dove:** `magazzino/app/template/movimenti/storico.html`; route `app/routes` `/storico`.  
   - **Perché:** `AssFan1`, `MV-EST-163301`, `Componente1` sono codici alfanumerici.  
   - **Sforzo:** medio.

4. **Mobile tables → card responsive, non hide.**  
   - **Cosa:** `@media max-width:640` convertire `.tabella` in `display:block` + `::before attr(data-label)`, card per riga, `overflow-x` fallback; no `.col-tipo`/`.col-barcode display:none`; `storico` card con `n.`, tipo, riferimento, `Righe`; `giacenze` card con `Giacenza`, `Disponibile`, `Prezzo`, `Fornitore`.  
   - **Dove:** `magazzino/app/static/css/sorgente.css`; `dashboard.html`; `movimenti/storico.html`; `report/giacenze.html`; `oggetti/lista.html`.  
   - **Perché:** mobile no overflow ma dati nascosti, righe lunghe.  
   - **Sforzo:** medio/alto.

5. **MD3 bottom navigation mobile.**  
   - **Cosa:** `<nav class="bottom-navigation" aria-label="Navigazione mobile">` con `Dashboard`, `Scarico`, `Carico`, `Giacenze`, `Menu`; `position:fixed;bottom:0`, `env(safe-area-inset-bottom)`, `padding-bottom`, body `padding-bottom`. `Menu` apre drawer `role=dialog`.  
   - **Dove:** `magazzino/app/template/base.html`; `magazzino/app/static/css/sorgente.css`; `menu.js`.  
   - **Perché:** `PIANO_STILE_MD3` Fase 3; smartphone con mani occupate; oggi nav in header.  
   - **Sforzo:** medio.

6. **Loading + `aria-busy` + `hx-indicator`.**  
   - **Cosa:** `hx-indicator`, `hx-disabled-elt`, `aria-busy`, disabilitare pulsante fino a `htmx:afterRequest`, `role=status`. `Cerca a mano`, distinta, storico, movimenti, `Cerca a mano` `hx-trigger`. `htmx-indicator`.  
   - **Dove:** `movimenti/schermata.html`; `oggetti/distinta.html`; `oggetti/_righe_distinta.html`; `movimenti/storico.html`; `movimenti.js`; `sorgente.css`.  
   - **Perché:** no perceived loading; risk double submit.  
   - **Sforzo:** basso/medio.

7. **`area-ricerca` modal accessibile.**  
   - **Cosa:** `<dialog>`, `role=dialog`, `aria-modal=true`, `aria-labelledby`, focus trap, `Esc`, restore focus, `hx-indicator`. `Chiudi` `.btn`.  
   - **Dove:** `magazzino/app/template/movimenti/schermata.html`; `movimenti.js`.  
   - **Perché:** `Cerca a mano` critico su mobile; no keyboard/touch semantics.  
   - **Sforzo:** medio.

8. **`prefers-reduced-motion`.**  
   - **Cosa:** `@media (prefers-reduced-motion: reduce){*{animation-duration:.01ms!important;transition-duration:.01ms!important;scroll-behavior:auto!important}}`; `htmx` `defaultSwapDelay=0`, `defaultSettleDelay=0`.  
   - **Dove:** `sorgente.css`; `base.html`.  
   - **Perché:** `PIANO_STILE_MD3`; accessibilita.  
   - **Sforzo:** basso.

9. **Separare diagnostica power-user.**  
   - **Cosa:** `Protezione accesso` separata; `Strumenti power-user` `<section class="danger-zone">`; `Azzera` `<details>` + `hx-confirm` + `AZZERA`; `Riavvia`, `Aggiorna da GitHub`, `Azzera`, `Ricalcola`, `VACUUM` `btn-pericolo`; `Imposta password` not called by agent; no `Azzera` stesso `.azioni-rapide`.  
   - **Dove:** `magazzino/app/template/diagnostica.html`; `sorgente.css`.  
   - **Perché:** evitare errori su `/diagnostica/azione/azzera`, `/riavvia`, `/aggiorna`, `/imposta-password`.  
   - **Sforzo:** basso/medio.

10. **`Storico` storno label + confirmation.**  
    - **Cosa:** `Annulla` → `Storno`, `btn-pericolo`, `aria-label="Storno documento n..."`, `hx-confirm` mantenuto, `aria-busy`, no `onsubmit` nativo duplicato.  
    - **Dove:** `magazzino/app/template/movimenti/storico.html`; `sorgente.css`.  
    - **Perché:** `Annulla` ambiguo; dangerous 40px.  
    - **Sforzo:** basso.

#### P2 — revisione più ampia

1. **Completare MD3 tokenization.**  
   - **Cosa:** `text-display-large`, `text-headline-medium`, `text-title-large`, `text-body-medium`, `text-label-large`; `.titolo-pagina` non hardcoded; `.sottotitolo`, `.aiuto`, `.pie`, `.percorso` via `var(--md-sys-color-on-surface-variant)`; `.btn-bottone` MD3 `text`; `.menu` `surface-container-high`, `elevation-2`; chips.  
   - **Dove:** `sorgente.css`; `app.css` rigenerato; `base.html`; `PIANO_STILE_MD3.md` Fase 1-4.  
   - **Perché:** coerenza.  
   - **Sforzo:** medio/alto.

2. **Caricare Roboto.**  
   - **Cosa:** `<link rel="preconnect">` + `@font-face`/font `@import`, no dependency runtime se non già incluso; fallback `Segoe UI`.  
   - **Dove:** `base.html`; `sorgente.css`.  
   - **Perché:** `font-family Roboto` senza inclusione.  
   - **Sforzo:** basso.

3. **Palette contrast review light/dark.**  
   - **Cosa:** `--md-sys-color-on-surface-variant`, `outline`, `outline-variant`, `error`, `surface-*`, `--accento`, `--pericolo`, `--ok`; no hardcoded `#475569/#e2e8f0/#cbd5e1/#fca5a5`. `pill`, `etichetta`, `riga-sotto-scorta`, `segno-negativo`.  
   - **Dove:** `sorgente.css`.  
   - **Perché:** `PIANO_STILE_MD3` alto contrasto Redmi 14C.  
   - **Sforzo:** medio.

4. **Print curation.**  
   - **Cosa:** print `A4`, `@page`, no nav/header/footer `.azioni-*`, `.btn`, `.menu`, `.scanner`; `tabella thead`, `page-break-inside:avoid`, `overflow:visible`, `width:100%`, `.tabella-stampa`, `.col-contato`, `.corpo-stampa`; verifica `media=print`.  
   - **Dove:** `sorgente.css @media print`; `magazzino/app/template/stampa/distinta.html`; `movimenti/storico_stampa.html`; `report/giacenze_stampa.html`; `giacenze_stampa_indice.html`; `macchina_stampa.html`; `macchine.html`.  
   - **Perché:** stampa/report professionali.  
   - **Sforzo:** medio.

5. **Human empty/error states.**  
   - **Cosa:** `Nessun articolo`, `Nessun movimento`, `Distinta vuota`, `Nessun modello`, `Nessun risultato` + azione; `avviso-errore` `Operazione non riuscita`, `causa`, `cosa fare`, `Riprova`, `contatto`; `role=alert`, `aria-live`.  
   - **Dove:** `dashboard.html`; `oggetti/lista.html`; `movimenti/storico.html`; `movimenti/_errore.html`; `movimenti/_anteprima.html`; `macchine/lista.html`; `report/giacenze.html`; `oggetti/_righe_distinta.html`.  
   - **Perché:** orientamento.  
   - **Sforzo:** basso/medio.

6. **`PartFlow` naming + breadcrumb.**  
   - **Cosa:** `PartFlow`, `nome_app`, breadcrumb `Anagrafica / AssFan1 / distinta`, `aria-current=page`, `Diagnosi` vs `Diagnostica`, `Anagrafica` vs `/oggetti`.  
   - **Dove:** `base.html`; `oggetti/dettaglio.html`; `oggetti/distinta.html`.  
   - **Perché:** coerenza.  
   - **Sforzo:** basso.

7. **Safe area + density.**  
   - **Cosa:** `env(safe-area-inset-*)`, `viewport-fit=cover`, `padding-bottom`, `@media max-width`.  
   - **Dove:** `base.html`; `sorgente.css`.  
   - **Perché:** mobile.  
   - **Sforzo:** basso.

8. **Regenerate CSS + bump cache.**  
   - **Cosa:** `app.css` da `sorgente.css`, `versione_static` `app/config.py`.  
   - **Dove:** `magazzino/app/static/css/app.css`; `magazzino/app/config.py`.  
   - **Perché:** `app.css` servito `/static/css/app.css?v=...`.  
   - **Sforzo:** basso. (Noi non lo fatto.)

### 7. Quick win

1. **Fix `scarico` → `/movimenti/scarico`** in `magazzino/app/template/dashboard.html`.
2. **Rimuovi `onchange="this.form.requestSubmit()"`** su `quantita` in `magazzino/app/template/oggetti/_righe_distinta.html`, aggiungi `Salva`.
3. **Wrappa `/diagnostica` table in `.tabella-contenitore`** e non nascondere `.col-tipo`/`.col-barcode`.
4. **`min-height:48px`** per `.nav-voce`, `.btn-bottone`, `.nav-pulsante`, `.salta-al-contenuto`, `.link-codice`.
5. **`aria-expanded/aria-controls` per `Righe`** in `storico.html` usando `richiudibile.js`.
6. **Dark:** `base.html` no `bg-slate-100 text-slate-900`, `body` `var(--carta)/var(--inchiostro)`.
7. **`@media (prefers-reduced-motion: reduce)`.**
8. **`hx-indicator` + `aria-busy`.**

### 8. Non fare

- **Non modificare file applicativi, non commit, non push, non installare, non `.env`, non `.venv`, non `app.css` senza rigenerare da `sorgente.css`, non `versione_static` senza cache invalidation.** Nessuna modifica al codice applicativo; questo report viene aggiunto al `.MD`.
- **Non cliccare/attivare azioni distruttive:** `/diagnostica/azione/azzera`, `/diagnostica/azione/riavvia`, `/diagnostica/azione/aggiorna`, `/diagnostica/imposta-password`, `/diagnostica/sblocca`, `/diagnostica/blocca`, `/diagnostica/azione/*`, `Azzera`, `Riavvia server`, `Aggiorna da GitHub`, `Ricalcola giacenze`, `VACUUM`, `Backup`, `Annulla`/storno `/movimenti/id/storna`, `Rimuovi Forzato`, `Togli`, `Conferma`, `Forza e registra`, `Crea articolo`, `Salva`.
- **Non impostare password diagnostica.** Non `/diagnostica/imposta-password`. `Area riservata` se compare: solo segnalare. Noi non trovata. `/diagnostica` accessibile senza password.
- **Non scrivere sul DB** `dati/magazzino.db`; `Cerca`, `snapshot`, `screenshot`, `console`, `network`, `eval` read-only.
- **Non usare browser esterno, non credenziali GitHub, non token.**
- **Non rimuovere `Cerca a mano`.** Scanner non deve essere unica via; `lettore-barcode.js`, `diagnostica.js`, `movimenti.js`.
- **Non nascondere dati su mobile per semplificare.** Usare card, no `display:none` `col-tipo`/`col-barcode`.
- **Non rendere auto-submit più aggressivo.** `_righe_distinta` `onchange` già rischioso; `oggetti` `tipo` GET ok ma separare. Non `onchange requestSubmit` per scritture.
- **Non rimuovere conferme.** `hx-confirm`, `onsubmit confirm`, `AZZERA`, `btn-pericolo`.
- **Non disattivare focus.** `:focus-visible`, `salta-al-contenuto`, `aria-*`, `role=tab`, `aria-expanded`, `menu.js`.
- **Non rompere HTMX.** `hx-*`, `refresh-distinta`, `hx-trigger`, `hx-target`, `hx-swap`, `hx-post`, `hx-get`. `PIANO_STILE_MD3`: solo classi/markup, logica invariata.
- **Non introdurre dipendenze runtime** senza esplicita approvazione. `PIANO_STILE_MD3`.
- **Non rompere dark in light.** Light default; dark verificato.
- **Non rimuovere `@media print`** / stampa.
- **Non cambiare route/test.** `PIANO_STILE_MD3`.
- **Non fermare server pre-esistente.** Noi avviato PID 7220 e fermato solo quello. Noi non `/riavvia`.
- **Non `emulate` lasciato**; reset fatto. Tab chiusa.

**Conclusione:** app già ha basi MD3 e workflow safe, ma su mobile target <48, no bottom nav, `/diagnostica` overflow, `@media` hides data, auto-submit distinta, dark incompleto, loading/modal incompleti, storico `Righe`, filter `Codice`, empty-state link, print non verificata. Nessun errore console/404 nel campione, nessun `Area riservata`, nessun certificato, no DB write.
