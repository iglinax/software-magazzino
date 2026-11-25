# Piano: adozione dello stile grafico Material Design 3 (MD3)

Obiettivo: rinnovare l'interfaccia dell'applicazione di magazzino adottando
Material Design 3 come sistema di token e componenti, mantenendo i requisiti
di leggibilita' in magazzino (alto contrasto, bersagli >= 48px, uso su Redmi
14C a 450 nit). Il piano e' suddiviso in fasi indipendenti, implementabili
una alla volta senza rompere le funzionalita' esistenti.

Vincoli:
- Nessuna nuova dipendenza runtime: solo CSS/Tailwind.
- Mantenere HTMX e JavaScript esistenti: cambiare classi/markup, non logica.
- Conservare i test automatici (rotte e markup essenziali invariati).
- Non fare commit su GitHub fino a esplicita richiesta.

---

## Fase 0 - Preparazione e baseline

Scopo: creare un punto di partenza misurabile.

Attivita':
- Creare un branch/worktree dedicato allo styling MD3.
- Fare screenshot delle pagine principali (dashboard, oggetti, movimenti, report)
  su PC e telefono come riferimento "prima".
- Verificare il processo di build CSS (Tailwind) e il valore di
  `versione_static` in config.
- Definire la palette aziendale di base (colore primario) da usare come seed
  per i token MD3.

Output:
- Branch `style/md3`.
- Documento con screenshot "prima".

---

## Fase 1 - Token MD3 (fondamenta)

File coinvolti:
- `magazzino/app/static/css/sorgente.css`
- `magazzino/app/static/css/app.css` (rigenerato)
- `magazzino/app/template/base.html`

Attivita':
- Introdurre variabili CSS MD3 in `:root`:
  - Colori: `--md-sys-color-primary`, `primary-container`,
    `secondary`, `secondary-container`, `tertiary`, `tertiary-container`,
    `error`, `error-container`, `surface`, `surface-container`,
    `surface-container-low`, `surface-container-high`,
    `on-primary`, `on-surface`, `on-surface-variant`, `outline`,
    `outline-variant`.
  - Tipografia: famiglia `Roboto`/`Roboto Flex`, scala
    display/headline/title/body/label con size, weight, line-height.
  - Forme: `--md-sys-shape-corner-none/xs/sm/md/lg/xl/full`.
  - Elevazione: `--md-sys-elevation-level0..5`.
  - Motion: durate 100/200/300ms + easing standard/decelerate/accelerate.
- Mappare i colori attuali (blu/slate) ai ruoli MD3 mantenendo contrasto alto.
- Aggiungere supporto a `prefers-reduced-motion`.

Criteri di accettazione:
- Le variabili sono presenti e usate almeno in `base.html`.
- Nessuna regressione visiva grave (layout intatto).

---

## Fase 2 - Tipografia e base HTML

File coinvolti:
- `magazzino/app/template/base.html`
- `magazzino/app/static/css/sorgente.css`

Attivita':
- Impostare il font MD3 (Roboto/Roboto Flex) come font principale.
- Aggiornare `theme-color` per light/dark.
- Introdurre classi di testo MD3 (`text-display-large`,
  `text-headline-medium`, `text-title-large`, `text-body-medium`,
  `text-label-large`) e sostituire le dimensioni hardcoded principali.
- Mantenere grassetto e monospace per codici/barcode.

Criteri di accettazione:
- Titoli e testi usano la scala MD3.
- Leggibilita' su telefono invariata o migliorata.

---

## Fase 3 - Componenti principali (mappatura 1:1)

File coinvolti:
- `magazzino/app/static/css/sorgente.css`
- Template che usano le classi (vedi Fase 4)

Attivita':
- App bar/top bar: superficie tonale, titolo, azioni, menu.
- Navigazione:
  - Mobile: bottom navigation (MD3 Navigation Bar).
  - Desktop: top bar + menu/drawer.
- Pulsanti: filled, outlined, text, FAB; stati hover/pressed/focus con
  stato tonale (no ripple complesso).
- Campi: outlined text fields con label flottante, stato errore/helper.
- Card/schede: `surface-container`, elevazione 1, angoli 12px.
- Chips/etichette: chip filled/outlined per tipo articolo.
- Tabelle: liste MD3 con righe, divider, stati selezionati.
- Dialog/avvisi: `surface-container-high`, elevazione 3, pulsanti text.
- Pill/giacenze: badge MD3 (primary/secondary container).
- Menu contestuale: menu MD3 con elevazione 2.

Criteri di accettazione:
- Tutti i componenti base hanno equivalenti MD3.
- Stati focus visibili e contrasto mantenuto.

---

## Fase 4 - Aggiornamento template HTML

File coinvolti:
- `magazzino/app/template/base.html`
- `magazzino/app/template/oggetti/*`
- `magazzino/app/template/movimenti/*`
- `magazzino/app/template/macchine/*`
- `magazzino/app/template/report/*`
- `magazzino/app/template/dashboard.html`
- Altri template in `magazzino/app/template/`

Attivita':
- Sostituire le classi CSS vecchie con le nuove classi MD3.
- Mantenere HTMX: solo classi, nessuna logica JS nuova.
- Verificare responsive: mobile bottom nav, desktop top bar + drawer.
- Aggiornare colori di stato (ok/errore/warning) ai ruoli MD3.

Criteri di accettazione:
- Tutte le pagine principali usano i componenti MD3.
- Nessuna pagina rotta (rotte e contenuti invariati).

---

## Fase 5 - Dark theme (opzionale)

File coinvolti:
- `magazzino/app/static/css/sorgente.css`
- `magazzino/app/template/base.html`
- Eventuale impostazione in `config.py`/template impostazioni

Attivita':
- Implementare tema scuro MD3 con toggle o `prefers-color-scheme`.
- Default rimane chiaro per uso in magazzino; dark disponibile su richiesta.
- Verificare contrasto e leggibilita' in dark mode.

Criteri di accettazione:
- Toggle funzionante (se implementato) o rispetto automatico della preferenza.
- Contrasto conforme in entrambi i temi.

---

## Fase 6 - Build e verifica finale

File coinvolti:
- `magazzino/app/static/css/app.css`
- `magazzino/app/config.py` (versione_static)

Attivita':
- Compilare `app.css` da `sorgente.css` (Tailwind).
- Aggiornare `versione_static` per invalidare la cache.
- Test manuali su PC e Redmi 14C: contrasto, target 48px, scanner, tabelle.
- Eseguire la suite di test automatici.

Criteri di accettazione:
- CSS compilato e servito correttamente.
- Test automatici superati.
- Nessuna regressione funzionale.

---

## Note operative

- Ogni fase dovrebbe essere un commit separato (solo quando richiesto).
- Mantenere un branch dedicato per poter tornare indietro facilmente.
- Priorita' consigliata: Fase 1 -> Fase 2 -> Fase 3 -> Fase 4 -> Fase 6.
  La Fase 5 (dark theme) e' opzionale e puo' essere rimandata.
- Verificare sempre su dispositivo reale (Redmi 14C) prima di chiudere una fase.