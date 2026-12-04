"""Criteri di accettazione della Fase D gestibili senza il telefono.

Il contrasto reale su Redmi 14C resta da verificare (vedi `VERIFICA_FASE_D.md`);
qui si controlla che il tema segua la preferenza di sistema, che i componenti
principali usino token invece di colori fissi e che gli esiti HTMX siano
annunciati ai lettori di schermo.
"""

from __future__ import annotations

from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
TEMPLATE = BASE / "app" / "template"
CSS = BASE / "app" / "static" / "css" / "sorgente.css"
CSS_COMPILATO = BASE / "app" / "static" / "css" / "app.css"


def blocco(testo: str, selettore: str) -> str:
    inizio = testo.index(selettore)
    return testo[inizio : testo.index("}", inizio)]


def test_tema_segue_la_preferenza_con_default_chiaro():
    base = (TEMPLATE / "base.html").read_text(encoding="utf-8")
    assert '<meta name="color-scheme" content="light dark">' in base
    assert 'media="(prefers-color-scheme: light)"' in base
    assert 'media="(prefers-color-scheme: dark)"' in base

    css = CSS.read_text(encoding="utf-8")
    assert "@media (prefers-color-scheme: dark)" in css
    luce = css.split("@media (prefers-color-scheme: dark)")[0]
    assert "--md-sys-color-surface: #f8fafc" in luce
    assert "--md-sys-color-on-surface: #0f172a" in luce


def test_componenti_contrastati_usano_i_token():
    css = CSS.read_text(encoding="utf-8")
    for selettore in (
        ".esito-ok",
        ".esito-ko",
        ".etichetta-carico",
        ".etichetta-scarico",
        ".etichetta-montaggio",
        ".etichetta-giustificazione",
        ".col-contato",
    ):
        regola = blocco(css, selettore)
        assert "#" not in regola, f"{selettore} usa ancora un colore fisso: {regola}"


def test_esiti_htmx_vengono_annunciati():
    allegati = {
        "movimenti/_esito_storno.html": 'role="status" aria-live="polite"',
        "movimenti/schermata.html": 'id="esito-operazione" role="status" aria-live="polite"',
        "diagnostica.html": 'id="esito-manuale" class="avviso avviso-info" role="status"',
    }
    for percorso, atteso in allegati.items():
        testo = (TEMPLATE / percorso).read_text(encoding="utf-8")
        assert atteso in testo, f"{percorso}: manca l'annuncio HTMX"


def test_campi_di_ricerca_hanno_etichetta():
    for percorso in (
        "oggetti/lista.html",
        "oggetti/distinta.html",
        "macchine/dettaglio.html",
    ):
        testo = (TEMPLATE / percorso).read_text(encoding="utf-8")
        assert 'type="search"' in testo
        assert "aria-label=" in testo, f"{percorso}: campo di ricerca senza etichetta"


def test_ordine_focus_salta_al_contenuto_e_nav():
    base = (TEMPLATE / "base.html").read_text(encoding="utf-8")
    skip = base.index('class="salta-al-contenuto"')
    main = base.index('<main id="contenuto"')
    nav = base.index('<nav class="nav-mobile"')
    footer = base.index("<footer")
    assert skip < main < nav < footer, "ordine di focus non coerente"


def test_css_compilato_ha_i_token_di_tema():
    css = CSS_COMPILATO.read_text(encoding="utf-8")
    assert "prefers-color-scheme:dark" in css
    assert "color-scheme:light dark" in css
