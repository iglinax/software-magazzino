"""Regressione: pannello "Cerca a mano" coperto dalla dock su telefono.

Screenshot del 06/12: aprendo la ricerca da vuota non si vedeva nulla, perche'
`.area-ricerca` (z-index 50, incollata in basso) stava sotto `.nav-mobile`
(z-index 60). Digittando una lettera i risultati facevano crescere il pannello
verso l'alto e l'input appariva.
"""

from __future__ import annotations

from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CSS = BASE / "app" / "static" / "css" / "sorgente.css"
CSS_COMPILATO = BASE / "app" / "static" / "css" / "app.css"


def blocco(testo: str, selettore: str) -> str:
    inizio = testo.index(selettore)
    return testo[inizio : testo.index("}", inizio)]


def test_ricerca_e_sopra_la_navigation_bar():
    css = CSS.read_text(encoding="utf-8")
    mobile = css[css.index("@media (max-width: 640px)"):]
    ricerca = blocco(css, ".area-ricerca {")
    nav = blocco(mobile, ".nav-mobile {")
    assert "z-index: 70" in ricerca
    assert "z-index: 60" in nav
    assert "z-index: 60" not in ricerca


def test_pannello_parte_sopra_la_dock_anche_se_vuoto():
    css = CSS.read_text(encoding="utf-8")
    mobile = css[css.index("@media (max-width: 640px)"):]
    regola = blocco(mobile, ".area-ricerca {")
    assert "bottom: calc(64px" in regola, "il pannello resta incollato sotto la dock"
    assert "env(safe-area-inset-bottom" in regola
    assert "max-height: calc(70vh - 64px" in regola


def test_css_compilato_contiene_la_correzione():
    css = CSS_COMPILATO.read_text(encoding="utf-8")
    assert "z-index:70" in css
    assert "bottom:calc(64px" in css
