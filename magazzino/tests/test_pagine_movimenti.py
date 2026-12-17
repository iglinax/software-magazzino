"""Test d'integrazione di movimenti, dashboard, storico e report.

Verificano il percorso completo come lo percorre l'operatore: dal codice
letto allo scanner fino al movimento registrato e alla giacenza aggiornata.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_sessione
from app.main import app
from app.modelli import Movimento, Oggetto, TipoMovimento
from tests.fabriche import crea_assemblaggio, crea_parte


@pytest.fixture()
def client():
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
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app.dependency_overrides[get_sessione] = _sessione
    with TestClient(app) as c:
        c.sessione = factory()  # type: ignore[attr-defined]
        yield c
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture()
def magazzino(client):
    """Lo stock iniziale entra da veri movimenti, come in produzione."""
    sessione = client.sessione
    dati = {
        "basamento": crea_parte(
            sessione, "BAS-1", giacenza=0, barcode="1111111111111",
            descrizione="Basamento telaio"
        ),
        "esterno": crea_parte(sessione, "EST-1", giacenza=0, descrizione="Esterno telaio"),
        "interno": crea_parte(sessione, "INT-1", giacenza=0, descrizione="Interno telaio"),
        "vite": crea_parte(sessione, "VIT-1", giacenza=0, descrizione="Vite M8x30"),
    }
    sessione.flush()

    dati["telaio"] = crea_assemblaggio(
        sessione,
        "TEL-1",
        componenti=[(dati["basamento"], 1), (dati["esterno"], 1), (dati["interno"], 2)],
        descrizione="Telaio completo",
    )
    dati["gruppo"] = crea_assemblaggio(
        sessione,
        "GRP-1",
        componenti=[(dati["vite"], 4)],
        stoccato=True,
        descrizione="Gruppo pompa",
    )
    sessione.flush()

    # carichi iniziali, registrati come movimenti
    for chiave, quantita in (
        ("basamento", 10),
        ("esterno", 10),
        ("interno", 20),
        ("vite", 100),
    ):
        client.post(
            "/movimenti/conferma",
            data={
                "tipo_pagina": "carico",
                "righe": json.dumps([{"oggetto_id": dati[chiave].id, "quantita": quantita}]),
            },
        )
    return dati


def carrello(sessione, *coppie) -> str:
    return json.dumps(
        [{"oggetto_id": o.id, "quantita": q} for o, q in coppie],
    )


def giacenza(sessione, oggetto) -> int:
    """Legge la giacenza dal database, non dalla copia in memoria.

    Il test tiene aperta una sessione propria, mentre l'applicazione scrive
    con un'altra: senza rileggere, l'oggetto resterebbe quello di prima della
    modifica e il confronto darebbe sempre ragione al test.
    """
    sessione.expire_all()
    return sessione.get(Oggetto, oggetto.id).giacenza


# --- API scanner ------------------------------------------------------------


def test_api_identifica_un_articolo_dal_barcode(client, magazzino):
    risposta = client.get("/api/oggetto/1111111111111")
    assert risposta.status_code == 200
    corpo = risposta.json()
    assert corpo["codice"] == "BAS-1"
    assert corpo["giacenza"] == 10


def test_api_accetta_anche_il_codice_interno(client, magazzino):
    assert client.get("/api/oggetto/VIT-1").json()["codice"] == "VIT-1"


def test_api_dice_che_un_codice_sconosciuto_non_esiste(client, magazzino):
    risposta = client.get("/api/oggetto/0000000000000")
    assert risposta.status_code == 404
    assert "Nessun articolo" in risposta.json()["detail"]


def test_api_ricerca_cliente(client, magazzino):
    """La ricerca guarda codice, descrizione e barcode."""
    risposta = client.get("/api/oggetti", params={"q": "Gruppo pompa"})
    assert risposta.status_code == 200
    assert [o["codice"] for o in risposta.json()] == ["GRP-1"]

    # anche per barcode
    per_barcode = client.get("/api/oggetti", params={"q": "1111111111111"})
    assert [o["codice"] for o in per_barcode.json()] == ["BAS-1"]


def test_api_espone_la_disponibilita_dei_fantasmi(client, magazzino):
    """Il magazziniere deve poter sapere subito se un telaio e' fattibile."""
    risposta = client.get("/api/oggetto/TEL-1").json()
    assert risposta["tipo"] == "ASSEMBLAGGIO"
    assert risposta["stoccato"] is False
    assert risposta["disponibilita"] == 10  # 10 basamenti, 10 esterni, 20 interni


# --- schermata --------------------------------------------------------------


def test_schermata_scarico_disponibile(client):
    risposta = client.get("/movimenti/scarico")
    assert risposta.status_code == 200
    assert "Scarico" in risposta.text
    assert "Scansiona" in risposta.text


def test_tipi_di_movimento_sono_tre_e_scelgibili(client):
    for pagina in ("carico", "scarico", "montaggio"):
        assert client.get(f"/movimenti/{pagina}").status_code == 200
    # uno sconosciuto non deve rompere nulla: torna allo scarico
    risposta = client.get("/movimenti/pippo", follow_redirects=False)
    assert risposta.status_code == 303


# --- anteprima --------------------------------------------------------------


def test_anteprima_mostra_i_pezzi_di_un_assemblaggio(client, magazzino):
    risposta = client.post(
        "/movimenti/anteprima",
        data={
            "tipo_pagina": "scarico",
            "righe": carrello(client.sessione, (magazzino["telaio"], 1)),
        },
    )
    assert risposta.status_code == 200
    # le tre righe dei pezzi, con le quantita' della distinta
    assert "BAS-1" in risposta.text
    assert "INT-1" in risposta.text
    assert "da TEL-1" in risposta.text  # ogni pezzo dichiara da dove viene


def test_anteprima_non_scrive_nulla(client, magazzino):
    prima = giacenza(client.sessione, magazzino["interno"])
    client.post(
        "/movimenti/anteprima",
        data={
            "tipo_pagina": "scarico",
            "righe": carrello(client.sessione, (magazzino["telaio"], 5)),
        },
    )
    assert giacenza(client.sessione, magazzino["interno"]) == prima


def test_anteprima_segnala_la_giacenza_insufficiente(client, magazzino):
    risposta = client.post(
        "/movimenti/anteprima",
        data={
            "tipo_pagina": "scarico",
            "righe": carrello(client.sessione, (magazzino["telaio"], 50)),
        },
    )
    assert "insufficiente" in risposta.text
    assert "ne mancano" in risposta.text


# --- conferma ---------------------------------------------------------------


def test_scarico_di_assemblaggio_aggiorna_tutte_le_giacenze(client, magazzino):
    sessione = client.sessione
    risposta = client.post(
        "/movimenti/conferma",
        data={
            "tipo_pagina": "scarico",
            "righe": carrello(sessione, (magazzino["telaio"], 2)),
            "riferimento": "Cliente Rossi",
        },
    )
    assert risposta.status_code == 200
    assert "Registrato" in risposta.text

    assert giacenza(sessione, magazzino["basamento"]) == 8
    assert giacenza(sessione, magazzino["esterno"]) == 8
    assert giacenza(sessione, magazzino["interno"]) == 16


def test_carico_registrato_con_causale(client, magazzino):
    sessione = client.sessione
    risposta = client.post(
        "/movimenti/conferma",
        data={
            "tipo_pagina": "carico",
            "causale": "RITORNO_CLIENTE",
            "righe": carrello(sessione, (magazzino["vite"], 25)),
            "riferimento": "Reso n. 42",
        },
    )
    assert "Registrato" in risposta.text
    assert giacenza(sessione, magazzino["vite"]) == 125


def test_montaggio_registrato(client, magazzino):
    sessione = client.sessione
    risposta = client.post(
        "/movimenti/conferma",
        data={"tipo_pagina": "montaggio", "righe": carrello(sessione, (magazzino["gruppo"], 3))},
    )
    assert "Registrato" in risposta.text
    assert giacenza(sessione, magazzino["vite"]) == 100 - 12
    assert giacenza(sessione, magazzino["gruppo"]) == 3


def test_conferma_senza_righe_rifiutata(client, magazzino):
    risposta = client.post(
        "/movimenti/conferma", data={"tipo_pagina": "carico", "righe": "[]"}
    )
    assert risposta.status_code == 400
    assert "almeno un articolo" in risposta.text


def test_blocco_per_giacenza_insufficiente(client, magazzino):
    sessione = client.sessione
    risposta = client.post(
        "/movimenti/conferma",
        data={
            "tipo_pagina": "scarico",
            "righe": carrello(sessione, (magazzino["esterno"], 40)),
        },
    )
    assert risposta.status_code == 409
    assert "bloccata" in risposta.text
    # niente scritto
    assert giacenza(sessione, magazzino["esterno"]) == 10


def test_forzatura_registra_e_segnala(client, magazzino):
    sessione = client.sessione
    risposta = client.post(
        "/movimenti/conferma",
        data={
            "tipo_pagina": "scarico",
            "righe": carrello(sessione, (magazzino["esterno"], 40)),
            "forzato": "true",
        },
    )
    assert "forzatura" in risposta.text.lower()
    assert giacenza(sessione, magazzino["esterno"]) == -30

    movimento = sessione.query(Movimento).order_by(Movimento.id.desc()).first()
    assert movimento.forzato is True


def test_carico_di_fantasma_rifiutato_con_messaggio_chiaro(client, magazzino):
    risposta = client.post(
        "/movimenti/conferma",
        data={
            "tipo_pagina": "carico",
            "righe": carrello(client.sessione, (magazzino["telaio"], 1)),
        },
    )
    assert risposta.status_code == 400
    assert "fantasma" in risposta.text


def test_doppio_clic_sulla_conferma_registra_un_solo_movimento(client, magazzino):
    """La stessa chiave non deve creare due movimenti."""
    sessione = client.sessione
    dati = {
        "tipo_pagina": "carico",
        "righe": carrello(sessione, (magazzino["vite"], 10)),
        "chiave": "doppio-clic-test-1",
    }

    prima = client.post("/movimenti/conferma", data=dati)
    seconda = client.post("/movimenti/conferma", data=dati)

    assert prima.status_code == 200
    assert seconda.status_code == 200
    assert "Documento n." in prima.text and "Documento n." in seconda.text
    assert giacenza(sessione, magazzino["vite"]) == 110
    assert sessione.query(Movimento).count() == 5  # 4 carichi del fixture + 1


def test_una_chiave_bloccata_puo_essere_riusata_per_forzare(client, magazzino):
    """Un blocco non scrive: la chiave deve restare utilizzabile."""
    sessione = client.sessione
    dati = {
        "tipo_pagina": "scarico",
        "righe": carrello(sessione, (magazzino["esterno"], 40)),
        "chiave": "riuso-dopo-blocco-test-1",
    }

    bloccata = client.post("/movimenti/conferma", data=dati)
    assert bloccata.status_code == 409
    assert giacenza(sessione, magazzino["esterno"]) == 10

    forzata = client.post(
        "/movimenti/conferma", data={**dati, "forzato": "true"}
    )
    assert forzata.status_code == 200
    assert giacenza(sessione, magazzino["esterno"]) == -30
    assert sessione.query(Movimento).count() == 5


# --- storico ----------------------------------------------------------------


def test_storico_mostra_gia_i_carichi_iniziali(client, magazzino):
    """Lo storico mostra tutto, compresi i carichi iniziali."""
    risposta = client.get("/storico")
    assert risposta.status_code == 200
    assert "Carico" in risposta.text


def test_storico_mostra_i_movimenti(client, magazzino):
    sessione = client.sessione
    client.post(
        "/movimenti/conferma",
        data={
            "tipo_pagina": "scarico",
            "righe": carrello(sessione, (magazzino["telaio"], 1)),
            "riferimento": "Rossi",
        },
    )

    risposta = client.get("/storico")
    assert "Rossi" in risposta.text
    assert "Scarico" in risposta.text


def test_storico_filtrabile_per_tipo_e_data(client, magazzino):
    """I filtri devono restringere davvero, non sembrare che funzionino."""
    sessione = client.sessione
    carichi_iniziali = client.get("/storico", params={"tipo": "CARICO"}).text.count(
        "documento-numero"
    )
    assert carichi_iniziali == 4, "il fixture carica quattro articoli"

    client.post(
        "/movimenti/conferma",
        data={
            "tipo_pagina": "scarico",
            "righe": carrello(sessione, (magazzino["vite"], 5)),
        },
    )

    solo_scarichi = client.get("/storico", params={"tipo": "SCARICO"})
    assert solo_scarichi.text.count("documento-numero") == 1
    assert "Scarico" in solo_scarichi.text


def test_storno_dallo_storico(client, magazzino):
    sessione = client.sessione
    client.post(
        "/movimenti/conferma",
        data={
            "tipo_pagina": "scarico",
            "righe": carrello(sessione, (magazzino["vite"], 30)),
        },
    )
    assert giacenza(sessione, magazzino["vite"]) == 70

    movimento = sessione.query(Movimento).order_by(Movimento.id.desc()).first()
    risposta = client.post(f"/movimenti/{movimento.id}/storna")
    assert risposta.status_code == 200
    assert giacenza(sessione, magazzino["vite"]) == 100


def test_un_movimento_non_si_storna_due_volte(client, magazzino):
    """Il doppio clic su Storna non deve riportare indietro le giacenze due volte."""
    sessione = client.sessione
    client.post(
        "/movimenti/conferma",
        data={
            "tipo_pagina": "scarico",
            "righe": carrello(sessione, (magazzino["vite"], 30)),
        },
    )
    movimento = sessione.query(Movimento).order_by(Movimento.id.desc()).first()

    prima = client.post(f"/movimenti/{movimento.id}/storna")
    seconda = client.post(f"/movimenti/{movimento.id}/storna")

    assert prima.status_code == 200
    assert seconda.status_code == 400
    assert giacenza(sessione, magazzino["vite"]) == 100
    assert (
        sessione.query(Movimento).filter(Movimento.storna_di == movimento.id).count()
        == 1
    )


def test_stampa_storico(client, magazzino):
    risposta = client.get("/storico/stampa")
    assert risposta.status_code == 200
    assert "Storico movimenti" in risposta.text


# --- dashboard --------------------------------------------------------------


def test_dashboard_prima_di_ogni_movimento(client, magazzino):
    risposta = client.get("/")
    assert risposta.status_code == 200
    assert "articoli in anagrafica" in risposta.text
    assert "in forzatura" in risposta.text


def test_dashboard_mostra_gli_assemblaggi_non_disponibili(client, magazzino):
    sessione = client.sessione
    # scarica tutto il basamento: il telaio non e' piu' fattibile
    client.post(
        "/movimenti/conferma",
        data={
            "tipo_pagina": "scarico",
            "righe": carrello(sessione, (magazzino["basamento"], 10)),
        },
    )
    risposta = client.get("/")
    assert "non disponibili" in risposta.text
    assert "BAS-1" in risposta.text


def test_dashboard_mostra_i_movimenti_forzati(client, magazzino):
    sessione = client.sessione
    client.post(
        "/movimenti/conferma",
        data={
            "tipo_pagina": "scarico",
            "righe": carrello(sessione, (magazzino["vite"], 500)),
            "forzato": "true",
        },
    )
    risposta = client.get("/")
    assert "forzatura" in risposta.text


# --- report -----------------------------------------------------------------


def test_report_giacenze(client, magazzino):
    sessione = client.sessione
    client.post(
        "/movimenti/conferma",
        data={"tipo_pagina": "scarico", "righe": carrello(sessione, (magazzino["telaio"], 2))},
    )
    risposta = client.get("/report/giacenze")
    assert risposta.status_code == 200
    assert "Giacenze di magazzino" in risposta.text
    assert "BAS-1" in risposta.text


def test_report_csv_apribile_in_excel(client, magazzino):
    risposta = client.get("/report/giacenze.csv")
    assert risposta.status_code == 200
    assert "attachment" in risposta.headers["content-disposition"]
    righe = risposta.text.splitlines()
    assert righe[0].startswith("codice;descrizione")
    assert any("BAS-1" in r for r in righe)


def test_csv_protegge_i_campi_con_punto_e_virgola(client, magazzino):
    """Un file aperto in Excel non deve andare a pezzi su una descrizione."""
    sessione = client.sessione
    magazzino["vite"].descrizione = 'Vite, M8 "speciale"'
    sessione.flush()

    righe = client.get("/report/giacenze.csv").text.splitlines()
    riga = next(r for r in righe if "VIT-1" in r)
    assert '"Vite, M8 ""speciale"""' in riga


def test_stampa_giacenze(client, magazzino):
    risposta = client.get("/report/giacenze/stampa")
    assert risposta.status_code == 200
    assert "Giacenze di magazzino" in risposta.text


# --- manutenzione -----------------------------------------------------------


def test_ricalcolo_giacenze(client, magazzino):
    sessione = client.sessione
    risposta = client.post("/manutenzione/ricalcola")
    assert risposta.status_code == 200
    assert "Giacenze ricostruite" in risposta.text
