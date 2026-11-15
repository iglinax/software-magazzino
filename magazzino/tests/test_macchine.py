"""Test della Fase 3: il modello macchina e la verifica di disponibilita'.

La macchina e' il terzo livello: sotto ci sono gli assemblaggi, sotto gli
assemblaggi i ricambi. La verifica ricalca la meccanica degli assemblaggi
fantasma, ma la radice non e' un oggetto di magazzino.

I test verificano tre cose:
- quanto materiale serve davvero per una macchina (anche con assemblaggi
  fantasma annidati)
- che cosa manca quando manca, e di quanto
- che lo scarico della macchina si registri come uno scarico qualsiasi:
  stesso blocco sulla giacenza, stessa forzatura, stesse giacenze.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_sessione
from app.main import app
from app.modelli import Macchina, MacchinaComponente, Movimento, Oggetto
from app.servizi.macchine import esplodi_macchina, foglie_albero, verifica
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
        c.sessione = factory()  # tipo: ignore[attr-defined]
        yield c
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture()
def magazzino(client):
    """Un telaio fantasma fatto di tre pezzi, con il stock gia' dentro.

    Il telaio e' fantasma: non sta a magazzino, e scaricarlo scala i suoi
    pezzi. Serve a provare che la macchina scende fino ai ricambi.
    """
    sessione = client.sessione
    basamento = crea_parte(sessione, "BAS-1", giacenza=10, descrizione="Basamento")
    esterno = crea_parte(sessione, "EST-1", giacenza=4, descrizione="Esterno")
    interno = crea_parte(sessione, "INT-1", giacenza=20, descrizione="Interno")
    telaio = crea_assemblaggio(
        sessione,
        "TEL-1",
        componenti=[(basamento, 1), (esterno, 1), (interno, 2)],
        descrizione="Telaio completo",
    )
    sessione.flush()
    return {
        "basamento": basamento,
        "esterno": esterno,
        "interno": interno,
        "telaio": telaio,
    }


def crea_macchina(
    sessione: Session,
    codice: str = "MOD-1",
    descrizione: str = "Macchina di prova",
    componenti: list[tuple[Oggetto, int]] | None = None,
) -> Macchina:
    macchina = Macchina(codice=codice, descrizione=descrizione)
    sessione.add(macchina)
    sessione.flush()
    for posizione, (figlio, quantita) in enumerate(componenti or [], start=1):
        sessione.add(
            MacchinaComponente(
                macchina_id=macchina.id,
                oggetto_id=figlio.id,
                quantita=quantita,
                posizione=posizione,
            )
        )
    sessione.flush()
    return macchina


# --- il modello --------------------------------------------------------------


def test_il_modello_e_un_elenco_di_modelli(client):
    sessione = client.sessione
    crea_macchina(sessione, "MOD-A", "Primo modello")
    crea_macchina(sessione, "MOD-B", "Secondo modello")

    risposta = client.get("/macchine")
    assert risposta.status_code == 200
    assert "MOD-A" in risposta.text
    assert "MOD-B" in risposta.text


def test_il_modello_nuovo_apre_il_form_e_non_un_errore(client):
    """/macchine/nuovo deve arrivare al form.

    La rotta statica "/macchine/nuovo" e' dichiarata prima di
    "/macchine/{macchina_id}": altrimenti la rotta col parametro
    catturerebbe "nuovo" e risponderebbe 422.
    """
    risposta = client.get("/macchine/nuovo")
    assert risposta.status_code == 200
    assert "Nuovo modello" in risposta.text


def test_crea_un_modello(client):
    risposta = client.post(
        "/macchine",
        data={"codice": "MOD-X", "descrizione": "Modello nuovo"},
        follow_redirects=False,
    )
    assert risposta.status_code == 303
    assert risposta.headers["location"].startswith("/macchine/")

    dettaglio = client.get(risposta.headers["location"])
    assert "MOD-X" in dettaglio.text


def test_codice_modello_duplicato_rifiutato(client):
    sessione = client.sessione
    crea_macchina(sessione, "MOD-1")
    risposta = client.post(
        "/macchine", data={"codice": "MOD-1", "descrizione": "Altro modello"}
    )
    assert risposta.status_code == 400
    assert "Esiste già un modello" in risposta.text


def test_descrizione_modello_obbligatoria(client):
    risposta = client.post("/macchine", data={"codice": "MOD-2", "descrizione": ""})
    assert risposta.status_code == 400
    assert "descrizione è obbligatoria" in risposta.text


# --- la verifica di disponibilita' --------------------------------------------


def test_la_macchina_scende_fino_ai_ricambio(client, magazzino):
    """Un telaio dentro la macchina vale i suoi pezzi, non "un telaio"."""
    sessione = client.sessione
    macchina = crea_macchina(
        sessione, componenti=[(magazzino["telaio"], 1), (magazzino["esterno"], 2)]
    )

    esploso = esplodi_macchina(sessione, macchina, 1)
    assert esploso[magazzino["basamento"].id] == 1
    assert esploso[magazzino["esterno"].id] == 3  # 1 dal telaio + 2 diretti
    assert esploso[magazzino["interno"].id] == 2


def test_quante_macchine_si_possono_costruire(client, magazzino):
    """Il pezzo scarso e' quello che limita.

    La macchina chiede 1 telaio e 2 esterni diretti. Ma il telaio fantasma
    chiede a sua volta 1 esterno: per ogni macchina servono 3 esterni, e in
    magazzino ne ci sono 4 -> si puo' fare una macchina sola.
    """
    sessione = client.sessione
    macchina = crea_macchina(
        sessione, componenti=[(magazzino["telaio"], 1), (magazzino["esterno"], 2)]
    )

    controllo = verifica(sessione, macchina, 1)
    assert controllo.quantita == 1
    assert controllo.limitante is not None
    assert controllo.limitante.codice == "EST-1"
    assert controllo.completa


def test_quando_mancano_pezzi_sono_detti_uno_per_uno(client, magazzino):
    sessione = client.sessione
    # 4 esterni ma 6 per macchina: mancano 2
    macchina = crea_macchina(sessione, componenti=[(magazzino["esterno"], 6)])

    controllo = verifica(sessione, macchina, 1)
    assert controllo.quantita == 0
    assert not controllo.completa

    mancanti = controllo.mancanti
    assert len(mancanti) == 1
    assert mancanti[0].oggetto.codice == "EST-1"
    assert mancanti[0].mancante == 2
    assert mancanti[0].richiesto == 6
    assert mancanti[0].disponibile == 4


def test_la_verifica_conta_anche_le_macchine_richieste(client, magazzino):
    """Verificare 3 macchine: se ne manca una, lo dice di quella."""
    sessione = client.sessione
    macchina = crea_macchina(sessione, componenti=[(magazzino["esterno"], 2)])

    controllo = verifica(sessione, macchina, 3)
    assert not controllo.completa
    assert controllo.mancanti[0].mancante == 2  # servono 6, ce ne sono 4
    assert controllo.mancanti[0].richiesto == 6


def test_modello_senza_componenti_non_e_costruibile(client):
    sessione = client.sessione
    macchina = crea_macchina(sessione)

    controllo = verifica(sessione, macchina, 1)
    assert controllo.quantita == 0
    assert controllo.distinta_vuota


def test_la_pagina_del_modello_mostra_la_verifica(client, magazzino):
    sessione = client.sessione
    macchina = crea_macchina(
        sessione, componenti=[(magazzino["telaio"], 1), (magazzino["esterno"], 2)]
    )

    risposta = client.get(f"/macchine/{macchina.id}")
    assert risposta.status_code == 200
    assert "MOD-1" in risposta.text
    assert "BAS-1" in risposta.text  # il pezzo che c'e' dentro il telaio
    assert "si possono costruire 1" in risposta.text


def test_aggiungere_e_togliere_un_componente(client, magazzino):
    sessione = client.sessione
    macchina = crea_macchina(sessione)

    risposta = client.post(
        f"/macchine/{macchina.id}/aggiungi",
        data={"oggetto_id": str(magazzino["esterno"].id), "quantita": "2"},
    )
    assert risposta.status_code == 200
    assert "EST-1" in risposta.text

    sessione.expire_all()
    assert sessione.query(MacchinaComponente).count() == 1

    riga_id = sessione.query(MacchinaComponente).one().id
    risposta = client.post(f"/macchine/{macchina.id}/rimuovi/{riga_id}")
    assert risposta.status_code == 200
    assert "Nessun componente" in risposta.text


def test_aggiungere_due_volte_somma_le_quantita(client, magazzino):
    sessione = client.sessione
    macchina = crea_macchina(sessione)

    for _ in range(2):
        client.post(
            f"/macchine/{macchina.id}/aggiungi",
            data={"oggetto_id": str(magazzino["esterno"].id), "quantita": "3"},
        )

    sessione.expire_all()
    assert sessione.query(MacchinaComponente).count() == 1
    assert sessione.query(MacchinaComponente).one().quantita == 6


# --- lo scarico della macchina ------------------------------------------------


def test_lo_scarico_della_macchina_scala_i_ricambi(client, magazzino):
    sessione = client.sessione
    macchina = crea_macchina(
        sessione, componenti=[(magazzino["telaio"], 1), (magazzino["esterno"], 2)]
    )

    risposta = client.post(
        f"/macchine/{macchina.id}/scarico", data={"quantita": "1"}, follow_redirects=False
    )
    assert risposta.status_code == 200
    assert "Registrato" in risposta.text

    sessione.expire_all()
    # 1 basamento, 3 esterni (1 del telaio + 2 diretti), 2 interni
    assert sessione.get(Oggetto, magazzino["basamento"].id).giacenza == 9
    assert sessione.get(Oggetto, magazzino["esterno"].id).giacenza == 1
    assert sessione.get(Oggetto, magazzino["interno"].id).giacenza == 18


def test_lo_scarico_della_macchina_e_un_movimento_come_gli_altri(client, magazzino):
    sessione = client.sessione
    macchina = crea_macchina(sessione, componenti=[(magazzino["esterno"], 1)])

    client.post(f"/macchine/{macchina.id}/scarico", data={"quantita": "1"})

    sessione.expire_all()
    movimento = sessione.query(Movimento).order_by(Movimento.id.desc()).first()
    assert movimento is not None
    # il codice del modello finisce nel riferimento: si sa da dove e' partito
    assert "MOD-1" in movimento.riferimento


def test_scarico_bloccato_che_manca_materiale(client, magazzino):
    sessione = client.sessione
    macchina = crea_macchina(sessione, componenti=[(magazzino["esterno"], 10)])

    risposta = client.post(f"/macchine/{macchina.id}/scarico", data={"quantita": "1"})
    assert risposta.status_code == 409
    assert "bloccata" in risposta.text

    sessione.expire_all()
    # niente scritto
    assert sessione.get(Oggetto, magazzino["esterno"].id).giacenza == 4
    assert sessione.query(Movimento).count() == 0


def test_scarico_forzato_registra_e_segnala(client, magazzino):
    sessione = client.sessione
    macchina = crea_macchina(sessione, componenti=[(magazzino["esterno"], 10)])

    risposta = client.post(
        f"/macchine/{macchina.id}/scarico",
        data={"quantita": "1", "forzato": "true"},
    )
    assert "forzatura" in risposta.text.lower()

    sessione.expire_all()
    assert sessione.get(Oggetto, magazzino["esterno"].id).giacenza == -6
    movimento = sessione.query(Movimento).order_by(Movimento.id.desc()).first()
    assert movimento.forzato is True


def test_scarico_di_modello_senza_componenti_rifiutato(client):
    sessione = client.sessione
    macchina = crea_macchina(sessione)

    risposta = client.post(f"/macchine/{macchina.id}/scarico", data={"quantita": "1"})
    assert risposta.status_code == 400
    assert "non ha componenti" in risposta.text


def test_la_pagina_di_scarico_mostra_il_blocco(client, magazzino):
    sessione = client.sessione
    macchina = crea_macchina(sessione, componenti=[(magazzino["esterno"], 10)])

    risposta = client.get(f"/macchine/{macchina.id}/scarico")
    assert risposta.status_code == 200
    assert "Mancano questi pezzi" in risposta.text
    assert "Forza e registra" in risposta.text


# --- report -------------------------------------------------------------------


def test_report_giacenze_per_macchina(client, magazzino):
    sessione = client.sessione
    crea_macchina(sessione, componenti=[(magazzino["esterno"], 2)])

    risposta = client.get("/report/macchine")
    assert risposta.status_code == 200
    assert "MOD-1" in risposta.text
    assert "EST-1" in risposta.text


def test_stampa_del_foglio_macchina(client, magazzino):
    sessione = client.sessione
    macchina = crea_macchina(
        sessione, componenti=[(magazzino["telaio"], 1), (magazzino["esterno"], 2)]
    )

    risposta = client.get(f"/macchine/{macchina.id}/stampa")
    assert risposta.status_code == 200
    assert "Foglio di prelievo macchina" in risposta.text
    assert "BAS-1" in risposta.text  # anche i pezzi dentro il telaio


# --- modello senza componenti: l'avviso giusto, nessuna forzatura ------------


def test_modello_senza_componenti_mostra_l_avviso_giusto(client):
    """Un modello vuoto deve dirlo, non offrire un bottone inutile.

    Contro la regressione: il template chiedeva `distingta_vuota` invece di
    `distinta_vuota`. In Jinja un attributo inesistente e' falso, quindi
    l'avviso "non ha componenti" non compariva mai e la pagina di scarico
    offriva "Forza e registra" su un modello da cui non si puo' scaricare
    nulla.
    """
    sessione = client.sessione
    macchina = crea_macchina(sessione)

    dettaglio = client.get(f"/macchine/{macchina.id}")
    assert dettaglio.status_code == 200
    assert "non ha componenti" in dettaglio.text


def test_modello_senza_componenti_non_offre_la_forzatura(client):
    sessione = client.sessione
    macchina = crea_macchina(sessione)

    scarico = client.get(f"/macchine/{macchina.id}/scarico")
    assert scarico.status_code == 200
    assert "Forza e registra" not in scarico.text


# --- l'albero dei pezzi -------------------------------------------------------


def test_la_verifica_mostra_da_quale_assemblaggio_viene_ogni_pezzo(client, magazzino):
    """I pezzi sono mostrati come albero, non come una lista piatta."""
    sessione = client.sessione
    macchina = crea_macchina(sessione, componenti=[(magazzino["telaio"], 1)])

    risposta = client.get(f"/macchine/{macchina.id}")
    assert risposta.status_code == 200
    # il telaio e' al primo livello, i suoi pezzi sono rientrati
    assert "TEL-1" in risposta.text
    assert "BAS-1" in risposta.text
    assert "padding-left: 18px" in risposta.text  # i pezzi dentro il telaio


def test_l_albero_conta_come_la_verifica(client, magazzino):
    """L'albero e il conteggio devono dire le stesse cose.

    Se i due calcoli divergono, la schermata mostrerebbe un pezzo che
    l'anteprima non scala: in magazzino significa prendere il pezzo sbagliato.
    """
    sessione = client.sessione
    macchina = crea_macchina(
        sessione, componenti=[(magazzino["telaio"], 1), (magazzino["esterno"], 2)]
    )
    sessione.expire_all()
    macchina = sessione.get(Macchina, macchina.id)

    controllo = verifica(sessione, macchina, 1)
    foglie = foglie_albero(controllo.albero)

    atteso = {r.oggetto.codice: r.richiesto for r in controllo.righe}
    ottenuto = {}
    for foglia in foglie:
        ottenuto[foglia.oggetto.codice] = (
            ottenuto.get(foglia.oggetto.codice, 0) + foglia.quantita
        )

    assert ottenuto == atteso


def test_l_albero_scende_dentro_l_assemblaggio_fantasma(client, magazzino):
    sessione = client.sessione
    macchina = crea_macchina(sessione, componenti=[(magazzino["telaio"], 1)])
    sessione.expire_all()
    macchina = sessione.get(Macchina, macchina.id)

    controllo = verifica(sessione, macchina, 1)
    foglie = foglie_albero(controllo.albero)

    # dentro il telaio ci sono tre pezzi: il telaio non e' una foglia
    assert [f.oggetto.codice for f in foglie] == ["BAS-1", "EST-1", "INT-1"]
    # l'interno era richiesto due volte
    interno = [f for f in foglie if f.oggetto.codice == "INT-1"][0]
    assert interno.quantita == 2


# --- il movimento porta il collegamento al modello ----------------------------


def test_lo_scarico_della_macchina_collega_il_movimento_al_modello(client, magazzino):
    """Lo scarico di una macchina deve dire quale modello e' stato.

    Il riferimento testuale si legge a occhio, ma il collegamento e' un dato
    vero: con quello si puo' chiedere quante macchine di un modello sono
    uscite, senza andare a cercare una stringa.
    """
    sessione = client.sessione
    macchina = crea_macchina(sessione, componenti=[(magazzino["esterno"], 1)])

    risposta = client.post(f"/macchine/{macchina.id}/scarico", data={"quantita": "1"})
    assert risposta.status_code == 200

    sessione.expire_all()
    movimento = sessione.query(Movimento).order_by(Movimento.id.desc()).first()
    assert movimento.macchina_id == macchina.id
    assert movimento.riferimento == "Macchina MOD-1"


def test_lo_storno_conserva_il_collegamento_con_il_modello(client, magazzino):
    sessione = client.sessione
    macchina = crea_macchina(sessione, componenti=[(magazzino["esterno"], 1)])

    client.post(f"/macchine/{macchina.id}/scarico", data={"quantita": "1"})
    sessione.expire_all()
    originale = sessione.query(Movimento).order_by(Movimento.id.desc()).first()

    risposta = client.post(f"/movimenti/{originale.id}/storna", data={"nota": ""})
    assert risposta.status_code == 200

    sessione.expire_all()
    storno = sessione.query(Movimento).order_by(Movimento.id.desc()).first()
    assert storno.macchina_id == macchina.id
    assert storno.storna_di == originale.id


def test_un_movimento_normale_non_ha_macchina(client, magazzino):
    """Solo lo scarico di una macchina porta il collegamento."""
    sessione = client.sessione
    oggetto = magazzino["esterno"]

    import json
    righe = json.dumps([{"oggetto_id": oggetto.id, "quantita": 1}])

    risposta = client.post(
        "/movimenti/conferma",
        data={
            "tipo_pagina": "scarico",
            "righe": righe,
        },
    )
    assert risposta.status_code == 200

    sessione.expire_all()
    movimento = sessione.query(Movimento).order_by(Movimento.id.desc()).first()
    assert movimento.macchina_id is None
