"""Controllo di sintassi dei file JavaScript.

Perche' serve, e perche' non basta il resto dei test.

Il file lettore-barcode.js era stato scritto con i metodi fuori da qualsiasi
oggetto: non era JavaScript valido. Il browser lo scartava in silenzio, la
pagina di diagnosi restava ferma su "controllo in corso" e **nessuno dei test
Python se ne accorgeva**, perche' i test verificano il server, non il codice
che gira nel browser.

Il risultato e' stato una pagina che sembrava funzionare ma non faceva nulla:
il caso peggiore, perche' l'errore non si vede.

Qui si fa girare `node --check` su ogni .js di app/static. Se Node non e'
installato il controllo viene saltato: non deve mai far fallire la suite su
una macchina senza Node.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parent.parent
JS = sorted((BASE / "app" / "static" / "js").glob("*.js"))

pytestmark = pytest.mark.skipif(
    shutil.which("node") is None,
    reason="Node non installato: il controllo di sintassi dei .js viene saltato",
)


def test_ci_sono_file_javascript():
    """Se la cartella si svuota, i test successivi passerebbero senza fare nulla."""
    assert len(JS) >= 3, "manca qualche file JavaScript in app/static/js"


@pytest.mark.parametrize("percorso", JS, ids=lambda p: p.name)
def test_sintassi_javascript(percorso: Path):
    risultato = subprocess.run(
        [shutil.which("node"), "--check", str(percorso)],
        capture_output=True,
        text=True,
    )
    assert risultato.returncode == 0, (
        f"{percorso.name} non e' JavaScript valido:\n{risultato.stderr}"
    )


def test_il_lettore_espone_l_api_attesa():
    """L'interfaccia pubblica deve essere quella che usa la pagina.

    Se un metodo viene rinominato o tolto, la pagina di diagnosi fallisce a
    runtime, dove nessun errore e' visibile. Qui si controlla prima.
    """
    testo = (BASE / "app" / "static" / "js" / "lettore-barcode.js").read_text(
        encoding="utf-8"
    )
    for metodo in ("analizza", "scegli", "avvia", "ferma"):
        assert f"function {metodo}" in testo, (
            f"lettore-barcode.js non dichiara piu' {metodo}()"
        )
    assert "BarcodeDetector" in testo, "manca il livello nativo"
    assert "ZXing" in testo, "manca il fallback ZXing per il PC"
