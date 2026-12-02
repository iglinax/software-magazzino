"""La pagina di diagnosi deve essere raggiungibile e dichiarare la catena.

Non puo' provare la fotocamera (serve un dispositivo reale con permesso),
ma puo' e deve dichiarare senza ambiguità se il server è in HTTPS: se la
pagina dicesse "funziona" mentre il server è in chiaro, la diagnosi
smentirebbe se stessa.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import impostazioni
from app.database import Base, get_sessione
from app.main import app


def _client() -> TestClient:
    # Isola il file locale della password di diagnostica dai test.
    tmp = tempfile.mkdtemp()
    impostazioni.diagnostica_password_file = Path(tmp) / "diagnostica_password.json"
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def _sessione():
        db = factory()
        try:
            yield db
            db.commit()
        finally:
            db.close()

    app.dependency_overrides[get_sessione] = _sessione
    return TestClient(app)


def _imposta_password(c, password="password-test"):
    return c.post(
        "/diagnostica/imposta-password",
        data={"nuova_password": password},
        follow_redirects=False,
    )


def _login(c, password="password-test"):
    _imposta_password(c, password)
    return c.post("/diagnostica/sblocca", data={"password": password}, follow_redirects=False)


def test_diagnostica_risponde():
    with _client() as c:
        _login(c)
        risposta = c.get("/diagnostica")
    assert risposta.status_code == 200
    assert "Prova fotocamera" in risposta.text


def test_diagnostica_carica_il_lettore_e_il_fallback():
    """I tre livelli della catena devono essere presenti nella pagina.

    Se un giorno manca ZXing.min.js, la webcam del PC smette di leggere i
    codici e il problema si vede solo in magazzino.
    """
    with _client() as c:
        _login(c)
        testo = c.get("/diagnostica").text

    assert "/static/js/zxing.min.js" in testo
    assert "/static/js/lettore-barcode.js" in testo
    assert "/static/js/diagnostica.js" in testo
    # il livello 3 (digitare il codice) deve esserci: e' l'unica via che
    # non puo' fallire, in magazzino non deve mai mancare
    assert 'id="form-manuale"' in testo
    assert "sempre attivo" in testo


def test_diagnostica_dichiara_lo_stato_https():
    """Lo stato HTTPS arriva dalla configurazione, non dal JavaScript."""
    from app.config import Impostazioni

    with _client() as c:
        _login(c)
        testo = c.get("/diagnostica").text

    # Nel test non ci sono certificati sul percorso di default, quindi
    # l'attesa e' che la pagina lo dichiari: il dato non puo' essere inventato
    # dal browser.
    atteso = "true" if Impostazioni().usa_https else "false"
    assert f'data-https="{atteso}"' in testo


def test_esci_rimanda_alla_anagrafica():
    with _client() as c:
        risposta = c.get("/diagnostica/esci", follow_redirects=False)
    assert risposta.status_code == 303
    assert risposta.headers["location"] == "/oggetti"


def test_diagnostica_senza_password_accessibile():
    with _client() as c:
        risposta = c.get("/diagnostica")
    assert risposta.status_code == 200
    assert "Prova fotocamera" in risposta.text
    assert "Sblocca" not in risposta.text


def test_impostare_password_salva_hash_non_chiaro_e_richiede_sblocco():
    with _client() as c:
        _imposta_password(c, "mia-password-locale")
        percorso = impostazioni.diagnostica_password_file_assoluto
        assert percorso.is_file()
        contenuto = json.loads(percorso.read_text(encoding="utf-8"))
        assert contenuto["salt_b64"]
        assert contenuto["hash_b64"]
        assert "mia-password-locale" not in percorso.read_text(encoding="utf-8")

        # Dopo aver impostato la password, aprire la pagina richiede il sblocco.
        nuovo = _client()
        with nuovo as c2:
            # riusa lo stesso file locale appena creato
            impostazioni.diagnostica_password_file = percorso
            bloccata = c2.get("/diagnostica")
            assert bloccata.status_code == 200
            assert "Sblocca" in bloccata.text
            assert "Prova fotocamera" not in bloccata.text

            sblocca = c2.post(
                "/diagnostica/sblocca",
                data={"password": "mia-password-locale"},
                follow_redirects=False,
            )
            assert sblocca.status_code == 303
            sbloccata = c2.get("/diagnostica")
            assert "Prova fotocamera" in sbloccata.text