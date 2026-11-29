"""Prova del modulo menu.js fuori dal browser.

Perche' serve.

La barra in alto sul telefono non ci stava: le voci uscivano dal lato
destro e meta' finiva tagliata via, senza che si capisse che esisteva. Ora
sulla barra restano tre voci e il resto sta in un menu apribile.

Un menu che non si apre e' una barra che sembra funzionare e non fa niente:
il caso peggiore. Qui il file viene fatto girare davvero, in un DOM finto
costruito leggendo gli id dal template, e si verifica che il pulsante apra
e chiuda il menu.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

SBOZZA_NODE = r"""
const fs = require('fs');
const [percorsoTpl, percorsoJs] = process.argv.slice(2);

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

// --- caricamento del modulo --------------------------------------------------
new Function(fs.readFileSync(percorsoJs, 'utf8'))();

function esci(messaggio) {
  console.log('KO: ' + messaggio);
  if (problemi.length) console.log('   errori JS: ' + problemi.join(' | '));
  process.exit(1);
}

// le voci si leggono dal testo del template: e' il patto fra la barra e
// il menu, ed e' li' che deve essere giusto
function voci(html) {
  const trovate = html.match(/<a\b[^>]*>[^<]*<\/a>/g) || [];
  return trovate.map((a) => a.replace(/<[^>]*>/g, '').trim());
}

const bloccoNav = (tpl.match(/<nav\b[\s\S]*?<\/nav>/) || [''])[0];
const bloccoMenu = (bloccoNav.match(/<div id="menu-navigazione"[\s\S]*?<\/div>/) || [''])[0];
if (!bloccoMenu) esci('nel template non c\'e\' il div del menu');

const sempreVisibili = voci(bloccoNav.replace(bloccoMenu, ''));
const nelMenu = voci(bloccoMenu);

(async () => {
  (eventiDoc['DOMContentLoaded'] || []).forEach((fn) => fn());

  const bottone = elementi['btn-menu'];
  const menu = elementi['menu-navigazione'];
  if (!bottone) esci('manca il pulsante del menu');
  if (!menu) esci('manca il menu');

  // 1. all'inizio il menu e' chiuso
  if (menu.hidden !== true) esci('il menu non parte chiuso');
  if (bottone.getAttribute('aria-expanded') !== 'false') {
    esci('il pulsante non parte con aria-expanded=false');
  }

  // 2. il pulsante lo apre
  bottone.click();
  if (menu.hidden !== false) esci('il pulsante non apre il menu');
  if (bottone.getAttribute('aria-expanded') !== 'true') {
    esci('il pulsante non aggiorna aria-expanded');
  }

  // 3. e lo richiude
  bottone.click();
  if (menu.hidden !== true) esci('il pulsante non richiude il menu');

  // 4. le quattro voci sempre visibili stanno FUORI dal menu, e la
  //    Dashboard e' la prima, a sinistra
  for (const voce of ['Dashboard', 'Scarico', 'Carico', 'Giacenze']) {
    if (!sempreVisibili.includes(voce)) {
      esci('la voce "' + voce + '" non e\' sempre visibile nella barra');
    }
  }
  if (sempreVisibili[0] !== 'Dashboard') {
    esci('la Dashboard non e\' la prima voce della barra');
  }

  // 5. dentro il menu ci sono le altre
  for (const voce of ['Storico', 'Anagrafica', 'Macchine', 'Diagnosi']) {
    if (!nelMenu.includes(voce)) esci('nel menu manca "' + voce + '"');
  }
  if (nelMenu.includes('Dashboard')) {
    esci('la Dashboard e\' gia\' nella barra: nel menu non deve ripetersi');
  }

  if (problemi.length) {
    esci('errori JavaScript non gestiti: ' + problemi.join(' | '));
  }

  console.log('OK');
})();
"""


def test_menu_apribile_e_voci_ordinate():
    """Il menu deve aprire e chiudersi, e le voci devono stare dove si vuole."""
    if shutil.which("node") is None:
        return  # skip gestito dal test_javascript

    sbustone = Path(__file__).resolve().parent / "_sbozza_menu.js"
    sbustone.write_text(SBOZZA_NODE, encoding="utf-8")
    try:
        risultato = subprocess.run(
            [
                shutil.which("node"),
                str(sbustone),
                str(BASE / "app" / "template" / "base.html"),
                str(BASE / "app" / "static" / "js" / "menu.js"),
            ],
            capture_output=True,
            text=True,
        )
    finally:
        sbustone.unlink(missing_ok=True)

    assert risultato.returncode == 0, (
        f"il menu di navigazione non funziona:\n"
        f"{risultato.stdout}\n{risultato.stderr}"
    )
    assert "OK" in risultato.stdout, risultato.stdout
