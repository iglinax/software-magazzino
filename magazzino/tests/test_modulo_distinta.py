"""Prova del feedback della distinta e del pulsante "Righe" dello storico.

Perche' serve.

Sul telefono la quantita' non si salva piu' da sola al cambio del campo:
c'e' un pulsante "Salva" esplicito, un indicatore HTMX e un messaggio
annunciato da `distinta.js`. Nello storico il pulsante "Righe" apre e
chiude la sezione usando `richiudibile.js` invece di un `onclick` inline.

Sono comportamenti che i test Python non vedono: i template vengono
renderizzati, ma nessuno simula un evento HTMX o un click nel DOM. Se il
gestore non e' collegato, la pagina sembra funzionare e non fa niente.
Qui i due file JS vengono fatti girare davvero in un DOM finto costruito
leggendo gli id e gli attributi dai template.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
TEMPLATE_STORICO = BASE / "app" / "template" / "movimenti" / "storico.html"
TEMPLATE_DISTINTA = BASE / "app" / "template" / "oggetti" / "distinta.html"
TEMPLATE_RIGHE = BASE / "app" / "template" / "oggetti" / "_righe_distinta.html"

SBOZZA_NODE = r"""
const fs = require('fs');
const [percorsoStorico, percorsoDistinta, percorsoRighe, percorsoRich, percorsoDist] =
  process.argv.slice(2);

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

// `distinta.js` controlla `instanceof Element`: il DOM finto deve usare
// una vera classe, non un oggetto qualunque.
class Element {
  constructor(tag) {
    this.tagName = String(tag || 'div').toUpperCase();
    this.className = '';
    this.textContent = '';
    this.hidden = false;
    this.disabled = false;
    this.attributi = {};
    this.ascoltatori = {};
    const classi = new Set();
    this._classi = classi;
    this.classList = {
      contains: (nome) => classi.has(nome),
      add: (nome) => classi.add(nome),
    };
  }
  addEventListener(nome, fn) {
    (this.ascoltatori[nome] = this.ascoltatori[nome] || []).push(fn);
  }
  setAttribute(chiave, valore) { this.attributi[chiave] = String(valore); }
  getAttribute(chiave) {
    return this.attributi[chiave] !== undefined ? this.attributi[chiave] : null;
  }
  removeAttribute(chiave) { delete this.attributi[chiave]; }
  click() {
    (this.ascoltatori.click || []).forEach((fn) =>
      fn({ type: 'click', target: this, stopPropagation() {} })
    );
  }
}
globalThis.Element = Element;

const elementi = {};
const richiudibili = [];
function leggiTemplate(percorso) {
  const tpl = fs.readFileSync(percorso, 'utf8');
  for (const m of tpl.matchAll(/<([a-zA-Z][a-zA-Z0-9]*)\s([^>]*\bid="([^"]+)"[^>]*)>/g)) {
    const el = new Element(m[1]);
    for (const a of m[2].matchAll(/([a-zA-Z-]+)="([^"]*)"/g)) {
      el.attributi[a[1]] = a[2];
      if (a[1] === 'class') a[2].split(/\s+/).forEach((c) => el._classi.add(c));
    }
    if (/(^|\s)hidden(\s|=|$)/.test(m[2])) el.hidden = true;
    elementi[m[3]] = el;
  }
  // il pulsante "Righe" non ha un id: va cercato per marcatore, esattamente
  // come fa document.querySelectorAll nel browser
  for (const m of tpl.matchAll(/<([a-zA-Z][a-zA-Z0-9]*)\s([^>]*)>/g)) {
    if (!/(^|\s)data-richiudibile(\s|=|$)/.test(m[2])) continue;
    const el = new Element(m[1]);
    for (const a of m[2].matchAll(/([a-zA-Z-]+)="([^"]*)"/g)) {
      el.attributi[a[1]] = a[2];
    }
    el._richiudibile = true;
    richiudibili.push(el);
  }
  return tpl;
}

leggiTemplate(percorsoStorico);
leggiTemplate(percorsoDistinta);
leggiTemplate(percorsoRighe);

const eventiDoc = {};
globalThis.document = {
  getElementById: (id) => (id in elementi ? elementi[id] : null),
  createElement: (tag) => new Element(tag),
  querySelectorAll: (selettore) => {
    if (selettore === '[data-richiudibile]') return richiudibili;
    return [];
  },
  addEventListener: (nome, fn) => {
    (eventiDoc[nome] = eventiDoc[nome] || []).push(fn);
  },
};

for (const percorso of [percorsoRich, percorsoDist]) {
  new Function(fs.readFileSync(percorso, 'utf8'))();
}

function esci(messaggio) {
  console.log('KO: ' + messaggio);
  if (problemi.length) console.log('   errori JS: ' + problemi.join(' | '));
  process.exit(1);
}

// HTMX 2 spara beforeRequest sull'elemento che innesca la richiesta (il
// form) e afterRequest sul target (la tabella). Il test deve riprodurre
// questa differenza, altrimenti non vede il bug che e' stato corretto.
function eventoHtmx(nome, elt, riuscito, target) {
  (eventiDoc[nome] || []).forEach((fn) =>
    fn({ type: nome, detail: { elt, target: target || elt, successful: riuscito } })
  );
}

(async () => {
  (eventiDoc['DOMContentLoaded'] || []).forEach((fn) => fn());

  // --- 1. il pulsante "Righe" dello storico ----------------------------------
  const bottoni = richiudibili;
  if (bottoni.length === 0) esci('nessun pulsante data-richiudibile nello storico');
  const bottone = bottoni[0];
  const idZona = bottone.getAttribute('aria-controls');
  if (!idZona) esci('il pulsante Righe non ha aria-controls');
  const zona = elementi[idZona];
  if (!zona) esci('la zona ' + idZona + ' non esiste nel template');
  if (zona.hidden !== true) esci('la zona Righe non parte chiusa');
  if (bottone.getAttribute('aria-expanded') !== 'false') {
    esci('il pulsante Righe non parte con aria-expanded=false');
  }
  bottone.click();
  if (zona.hidden !== false) esci('il pulsante Righe non apre la zona');
  if (bottone.getAttribute('aria-expanded') !== 'true') {
    esci('il pulsante Righe non aggiorna aria-expanded all\'apertura');
  }
  bottone.click();
  if (zona.hidden !== true) esci('il pulsante Righe non richiude la zona');
  if (bottone.getAttribute('aria-expanded') !== 'false') {
    esci('il pulsante Righe non aggiorna aria-expanded alla chiusura');
  }

  // --- 2. il feedback della distinta -----------------------------------------
  const esito = elementi['esito-distinta'];
  const tabella = elementi['tabella-distinta'];
  if (!esito) esci('manca l\'elemento esito-distinta');
  if (!tabella) esci('manca l\'elemento tabella-distinta');

  const form = new Element('form');
  form._classi.add('form-quantita');
  const estraneo = new Element('button');

  // un afterRequest senza un salvataggio in corso non deve cambiare niente
  esito.textContent = 'intatto';
  eventoHtmx('htmx:afterRequest', tabella, true, tabella);
  if (esito.textContent !== 'intatto') esci('un afterRequest isolato modifica il messaggio');

  // prima del salvataggio: si pulisce il messaggio e si segna la tabella
  esito.textContent = 'messaggio vecchio';
  eventoHtmx('htmx:beforeRequest', form, true, tabella);
  if (esito.textContent !== '') esci('il messaggio vecchio non viene pulito');
  if (tabella.getAttribute('aria-busy') !== 'true') {
    esci('la tabella non viene segnata aria-busy');
  }

  // salvataggio riuscito: afterRequest arriva sul target, non sul form
  eventoHtmx('htmx:afterRequest', tabella, true, tabella);
  if (tabella.getAttribute('aria-busy') !== null) esci('aria-busy non viene rimosso');
  if (!/salvata/i.test(esito.textContent)) esci('manca il messaggio di successo');

  // salvataggio fallito: messaggio diverso, tabella di nuovo libera
  eventoHtmx('htmx:beforeRequest', form, true, tabella);
  eventoHtmx('htmx:afterRequest', tabella, false, tabella);
  if (tabella.getAttribute('aria-busy') !== null) {
    esci('aria-busy resta dopo un salvataggio fallito');
  }
  if (!/non riuscito/i.test(esito.textContent)) esci('manca il messaggio di errore');

  // un elemento che non e' il form della quantita' deve essere ignorato
  esito.textContent = 'intatto';
  eventoHtmx('htmx:beforeRequest', estraneo, true, tabella);
  if (esito.textContent !== 'intatto') esci('un elemento estraneo modifica il messaggio');

  if (problemi.length) {
    esci('errori JavaScript non gestiti: ' + problemi.join(' | '));
  }
  console.log('OK');
})();
"""


def test_distinta_salva_solo_con_il_pulsante():
    """Niente scrittura su `change`: ci deve essere un 'Salva' esplicito."""
    testo = TEMPLATE_RIGHE.read_text(encoding="utf-8")
    assert "this.form.requestSubmit()" not in testo, "e' tornato l'auto-submit"
    assert "form-quantita" in testo, "manca la classe riconosciuta da distinta.js"
    assert ">Salva</button>" in testo, "manca il pulsante Salva"


def test_il_pulsante_salva_punta_a_una_route_esistente():
    """L'URL del form deve essere una route registrata, non un 404.

    Il template usava `quantita` mentre la route e' `quantità`: il pulsante
    Salva rispondeva 404 e `distinta.js` annunciava "Salvataggio non
    riuscito". Il test python POSTava sull'URL accentato, quindi non se
    n'era accorto.
    """
    from app.routes import oggetti

    testo = TEMPLATE_RIGHE.read_text(encoding="utf-8")
    trovato = re.search(
        r'hx-post="(/oggetti/\{\{ oggetto\.id \}\}/distinta/[^/]+/\{\{ componente\.id \}\})"',
        testo,
    )
    assert trovato, "non trovo l'hx-post del salvataggio quantita"
    percorso = (
        trovato.group(1)
        .replace("{{ oggetto.id }}", "{oggetto_id}")
        .replace("{{ componente.id }}", "{componente_id}")
    )
    registrate = {rotta.path for rotta in oggetti.router.routes if hasattr(rotta, "path")}
    assert percorso in registrate, (
        f"il template posta su {percorso}, che non e' una route registrata"
    )


def test_storico_righe_dichiara_il_collegamento():
    """Il bottone 'Righe' deve dichiarare aria-controls e caricare lo script."""
    testo = TEMPLATE_STORICO.read_text(encoding="utf-8")
    assert "data-richiudibile" in testo, "manca il marcatore per collegaTutti()"
    assert 'aria-controls="doc-' in testo, "manca il collegamento alla zona"
    assert "richiudibile.js" in testo, "lo script non viene caricato"


def test_righe_e_feedback_distinta_funzionano():
    """I due gestori devono reagire a click ed eventi HTMX, non solo esistere."""
    if shutil.which("node") is None:
        return  # skip gestito dal test_javascript

    sbustone = Path(__file__).resolve().parent / "_sbozza_distinta.js"
    sbustone.write_text(SBOZZA_NODE, encoding="utf-8")
    try:
        risultato = subprocess.run(
            [
                shutil.which("node"),
                str(sbustone),
                str(TEMPLATE_STORICO),
                str(TEMPLATE_DISTINTA),
                str(TEMPLATE_RIGHE),
                str(BASE / "app" / "static" / "js" / "richiudibile.js"),
                str(BASE / "app" / "static" / "js" / "distinta.js"),
            ],
            capture_output=True,
            text=True,
        )
    finally:
        sbustone.unlink(missing_ok=True)

    assert risultato.returncode == 0, (
        f"il feedback della distinta non funziona:\n"
        f"{risultato.stdout}\n{risultato.stderr}"
    )
    assert "OK" in risultato.stdout, risultato.stdout
