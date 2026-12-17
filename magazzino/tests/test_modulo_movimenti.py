"""Prova del modulo movimenti.js fuori dal browser.

Perche' serve, e perche' non basta il resto dei test.

Il pulsante "Conferma" non faceva nulla: `movimenti.js` usava `tipo_pagina`
(nome Python) mentre la variabile JavaScript si chiamava `tipoPagina`. Il
ReferenceError cadeva dentro una funzione `async`, quindi la promise si
rigettava in silenzio: **nessun test Python se ne accorgeva**, perche' i test
verificano il server, non il codice che gira nel browser.

Qui il file viene fatto girare davvero, in un DOM finto, e si ricostruisce il
percorso dell'operatore: cerca un articolo, lo aggiunge al carrello, preme
"Conferma". Si verifica che le richieste escano davvero.

Il DOM finto nasce leggendo gli `id` dal template: se il JavaScript cerca un
elemento che il template non prevede, `getElementById` restituisce `null` e il
test fallisce. Non serve altro: gli id sono l'unico contratto fra i due file.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

SBOZZA_NODE = r"""
const fs = require('fs');
const [percorsoTpl, ...percorsiJs] = process.argv.slice(2);

// gli errori non gestiti sono il sintomo del bug: vanno raccolti, non
// ignorati, altrimenti il test passerebbe anche con la pagina morta.
const problemi = [];
process.on('unhandledRejection', (e) => {
  const testo = 'unhandledRejection: ' + ((e && e.stack) || e);
  problemi.push(testo);
  console.log(testo);
});
process.on('uncaughtException', (e) => {
  const testo = 'uncaughtException: ' + ((e && e.stack) || e);
  problemi.push(testo);
  console.log(testo);
});

function creaElemento(tag) {
  return {
    tagName: String(tag || 'div').toUpperCase(),
    className: '',
    textContent: '',
    innerHTML: '',
    value: '',
    type: '',
    hidden: false,
    disabled: false,
    scrollHeight: 30,
    style: {},
    attributi: {},
    figli: [],
    ascoltatori: {},
    _query: {},
    append(...figli) { this.figli.push(...figli); },
    appendChild(figlio) { this.figli.push(figlio); },
    addEventListener(nome, fn) {
      (this.ascoltatori[nome] = this.ascoltatori[nome] || []).push(fn);
    },
    setAttribute(k, v) { this.attributi[k] = String(v); },
    getAttribute(k) {
      return this.attributi[k] !== undefined ? this.attributi[k] : null;
    },
    querySelector(sel) {
      if (!this._query[sel]) this._query[sel] = creaElemento('span');
      return this._query[sel];
    },
    querySelectorAll() { return []; },
    getBoundingClientRect() {
      return { top: 0, left: 0, width: 0, height: 0, bottom: 0, right: 0 };
    },
    scrollIntoView() {},
    focus() {},
    click() {
      (this.ascoltatori.click || []).forEach((fn) =>
        fn({ type: 'click', target: this, stopPropagation() {} })
      );
    },
    dispatchEvent(ev) {
      (this.ascoltatori[ev.type] || []).forEach((fn) => fn(ev));
    },
  };
}

// --- il DOM finto nasce dal template ---------------------------------------
// Gli elementi sono presi dal template con i loro attributi: il test deve
// vedere la pagina come la vede il browser, non una versione alleggerita.
const tpl = fs.readFileSync(percorsoTpl, 'utf8');
const elementi = {};
for (const m of tpl.matchAll(/<([a-zA-Z][a-zA-Z0-9]*)\s([^>]*\bid="([^"]+)"[^>]*)>/g)) {
  const el = creaElemento(m[1]);
  for (const a of m[2].matchAll(/([a-zA-Z-]+)="([^"]*)"/g)) {
    el.attributi[a[1]] = a[2];
  }
  // gli attributi senza valore (hidden) non si vedono con la ricerca
  // per nome=valore: vanno cercati a parte
  if (/(^|\s)hidden(\s|=|$)/.test(m[2])) el.hidden = true;
  elementi[m[3]] = el;
}
elementi['area-movimento'].dataset = { tipo: 'carico' };

const eventiDoc = {};
globalThis.document = {
  getElementById: (id) => (id in elementi ? elementi[id] : null),
  createElement: (tag) => creaElemento(tag),
  addEventListener: (nome, fn) => {
    (eventiDoc[nome] = eventiDoc[nome] || []).push(fn);
  },
};
globalThis.confirm = () => true;

// --- il server finto ---------------------------------------------------------
const articolo = {
  id: 7,
  codice: 'VIT-1',
  descrizione: 'Vite M8x30',
  barcode: '111',
  tipo: 'PARTE',
  stoccato: false,
  etichetta_tipo: 'Ricambio',
  giacenza: 3,
  disponibilita: 0,
  componente_limitante: null,
};

const chiamate = [];
globalThis.fetch = async (url, opzioni) => {
  chiamate.push({ url: String(url), corpo: (opzioni && opzioni.body) || '' });
  if (url.indexOf('/movimenti/anteprima') >= 0) {
    return {
      ok: true,
      status: 200,
      text: async () => '<table class="tabella tabella-movimento"></table>',
    };
  }
  if (url.indexOf('/movimenti/conferma') >= 0) {
    return {
      ok: true,
      status: 200,
      text: async () => '<div class="avviso avviso-ok">Registrato</div>',
    };
  }
  if (url.indexOf('/api/oggetti') >= 0) {
    return { ok: true, status: 200, json: async () => [articolo] };
  }
  if (url.indexOf('/api/oggetto/') >= 0) {
    return { ok: true, status: 200, json: async () => articolo };
  }
  return { ok: true, status: 200, text: async () => '', json: async () => ({}) };
};

// --- caricamento dei moduli -------------------------------------------------
// Si caricano nell'ordine in cui li carica la pagina: il modulo dei blocchi
// richiudibili prima, perche' movimenti.js lo usa.
for (const percorsoJs of percorsiJs) {
  new Function(fs.readFileSync(percorsoJs, 'utf8'))();
}

function esci(messaggio) {
  console.log('KO: ' + messaggio);
  if (problemi.length) console.log('   errori JS: ' + problemi.join(' | '));
  process.exit(1);
}

(async () => {
  const attesa = (ms) => new Promise((r) => setTimeout(r, ms));

  (eventiDoc['DOMContentLoaded'] || []).forEach((fn) => fn());

  // 1. l'operatore cerca un articolo e lo aggiunge al carrello
  elementi['btn-ricerca'].click();
  elementi['input-ricerca'].value = 'Vite';
  elementi['input-ricerca'].dispatchEvent({
    type: 'input',
    target: elementi['input-ricerca'],
  });
  await attesa(400);

  const voce = elementi['risultati-ricerca'].figli[0];
  if (!voce) esci('la ricerca non ha prodotto risultati');
  voce.figli[voce.figli.length - 1].click();
  await attesa(400);

  // 2. l'anteprima deve essere stata chiusa dal server
  const anteprima = chiamate.find((c) => c.url.indexOf('/movimenti/anteprima') >= 0);
  if (!anteprima) esci("l'anteprima non e' stata richiesta");
  if (anteprima.corpo.indexOf('tipo_pagina=carico') < 0) {
    esci("l'anteprima non porta il tipo di pagina");
  }

  // 3. la riga del carrello deve mostrare il tipo dell'articolo
  const riga = elementi['carrello'].figli[0];
  if (!riga) esci('il carrello e\' vuoto');
  const etichetta = riga.figli[0]._query['.voce-tipo'].textContent;
  if (etichetta !== 'Ricambio') {
    esci('etichetta del tipo sbagliata: "' + etichetta + '"');
  }

  // 4. il pulsante "Conferma" deve mandare la richiesta di registrazione
  elementi['btn-conferma'].click();
  await attesa(500);

  const conferma = chiamate.find((c) => c.url.indexOf('/movimenti/conferma') >= 0);
  if (!conferma) {
    esci('la conferma non ha inviato nessuna richiesta');
  }
  if (conferma.corpo.indexOf('tipo_pagina=carico') < 0) {
    esci('la conferma non porta il tipo di pagina');
  }
  if (conferma.corpo.indexOf('oggetto_id') < 0) {
    esci('la conferma non porta le righe del carrello');
  }
  if (conferma.corpo.indexOf('chiave=') < 0) {
    esci('la conferma non porta la chiave anti-doppione');
  }
  if (elementi['esito-operazione'].innerHTML.indexOf('Registrato') < 0) {
    esci('la conferma non ha mostrato l\'esito');
  }

  // 4b. doppio clic: deve partire una sola richiesta di conferma
  elementi['btn-ricerca'].click();
  elementi['input-ricerca'].value = 'Vite';
  elementi['input-ricerca'].dispatchEvent({
    type: 'input',
    target: elementi['input-ricerca'],
  });
  await attesa(400);
  const risultati2 = elementi['risultati-ricerca'].figli;
  const voce2 = risultati2[risultati2.length - 1];
  if (!voce2) esci('la seconda ricerca non ha prodotto risultati');
  voce2.figli[voce2.figli.length - 1].click();
  await attesa(400);

  const confermePrima = chiamate.filter(
    (c) => c.url.indexOf('/movimenti/conferma') >= 0
  ).length;
  elementi['btn-conferma'].click();
  elementi['btn-conferma'].click();
  await attesa(500);
  const confermeDopo = chiamate.filter(
    (c) => c.url.indexOf('/movimenti/conferma') >= 0
  ).length;
  if (confermeDopo !== confermePrima + 1) {
    esci('il doppio clic ha inviato ' + (confermeDopo - confermePrima) + ' conferme');
  }

  // 5. la sezione richiudibile deve aprirsi e chiudersi
  const freccia = elementi['btn-perche-entra'];
  const zona = elementi['zona-perche-entra'];
  if (!freccia || !zona) esci('manca la sezione richiudibile');
  freccia.click();
  if (zona.hidden !== true) esci('la frecccia non chiude la sezione');
  freccia.click();
  if (zona.hidden !== false) esci('la frecccia non riapre la sezione');

  // 6. i campi compatti devono crescere col testo
  const riferimento = elementi['riferimento'];
  if (!riferimento) esci('manca il campo riferimento');
  if (!riferimento.style.height) esci('il campo riferimento non si auto-regola');

  if (problemi.length) {
    esci('errori JavaScript non gestiti: ' + problemi.join(' | '));
  }

  console.log('OK');
})();
"""


def _node_disponibile() -> bool:
    return shutil.which("node") is not None


def test_schermata_movimenti_funziona_senza_browser():
    """Il percorso dell'operatore deve arrivare davvero al server.

    Se un identificatore e' sbagliato, la richiesta non parte e la pagina
    resta ferma: il sintomo e' "non succede niente", che e' il peggiore.
    """
    if not _node_disponibile():
        return  # skip gestito dal test_javascript

    sbustone = Path(__file__).resolve().parent / "_sbozza_movimenti.js"
    sbustone.write_text(SBOZZA_NODE, encoding="utf-8")
    try:
        risultato = subprocess.run(
            [
                shutil.which("node"),
                str(sbustone),
                str(BASE / "app" / "template" / "movimenti" / "schermata.html"),
                str(BASE / "app" / "static" / "js" / "richiudibile.js"),
                str(BASE / "app" / "static" / "js" / "movimenti.js"),
            ],
            capture_output=True,
            text=True,
        )
    finally:
        sbustone.unlink(missing_ok=True)

    assert risultato.returncode == 0, (
        f"la schermata dei movimenti non funziona:\n"
        f"{risultato.stdout}\n{risultato.stderr}"
    )
    assert "OK" in risultato.stdout, risultato.stdout
