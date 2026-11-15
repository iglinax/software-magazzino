"""Prova del blocco "da sistemare" sulla dashboard.

Perche' serve.

Il blocco degli allarmi era in cima alla dashboard, aperto: rubava spazio
alla cosa che si fa davvero, cioe' il movimento. Ora sta in fondo e parte
chiuso, e si apre con la freccia.

Un blocco che non si apre e' un blocco che sembra funzionare e non fa
niente: qui il file viene fatto girare davvero, in un DOM finto costruito
leggendo gli id dal template.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
TEMPLATE = BASE / "app" / "template" / "dashboard.html"

SBOZZA_NODE = r"""
const fs = require('fs');
const [percorsoTpl, ...percorsiJs] = process.argv.slice(2);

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

const eventiDoc = {};
globalThis.document = {
  getElementById: (id) => (id in elementi ? elementi[id] : null),
  createElement: (tag) => creaElemento(tag),
  addEventListener: (nome, fn) => {
    (eventiDoc[nome] = eventiDoc[nome] || []).push(fn);
  },
};

// --- caricamento dei moduli -------------------------------------------------
for (const percorsoJs of percorsiJs) {
  new Function(fs.readFileSync(percorsoJs, 'utf8'))();
}

function esci(messaggio) {
  console.log('KO: ' + messaggio);
  if (problemi.length) console.log('   errori JS: ' + problemi.join(' | '));
  process.exit(1);
}

(async () => {
  (eventiDoc['DOMContentLoaded'] || []).forEach((fn) => fn());

  const bottone = elementi['btn-allarmi'];
  const zona = elementi['zona-allarmi'];
  if (!bottone) esci('manca il bottone della freccia');
  if (!zona) esci('manca il blocco "da sistemare"');

  // 1. parte chiuso: e' una lista di cose da rimettere a posto, non il
  //    lavoro del momento
  if (zona.hidden !== true) esci('il blocco "da sistemare" non parte chiuso');
  if (bottone.getAttribute('aria-expanded') !== 'false') {
    esci('il bottone non parte con aria-expanded=false');
  }

  // 2. la freccia lo apre
  bottone.click();
  if (zona.hidden !== false) esci('la freccia non apre il blocco');
  if (bottone.getAttribute('aria-expanded') !== 'true') {
    esci('il bottone non aggiorna aria-expanded');
  }

  // 3. e lo richiude
  bottone.click();
  if (zona.hidden !== true) esci('la freccia non richiude il blocco');

  if (problemi.length) {
    esci('errori JavaScript non gestiti: ' + problemi.join(' | '));
  }

  console.log('OK');
})();
"""


def test_dashboard_si_chiama_dashboard():
    """La pagina e' la dashboard: il titolo non dice piu' "Magazzino"."""
    testo = TEMPLATE.read_text(encoding="utf-8")
    assert "Dashboard &middot;" in testo
    assert '<h1 class="titolo-pagina">Dashboard</h1>' in testo
    assert '>Magazzino<' not in testo, "il titolo e' ancora quello di prima"


def test_da_sistemare_sta_in_fondo_e_parte_chiuso():
    """Il blocco degli allarmi viene dopo gli altri, e nasce chiuso."""
    testo = TEMPLATE.read_text(encoding="utf-8")
    assert testo.index("Ultimi movimenti") < testo.index("Da sistemare"), (
        "il blocco 'da sistemare' deve stare in fondo alla dashboard"
    )
    assert 'id="zona-allarmi"' in testo
    # la zona parte chiuso: l'attributo hidden e' quello che lo comanda
    inizio = testo.index('id="zona-allarmi"')
    riga = testo[inizio : testo.index(">", inizio)]
    assert "hidden" in riga, "il blocco 'da sistemare' non parte chiuso"


def test_il_blocco_si_apre_e_si_chiude():
    if shutil.which("node") is None:
        return  # skip gestito dal test_javascript

    sbustone = Path(__file__).resolve().parent / "_sbozza_dashboard.js"
    sbustone.write_text(SBOZZA_NODE, encoding="utf-8")
    try:
        risultato = subprocess.run(
            [
                shutil.which("node"),
                str(sbustone),
                str(TEMPLATE),
                str(BASE / "app" / "static" / "js" / "richiudibile.js"),
                str(BASE / "app" / "static" / "js" / "dashboard.js"),
            ],
            capture_output=True,
            text=True,
        )
    finally:
        sbustone.unlink(missing_ok=True)

    assert risultato.returncode == 0, (
        f"il blocco 'da sistemare' non funziona:\n"
        f"{risultato.stdout}\n{risultato.stderr}"
    )
    assert "OK" in risultato.stdout, risultato.stdout
