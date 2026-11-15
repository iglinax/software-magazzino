"""Prova del modulo lettore-barcode.js fuori dal browser.

Non simula la fotocamera: verifica solo che il modulo si carichi, esponga
l'interfaccia e scelga il livello giusto. E' la parte che decide se sul
telefono viene usato il lettore nativo o il fallback.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

# Ambiente finto: nessuna fotocamera, niente contesto sicuro.
# serve a verificare che il codice gestisca l'assenza di BarcodeDetector
# senza andare in errore.
SBOZZA_NODE = r"""
const fs = require('fs');
// Si aggiunge un'istruzione in coda per far uscire il modulo: dentro una
// Function, una dichiarazione con const non finisce su globalThis.
const sorgente = fs.readFileSync(process.argv[2], 'utf8') +
  '\n;module.exports.LettoreBarcode = LettoreBarcode;';

globalThis.window = globalThis;
globalThis.isSecureContext = true;
globalThis.navigator = { mediaDevices: { enumerateDevices: async () => [] } };
globalThis.requestAnimationFrame = () => {};

const modulo = { exports: {} };
const eseguita = new Function(
  'module', 'exports', 'window', 'navigator', 'requestAnimationFrame', sorgente
);
eseguita(modulo, modulo.exports, globalThis, globalThis.navigator, () => {});

const L = modulo.exports.LettoreBarcode;
if (!L) { console.log('KO: LettoreBarcode non risulta definito'); process.exit(1); }

for (const m of ['analizza', 'scegli', 'avvia', 'ferma']) {
  if (typeof L[m] !== 'function') {
    console.log('KO: metodo mancante ' + m);
    process.exit(1);
  }
}

(async () => {
  const analisi = await L.analizza();
  console.log('contestoSicuro:', analisi.contestoSicuro);
  console.log('haNativo:', analisi.haNativo);
  console.log('fotocamere:', analisi.fotocamere.length);

  const livello = await L.scegli();
  console.log('livello scelto:', livello);
  if (livello !== 'manuale') {
    console.log('KO: senza ZXing e senza BarcodeDetector il livello deve essere manuale');
    process.exit(1);
  }
  console.log('OK');
})();
"""


def _node_disponibile() -> bool:
    import shutil

    return shutil.which("node") is not None


def test_modulo_lettore_si_carica(tmp_path):
    import shutil

    if shutil.which("node") is None:
        return  # skip gestito dal test_javascript

    sbustone = tmp_path / "sbozza.js"
    sbustone.write_text(SBOZZA_NODE, encoding="utf-8")

    risultato = subprocess.run(
        [
            shutil.which("node"),
            str(sbustone),
            str(BASE / "app" / "static" / "js" / "lettore-barcode.js"),
        ],
        capture_output=True,
        text=True,
    )

    assert risultato.returncode == 0, (
        f"il modulo non si carica:\n{risultato.stdout}\n{risultato.stderr}"
    )
    assert "OK" in risultato.stdout, risultato.stdout
    assert "livello scelto: manuale" in risultato.stdout, risultato.stdout
