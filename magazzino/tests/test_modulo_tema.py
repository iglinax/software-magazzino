"""Prova del tema manuale chiaro/scuro salvato su ogni dispositivo.

Il tema nasce automatico (segue il sistema). Il pulsante accanto al nome
deve poterlo forzare a chiaro o scuro, e la scelta deve restare salvata in
localStorage del dispositivo anche dopo un ricaricamento della pagina.
Qui il modulo viene eseguito davvero con Node e un DOM finto.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
TEMPLATE = BASE / "app" / "template"
JS = BASE / "app" / "static" / "js"
CSS = BASE / "app" / "static" / "css"


def test_base_ha_il_pulsante_tema_accanto_al_nome():
    base = (TEMPLATE / "base.html").read_text(encoding="utf-8")
    assert 'id="btn-tema"' in base
    assert "pulsante-tema" in base
    assert "partflow-tema" in base
    assert "tema.js" in base

    marchio = base.index('class="marchio"')
    nome = base.index("{{ nome_app }}", marchio)
    bottone = base.index('id="btn-tema"', marchio)
    navigazione = base.index('class="navigazione-principale"', marchio)
    assert marchio < nome < bottone < navigazione, (
        "il pulsante del tema deve stare a fianco del nome, nella testata"
    )


def test_css_prevede_tema_automatico_e_scelte_manuali():
    sorgente = (CSS / "sorgente.css").read_text(encoding="utf-8")
    assert ':root:not([data-tema="chiaro"])' in sorgente
    assert ':root[data-tema="scuro"]' in sorgente
    assert ':root[data-tema="chiaro"]' in sorgente
    assert ".pulsante-tema" in sorgente
    compilato = (CSS / "app.css").read_text(encoding="utf-8")
    assert "[data-tema=scuro]" in compilato
    assert "[data-tema=chiaro]" in compilato


SBOZZA_NODE = r"""
const fs = require('fs');
const percorsoJs = process.argv[2];
const codice = fs.readFileSync(percorsoJs, 'utf8');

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

function esci(messaggio) {
  console.log('KO: ' + messaggio);
  if (problemi.length) console.log('   errori JS: ' + problemi.join(' | '));
  process.exit(1);
}

function creaAmbiente(salvatoIniziale) {
  const dati = {};
  if (salvatoIniziale !== undefined) dati['partflow-tema'] = salvatoIniziale;

  globalThis.localStorage = {
    getItem: (k) => (k in dati ? dati[k] : null),
    setItem: (k, v) => { dati[k] = String(v); },
    removeItem: (k) => { delete dati[k]; },
  };

  const radice = { dataset: {} };
  const metaChiaro = {
    attributi: { media: '(prefers-color-scheme: light)' },
    setAttribute(k, v) { this.attributi[k] = String(v); },
  };
  const metaScuro = {
    attributi: { media: '(prefers-color-scheme: dark)' },
    setAttribute(k, v) { this.attributi[k] = String(v); },
  };
  const bottone = {
    hidden: true,
    attributi: {},
    ascoltatori: {},
    setAttribute(k, v) { this.attributi[k] = String(v); },
    getAttribute(k) { return this.attributi[k] !== undefined ? this.attributi[k] : null; },
    addEventListener(nome, fn) {
      (this.ascoltatori[nome] = this.ascoltatori[nome] || []).push(fn);
    },
    click() {
      (this.ascoltatori.click || []).forEach((fn) => fn({ type: 'click' }));
    },
  };
  const eventiDoc = {};
  globalThis.document = {
    documentElement: radice,
    getElementById: (id) => (id === 'btn-tema' ? bottone : null),
    querySelector: (sel) => (sel.includes('light') ? metaChiaro : metaScuro),
    addEventListener: (nome, fn) => {
      (eventiDoc[nome] = eventiDoc[nome] || []).push(fn);
    },
  };

  new Function(codice)();
  (eventiDoc['DOMContentLoaded'] || []).forEach((fn) => fn());

  return { dati, radice, bottone, metaChiaro, metaScuro };
}

// 1. Senza scelta salvata: automatico, pulsante visibile e etichetta giusta.
let amb = creaAmbiente();
if (amb.radice.dataset.tema !== undefined) esci('all\'inizio il tema deve seguire il sistema');
if (amb.bottone.hidden !== false) esci('il pulsante del tema resta nascosto');
if (!amb.bottone.getAttribute('aria-label').includes('automatico')) {
  esci('etichetta iniziale non automatica: ' + amb.bottone.getAttribute('aria-label'));
}

// 2. Primo clic: chiaro, salvato sul dispositivo.
amb.bottone.click();
if (amb.radice.dataset.tema !== 'chiaro') esci('il primo clic non porta al tema chiaro');
if (amb.dati['partflow-tema'] !== 'chiaro') esci('la scelta chiaro non viene salvata');
if (!amb.bottone.getAttribute('aria-label').includes('chiaro')) esci('etichetta non aggiornata a chiaro');

// 3. Secondo clic: scuro.
amb.bottone.click();
if (amb.radice.dataset.tema !== 'scuro') esci('il secondo clic non porta al tema scuro');
if (amb.dati['partflow-tema'] !== 'scuro') esci('la scelta scuro non viene salvata');

// 4. Terzo clic: torna automatico e la chiave sparisce.
amb.bottone.click();
if (amb.radice.dataset.tema !== undefined) esci('il terzo clic non torna ad automatico');
if ('partflow-tema' in amb.dati) esci('tornando ad automatico la scelta salvata non viene tolta');

// 5. Ricaricando con "scuro" salvato, il tema si applica subito.
amb = creaAmbiente('scuro');
if (amb.radice.dataset.tema !== 'scuro') esci('al ricaricamento non ripristina il tema scuro');
if (!amb.bottone.getAttribute('aria-label').includes('scuro')) esci('etichetta non ripristinata a scuro');

// 6. Valore rovinato in localStorage: si torna all'automatico.
amb = creaAmbiente('viola');
if (amb.radice.dataset.tema !== undefined) esci('un valore non valido non deve forzare il tema');

if (problemi.length) esci('errori JavaScript non gestiti: ' + problemi.join(' | '));
console.log('OK');
"""


def test_pulsante_tema_cicla_e_salva_per_dispositivo():
    if shutil.which("node") is None:
        return  # skip gestito da test_javascript / macchine senza Node

    sbustone = Path(__file__).resolve().parent / "_sbozza_tema.js"
    sbustone.write_text(SBOZZA_NODE, encoding="utf-8")
    try:
        risultato = subprocess.run(
            [shutil.which("node"), str(sbustone), str(JS / "tema.js")],
            capture_output=True,
            text=True,
        )
    finally:
        sbustone.unlink(missing_ok=True)

    assert risultato.returncode == 0, (
        f"il tema manuale non funziona:\n{risultato.stdout}\n{risultato.stderr}"
    )
    assert "OK" in risultato.stdout, risultato.stdout
