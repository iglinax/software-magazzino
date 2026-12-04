"""Criteri di accettazione della Fase C (componenti e template MD3).

La parte visiva non e' verificabile dai test Python, ma i contratti che la
sostengono si: navigazione mobile, tabelle trasformate in card, dialog di
ricerca, Loading states e filtro dello storico per codice alfanumerico.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.database import get_sessione
from app.main import app
from app.modelli import TipoMovimento
from app.servizi import movimenti as mv
from tests.fabriche import crea_parte

BASE = Path(__file__).resolve().parent.parent
TEMPLATE = BASE / "app" / "template"
CSS = BASE / "app" / "static" / "css" / "sorgente.css"
CSS_COMPILATO = BASE / "app" / "static" / "css" / "app.css"
JS = BASE / "app" / "static" / "js" / "movimenti.js"


@pytest.fixture()
def client(sessione):
    def _sessione():
        yield sessione

    app.dependency_overrides[get_sessione] = _sessione
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.clear()


def test_navigazione_mobile_con_destinazioni_e_safe_area():
    base = (TEMPLATE / "base.html").read_text(encoding="utf-8")
    assert '<nav class="nav-mobile"' in base
    for destinazione in ("/", "/movimenti/scarico", "/movimenti/carico", "/report/giacenze", "/storico"):
        assert f'href="{destinazione}"' in base
    css = CSS.read_text(encoding="utf-8")
    assert ".nav-mobile" in css
    assert "env(safe-area-inset-bottom" in css
    assert "grid-template-columns: repeat(5" in css


@pytest.mark.parametrize(
    "percorso",
    [
        "dashboard.html",
        "oggetti/lista.html",
        "oggetti/_righe_distinta.html",
        "report/giacenze.html",
        "movimenti/storico.html",
    ],
)
def test_le_tabelle_principali_diventano_card(percorso):
    testo = (TEMPLATE / percorso).read_text(encoding="utf-8")
    assert "tabella-card" in testo, f"{percorso} non usa le card su mobile"
    assert "data-label=" in testo, f"{percorso} non etichetta le celle"
    assert "tabella-contenitore-card" in testo


def test_css_delle_card_e_dello_scorrimento():
    css = CSS.read_text(encoding="utf-8")
    assert "content: attr(data-label)" in css
    assert ".tabella-card tr" in css
    assert "Scorri" in css


def test_ricerca_a_mano_e_un_dialog_con_caricamento():
    pagina = (TEMPLATE / "movimenti" / "schermata.html").read_text(encoding="utf-8")
    assert 'role="dialog"' in pagina
    assert 'aria-modal="true"' in pagina
    assert 'id="stato-ricerca"' in pagina
    assert 'role="status"' in pagina

    js = JS.read_text(encoding="utf-8")
    assert "evento.key === 'Escape'" in js
    assert "ultimoFocus.focus()" in js
    assert "stato.hidden = false" in js


def test_form_lungo_ha_sezione_richiudibile():
    form = (TEMPLATE / "oggetti" / "form.html").read_text(encoding="utf-8")
    assert 'id="btn-dati-opzionali"' in form
    assert 'aria-controls="dati-opzionali"' in form
    assert 'id="dati-opzionali"' in form
    assert "richiudibile.js" in form


def test_stati_vuoti_sono_annunciati():
    for percorso in ("oggetti/lista.html", "movimenti/storico.html", "macchine/lista.html"):
        testo = (TEMPLATE / percorso).read_text(encoding="utf-8")
        assert 'class="vuoto" role="alert"' in testo, f"{percorso}: stato vuoto senza role"


def test_stati_pressi_e_focus_dei_campi():
    css = CSS.read_text(encoding="utf-8")
    assert ".btn:active" in css
    assert ".campo input:focus" in css
    assert "white-space: nowrap" in css
    assert "text-overflow: ellipsis" in css


def test_css_compilato_contiene_la_fase_c():
    css = CSS_COMPILATO.read_text(encoding="utf-8")
    assert ".nav-mobile" in css
    assert ".tabella-card" in css
    assert "safe-area-inset-bottom" in css


def test_storico_si_filtra_per_codice_alfanumerico(client, sessione):
    vite = crea_parte(sessione, "VIT-FC-900", giacenza=10)
    bullone = crea_parte(sessione, "BUL-FC-901", giacenza=10)
    mv.esegui(sessione, TipoMovimento.CARICO, [mv.RigaRichiesta(vite.id, 2)])
    mv.esegui(sessione, TipoMovimento.CARICO, [mv.RigaRichiesta(bullone.id, 3)])
    sessione.commit()

    risposta = client.get("/storico", params={"oggetto": "vit-fc-900"})
    assert risposta.status_code == 200
    assert "VIT-FC-900" in risposta.text
    assert "BUL-FC-901" not in risposta.text

    # il vecchio campo era type=number e non accettava questo valore
    pagina = (TEMPLATE / "movimenti" / "storico.html").read_text(encoding="utf-8")
    assert 'type="number" name="oggetto"' not in pagina
