# Piano d'azione UI/UX — consolidamento delle review

**Stato:** bozza pronta per il primo commit sul branch `ui/md3-polish`.

## Fonti

Questo piano mette insieme i risultati di **tre review indipendenti**:

- `REVIEW_UI_USABILITY.md`
  - Report 1 — **Hy4 flash Free** (subagent OpenCode, browser integrato)
  - Report 2 — **Nemotron 3.5 Super VL Free** (sessione alternativa)
  - Report 3 — **AI assistant** (terza sessione, browser integrato)
- `PIANO_STILE_MD3.md` (piano preesistente, Fase 0–6)

Le review sono indipendenti e in parte sovrapposte. Dove dissonano, sotto è indicata la decisione di sintesi. Il Report 3 ha portato **tre bug funzionali P0** non emersi nelle prime due: link empty-state sbagliato, auto-submit su quantità distinta, overflow reale di `/diagnostica` su mobile.

---

## Branch di lavoro (confermato)

**Branch:** `ui/md3-polish`, creato da `master`.

`master` contiene il lavoro di anonimizzazione del repo ed è sincronizzato con GitHub: non va usato per sperimentazioni grafiche. Tutto il lavoro UI/UX va sul branch; il merge su `master` solo a lavoro finito o su richiesta esplicita.

Il **primo commit del branch** contiene:
- `REVIEW_UI_USABILITY.md` (tre report firmati)
- `PIANO_AZIONI_UI.md` (questo piano)

> Gli screenshot "prima" sono in `C:\Users\iglin\AppData\Local\Temp\opencode\ui-review\`. Non vanno committati: contengono la barra degli indirizzi di `localhost` e, in alcuni, la rete locale.Restano come baseline locale.

---

## Decisioni di sintesi tra i report

| Tema | Report 1 | Report 2 | Report 3 | Decisione |
|---|---|---|---|---|
| Dark mode | Rotto: KPI invisibili, classi hardcoded | Opzionale/toggle, P2 | Body conflict, colori hardcoded, `theme-color` fisso | **Bug P0 da correggere subito**; toggle completo resta P2 |
| `/diagnostica` | «Area riservata» (server stale) | Accessibile, HTTPS ok | Accessibile senza password; ma **overflow 446 > 390** | Niente password; **wrappare tabella** in `.tabella-contenitore` |
| Target 48px | Nav 40, Menu 36, bottoni riga 40 | `.btn` e tab già 48/52 | Misurati 24/36/40/44/15/16/20 | Correggere le classi non conformi, non i `.btn` già ok |
| Tabelle mobile | Scroll senza indicazione, colonne nascoste, codici spezzati | 8+ colonne illeggibili | Colonna hidden + overflow reale | **Card su mobile** + affordance "Scorri →"; non nascondere dati |
| Auto-submit distinta | — | — | `onchange="...requestSubmit()"` scrive senza `Salva` | **P0**: rimuovere auto-submit, aggiungere salvataggio esplicito |
| Empty-state link | — | — | `scarico` punta a `/movimenti/carico` | **P0**: correggere a `/movimenti/scarico` |
| "Annulla" = storno | Ambiguo e rischioso, P0 | Azioni distruttive senza conferma | `POST /movimenti/id/storna`, `Annulla` 40px | Rinominare **Storna** + conferma; `Azzera` → `Azzera filtri` |
| Loading | Ricerca senza feedback | Nessuno spinner | No `hx-indicator`/`aria-busy` | Indicatori su azioni principali |
| Contrasto | Critico in dark e a 450 nit | Grigi su chiaro | Hex hardcoded | Scurire grigi e validare entrambi i temi |
| Tipografia | Hardcoded sparsa | Hardcoded, P1 | `text-*` non applicata, Roboto non caricata | Token MD3 + caricare font |
| Bottom nav | Assente, P1 | Assente, P1 | Assente, `menu.js` non posiziona | Navigation Bar MD3 su mobile |
| Stati interattivi | `aria-current` mancante | `:active`/focus mancanti | `Righe` senza `aria-expanded`, no reduced-motion | `aria-current`, pressed, focus, reduced-motion |
| `Codice articolo` filter | — | — | Usa `id` numerico, non codice alfanumerico | Filtrare su `oggetto.codice` |
| Ricerca a mano | Copre footer, senza sheet | — | `area-ricerca` senza `role=dialog`/focus trap | Dialog/sheet con Esc e focus |
| Power-user diagnostica | Azioni pericolose accanto ad altre | Azioni distruttive | Tutte nello stesso livello | Separare in `danger-zone` |
| Stampa | Non verificabile | `@media print` già curato | Non verificata in `media=print` | Verifica reale con template dedicati |
| Nuove dipendenze | Vietato | Vietato | Vietato | Confermato: solo CSS/Tailwind esistenti |

---

## Fasi di intervento

### Fase A — Quick fix / P0 (primo commit di codice)

Obiettivo: correggere errori funzionali, rischi di scrittura accidentale, leggibilità e orientamento.

**A1. Bug funzionali e rischi**
1. **Empty-state link**: in `dashboard.html`, `scarico` → `/movimenti/scarico` (oggi punta a `/movimenti/carico`).
2. **Distinta quantità**: rimuovere `onchange="this.form.requestSubmit()"` da `_righe_distinta.html`; aggiungere pulsante **Salva** esplicito, `aria-live` e indicatore. Mantenere `min=1`.
3. **Etichette rischiose**: `Annulla` → `Storna` (con conferma) e `Azzera` → `Azzera filtri` in `storico.html`; valutare lo stesso per `Togli` nella distinta.
4. **Power-user**: separare `Azzera`, `Riavvia`, `Aggiorna da GitHub`, `Ricalcola`, `VACUUM` in una zona pericoli con stile `btn-pericolo`; mantenere le conferme esistenti.

**A2. Blocchi visivi**
5. **Dark mode**: rimuovere `bg-slate-100 text-slate-900` da `base.html`; `body` usa `var(--carta)` / `var(--inchiostro)`; aggiungere `color-scheme: light dark`; allineare `.sottotitolo`, `.pie`, `.aiuto`, `.btn-bottone:hover`, `.riquadro-etichetta`, etichette KPI e `theme-color`.
6. **Target touch**: `min-height: 48px` per `.nav-voce`, `.nav-pulsante`, `.menu-navigazione .nav-voce`, `.btn-bottone`, `.btn-bottone-pericolo`, `.salta-al-contenuto`, `.input-quantita`, link codice/percorso. Menu mobile almeno 48px. Non toccare `.btn` già conforme.
7. **Overflow `/diagnostica`**: wrappare la tabella (Dispositivo / Lettore / Affidabilità) in `.tabella-contenitore` o convertirla in card; riportare `scrollWidth` a 390.
8. **Dati nascosti su mobile**: non usare `.col-tipo, .col-barcode { display: none }`; riportare il badge `Carico/Scarico` nella dashboard e tipo/barcode in anagrafica/report.
9. **Orientamento**: `aria-current="page"` sulla voce attiva; breadcrumb uniforme; `aria-expanded`/`aria-controls` per `Righe` usando `richiudibile.js`.
10. **Contrasto**: scurire `.aiuto`, `.etichetta-scheda`, `.sottotitolo` e testo tabelle; verificare a 450 nit.

**Accettazione:** nessun link empty-state errato; nessuna scrittura su `change`; nessun overflow su `/diagnostica`; dark leggibile; target ≥48px; azioni distruttive rinominate e separate; test passati.

### Fase B — Fondamenta MD3 / Fase 1–2 del piano esistente

1. Verificare/applicare i token MD3 in `sorgente.css` (colori, tipografia, forma, elevazione, motion).
2. Sostituire le dimensioni hardcoded principali con la scala `text-*`.
3. Caricare Roboto/Roboto Flex (preconnect/font) con fallback `Segoe UI`.
4. `theme-color` light/dark, `color-scheme`, `prefers-reduced-motion` (anche HTMX `defaultSwapDelay`/`defaultSettleDelay`).

**Accettazione:** token usati in `base.html` e componenti base; font coerente; nessuna regressione grave.

### Fase C — Componenti e template / Fase 3–4 del piano esistente

1. **Bottom navigation** MD3 su mobile con `env(safe-area-inset-*)`; top bar + drawer su desktop.
2. **Tabelle → card** su mobile per `oggetti/lista.html`, `report/giacenze.html`, `movimenti/storico.html`, `oggetti/12/distinta`; nessuna colonna nascosta.
3. **Affordance di scorrimento** (gradiente + "Scorri →") sulle tabelle che restano scrollabili.
4. **Loading states**: `hx-indicator`, `hx-disabled-elt`, `aria-busy`, `role=status`; disabilitare fino a `htmx:afterRequest`.
5. **Sheet di ricerca**: `area-ricerca` come `<dialog>`/`role=dialog` con `aria-modal`, focus trap, Esc, restore focus.
6. **Stati `:active` e focus** su pulsanti, campi e link.
7. **`white-space: nowrap`** + ellissi sui codici.
8. **Filtro `Codice articolo`**: da `type=number`/`id` a codice alfanumerico (`AssFan1`, ecc.).
9. **Form lunghi** raggruppati in sezioni richiudibili.
10. **Un solo primario** per vista; azioni secondarie testuali.
11. **Stati vuoti** con azione successiva e messaggi `role=alert`.

**Accettazione:** nessuno scroll orizzontale nelle tabelle principali su 390px; nessuna scrittura accidentale; gerarchia chiara; test passati.

### Fase D — Dark theme completo e accessibilità / Fase 5

1. Toggle o `prefers-color-scheme` con default chiaro.
2. Audit contrasto su entrambi i temi.
3. Ordine focus, etichette, annunci HTMX.
4. Verifica reale su Redmi 14C.

### Fase E — Build e verifica finale / Fase 6

1. Ricompilare `app.css` da `sorgente.css` (Tailwind, solo sviluppo).
2. Aggiornare `versione_static` in `app/config.py`.
3. Verifica flusso di stampa reale con template dedicati.
4. `pytest -q` e verifica funzionale su HTTPS.

---

## Cosa NON fare

- Non committare su `master`: tutto va su `ui/md3-polish`.
- Non committare screenshot con IP/barra indirizzi nel repo.
- Non aggiungere dipendenze runtime: HTMX + CSS/Tailwind bastano.
- Non risolvere il dark mode con `!important` o nuovi colori fissi: usare i token.
- Non usare "Annulla" per lo storno.
- Non usare `onchange` per scritture: niente auto-submit su quantità/distinta.
- Non nascondere colonne con `display:none` su mobile: meglio card o informazione inline.
- Non allargare il padding delle tabelle per far stare i bottoni: peggiora lo scroll.
- Non rimuovere `Cerca a mano`, le conferme, i ruoli ARIA o il focus visibile.
- Non rompere HTMX: solo classi/markup, logica invariata.
- Non toccare diagnostica/password/DB durante le review.
- Non fermare un server pre-esistente.
- Non fare commit o push senza richiesta esplicita (eccetto il primo commit del branch, qui richiesto).

---

## Prossimi passi

1. ✅ Branch `ui/md3-polish` creato.
2. Primo commit del branch: `REVIEW_UI_USABILITY.md` + `PIANO_AZIONI_UI.md`.
3. Procedere con la **Fase A** e fare un commit separato per fase.
4. Solo a lavoro finito (o su richiesta), merge su `master` e push.
