"""Criteri di accettazione della Fase B (fondamenta MD3).

I test Python non vedono l'aspetto, ma possono controllare che le fondamenta
ci siano davvero: token di tipografia/forme/elevazione/motion, font servito
localmente e rispetto di `prefers-reduced-motion` anche lato HTMX.
"""

from __future__ import annotations

from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CSS = BASE / "app" / "static" / "css" / "sorgente.css"
CSS_COMPILATO = BASE / "app" / "static" / "css" / "app.css"
BASE_HTML = BASE / "app" / "template" / "base.html"
MOTION_JS = BASE / "app" / "static" / "js" / "motion.js"
FONT = BASE / "app" / "static" / "fonts" / "roboto-latin-variable.woff2"


def test_i_token_md3_sono_presenti():
    testo = CSS.read_text(encoding="utf-8")
    for token in (
        "--md-sys-type-display-small-size",
        "--md-sys-type-headline-small-size",
        "--md-sys-type-title-large-size",
        "--md-sys-type-body-large-size",
        "--md-sys-type-label-small-size",
        "--md-sys-shape-corner-none",
        "--md-sys-shape-corner-xs",
        "--md-sys-shape-corner-xl",
        "--md-sys-elevation-level0",
        "--md-sys-elevation-level5",
        "--md-sys-motion-duration-short1",
        "--md-sys-motion-easing-standard",
    ):
        assert token in testo, f"manca il token MD3 {token}"


def test_le_regole_usano_i_token_invece_dei_valori_fissi():
    testo = CSS.read_text(encoding="utf-8")
    assert ".titolo-pagina" in testo
    assert "font-size: var(--md-sys-type-headline-small-size)" in testo
    assert "font-family: var(--md-sys-type-font)" in testo
    assert "transition: transform var(--md-sys-motion-duration-short1)" in testo
    assert "@media (prefers-reduced-motion: reduce)" in testo
    for classe in (
        ".text-headline-small",
        ".text-title-large",
        ".text-body-large",
        ".text-label-medium",
    ):
        assert classe in testo, f"manca la classe di testo MD3 {classe}"


def test_il_font_e_locale_e_viene_servito():
    from fastapi.testclient import TestClient

    from app.main import app

    assert FONT.is_file(), "manca il file del font Roboto locale"
    testo = CSS.read_text(encoding="utf-8")
    assert "@font-face" in testo
    assert "roboto-latin-variable.woff2" in testo
    assert "font-weight: 100 900" in testo, "il font variabile copre tutti i pesi"
    assert "text-body-large" in BASE_HTML.read_text(encoding="utf-8")

    with TestClient(app) as client:
        risposta = client.get("/static/fonts/roboto-latin-variable.woff2")
    assert risposta.status_code == 200
    assert risposta.headers["content-type"].startswith("font/")


def test_nessuna_richiesta_di_font_verso_l_esterno():
    testo = BASE_HTML.read_text(encoding="utf-8")
    assert "fonts.googleapis" not in testo
    assert "fonts.gstatic" not in testo


def test_anche_htmx_rispetta_reduced_motion():
    testo = MOTION_JS.read_text(encoding="utf-8")
    assert "prefers-reduced-motion" in testo
    assert "defaultSwapDelay = 0" in testo
    assert "defaultSettleDelay = 0" in testo
    assert "motion.js" in BASE_HTML.read_text(encoding="utf-8")


def test_il_css_compilato_contiene_le_fondamenta():
    testo = CSS_COMPILATO.read_text(encoding="utf-8")
    assert "--md-sys-type-headline-small-size" in testo
    assert "--md-sys-elevation-level5" in testo
    assert "prefers-reduced-motion:reduce" in testo
    assert "roboto-latin-variable.woff2" in testo
