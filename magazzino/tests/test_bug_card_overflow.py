"""Regressione: lo scroll orizzontale delle card sul telefono.

Screenshot del 04/12: la dashboard a 390px andava in scroll orizzontale perché
piu' codici nella cella CONTENUTO (`.link-codice`/`.mono`, con `nowrap`) non
riuscivano ad andare a capo dentro la card. La barra fixed ne risultava
allargata e le card apparivano tagliate.
"""

from __future__ import annotations

from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CSS = BASE / "app" / "static" / "css" / "sorgente.css"
CSS_COMPILATO = BASE / "app" / "static" / "css" / "app.css"


def blocco(testo: str, selettore: str) -> str:
    inizio = testo.index(selettore)
    return testo[inizio : testo.index("}", inizio)]


def test_le_celle_card_possono_andare_a_capo():
    css = CSS.read_text(encoding="utf-8")
    cella = blocco(css, ".tabella-card td")
    assert "flex-wrap: wrap" in cella, "i valori delle card non possono andare a capo"
    assert "min-width: 0" in cella, "la cella ha una larghezza minima intrinseca"
    assert "overflow-wrap: anywhere" in cella, "un codice lungo non puo' spezzarsi"


def test_i_codici_dentro_le_card_non_sono_nowrap():
    css = CSS.read_text(encoding="utf-8")
    regola = blocco(css, ".tabella-card .link-codice")
    assert "white-space: normal" in regola
    assert "min-width: 0" in regola

    # la regola globale resta, ma quella delle card deve averla vinta
    assert "white-space: nowrap" in blocco(css, ".link-codice,\n  .col-codice")


def test_il_css_compilato_contiene_la_correzione():
    css = CSS_COMPILATO.read_text(encoding="utf-8")
    assert ".tabella-card" in css
    assert "overflow-wrap:anywhere" in css
    assert ".tabella-card .link-codice" in css
