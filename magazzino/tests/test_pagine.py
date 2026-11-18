"""Test d'integrazione delle pagine: verificano che l'interfaccia si renda.

Non servono a provare la logica di magazzino (già coperta in test_distinte.py),
ma a evitare che un errore di template o di rotta si scopra solo sul PC aziendale.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_sessione
from app.main import app
from app.modelli import Oggetto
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

    def _sessione_che_gira():
        db = factory()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app.dependency_overrides[get_sessione] = _sessione_che_gira
    with TestClient(app) as c:
        c.sessione = factory()  # tipo: ignore[attr-defined]
        yield c
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def _popola(sessione: Session) -> Oggetto:
    """Crea l'albero di esempio e restituisce il telaio."""
    basamento = crea_parte(sessione, "BAS-001", giacenza=10, descrizione="Basamento telaio")
    esterno = crea_parte(sessione, "EST-001", giacenza=2, descrizione="Esterno telaio")
    interno = crea_parte(sessione, "INT-001", giacenza=50, descrizione="Interno telaio")
    telaio = crea_assemblaggio(
        sessione,
        "TEL-001",
        componenti=[(basamento, 1), (esterno, 1), (interno, 2)],
        descrizione="Telaio completo",
    )
    sessione.commit()
    return telaio


# --- pagine di sola lettura --------------------------------------------------


def test_home_e_la_dashboard(client):
    """La home non e' piu' un rinvio: e' la dashboard con le azioni rapide."""
    risposta = client.get("/")
    assert risposta.status_code == 200
    assert "Scarico" in risposta.text
    assert "Carico" in risposta.text
    assert "Montaggio" in risposta.text


def test_lista_oggetti_vuota(client):
    risposta = client.get("/oggetti")
    assert risposta.status_code == 200
    assert "Nessun articolo trovato" in risposta.text


def test_lista_mostra_gli_articoli_e_la_disponibilita(client):
    _popola(client.sessione)
    risposta = client.get("/oggetti")
    assert risposta.status_code == 200
    assert "TEL-001" in risposta.text
    assert "Telaio completo" in risposta.text
    # 2 esterni per 1 telaio = 2 telai disponibili, non 10 basamenti
    assert "2 disponibili" in risposta.text


def test_ricerca_per_descrizione(client):
    _popola(client.sessione)
    risposta = client.get("/oggetti", params={"testo": "basamento"})
    assert "BAS-001" in risposta.text
    assert "TEL-001" not in risposta.text


def test_ricerca_per_codice_a_barre(client):
    sessione = client.sessione
    vite = crea_parte(sessione, "VIT-900", giacenza=5, barcode="8001234567890")
    sessione.commit()
    risposta = client.get("/oggetti", params={"testo": "8001234567890"})
    assert "VIT-900" in risposta.text
    assert vite.codice in risposta.text


def test_filtro_per_tipo(client):
    _popola(client.sessione)
    solo_ricambi = client.get("/oggetti", params={"tipo": "PARTE"})
    assert "BAS-001" in solo_ricambi.text
    assert "TEL-001" not in solo_ricambi.text

    solo_assemblaggi = client.get("/oggetti", params={"tipo": "ASSEMBLAGGIO"})
    assert "TEL-001" in solo_assemblaggi.text
    assert "BAS-001" not in solo_assemblaggi.text


# --- dettaglio --------------------------------------------------------------


def test_dettaglio_mostra_il_componente_limitante(client):
    telaio = _popola(client.sessione)
    risposta = client.get(f"/oggetti/{telaio.id}")
    assert risposta.status_code == 200
    assert "Telaio completo" in risposta.text
    assert "2 pezzi" in risposta.text
    assert "EST-001" in risposta.text  # il componente limitante viene segnalato


def test_dettaglio_oggetto_inesistente(client):
    assert client.get("/oggetti/9999").status_code == 404


# --- creazione --------------------------------------------------------------


def test_pulsante_nuovo_ricambio_apre_il_form(client):
    """Il pulsante della lista deve arrivare al form, non a un errore 422.

    "/oggetti/nuovo" e' una rotta statica: se viene dichiarata dopo
    "/oggetti/{oggetto_id}" FastAPI la cattura e risponde 422.
    """
    risposta = client.get("/oggetti/nuovo", params={"tipo": "PARTE"})
    assert risposta.status_code == 200
    assert "Nuovo articolo" in risposta.text
    assert 'value="PARTE" selected' in risposta.text


def test_pulsante_nuovo_assemblaggio_apre_il_form_precompilato(client):
    risposta = client.get("/oggetti/nuovo", params={"tipo": "ASSEMBLAGGIO"})
    assert risposta.status_code == 200
    assert "Nuovo articolo" in risposta.text
    assert 'value="ASSEMBLAGGIO" selected' in risposta.text
    assert "Assemblaggio reale" in risposta.text


def test_crea_ricambio_e_vedi_la_sua_pagina(client):
    risposta = client.post(
        "/oggetti",
        data={"codice": "VIT-001", "descrizione": "Vite M8x30", "tipo": "PARTE", "barcode": "111"},
        follow_redirects=False,
    )
    assert risposta.status_code == 303
    assert risposta.headers["location"].startswith("/oggetti/")

    dettaglio = client.get(risposta.headers["location"])
    assert "Vite M8x30" in dettaglio.text


def test_crea_assemblaggio_va_direttamente_alla_distinta(client):
    risposta = client.post(
        "/oggetti",
        data={"codice": "GRP-001", "descrizione": "Gruppo pompa", "tipo": "ASSEMBLAGGIO"},
        follow_redirects=False,
    )
    assert risposta.status_code == 303
    assert "distinta" in risposta.headers["location"]


def test_codice_duplicato_viene_rifiutato(client):
    client.post("/oggetti", data={"codice": "DUP-1", "descrizione": "Primo", "tipo": "PARTE"})
    risposta = client.post(
        "/oggetti", data={"codice": "DUP-1", "descrizione": "Secondo", "tipo": "PARTE"}
    )
    assert risposta.status_code == 400
    assert "Esiste già un articolo con questo codice" in risposta.text


def test_barcode_duplicato_viene_rifiutato(client):
    client.post(
        "/oggetti",
        data={"codice": "A-1", "descrizione": "Primo", "tipo": "PARTE", "barcode": "555"},
    )
    risposta = client.post(
        "/oggetti",
        data={"codice": "A-2", "descrizione": "Secondo", "tipo": "PARTE", "barcode": "555"},
    )
    assert risposta.status_code == 400
    assert "già assegnato" in risposta.text


def test_descrizione_obbligatoria(client):
    risposta = client.post("/oggetti", data={"codice": "X-1", "descrizione": "", "tipo": "PARTE"})
    assert risposta.status_code == 400
    assert "descrizione è obbligatoria" in risposta.text


def test_tipo_non_modificabile(client):
    creato = client.post(
        "/oggetti", data={"codice": "T-1", "descrizione": "Telaio", "tipo": "ASSEMBLAGGIO"},
        follow_redirects=False,
    )
    oggetto_id = creato.headers["location"].split("/")[2]
    risposta = client.post(
        f"/oggetti/{oggetto_id}",
        data={"codice": "T-1", "descrizione": "Telaio", "tipo": "PARTE"},
    )
    assert risposta.status_code == 400
    assert "non è modificabile" in risposta.text


# --- editor distinte --------------------------------------------------------


def test_aggiungere_componente_alla_distinta(client):
    sessione = client.sessione
    vite = crea_parte(sessione, "VIT-010", giacenza=100)
    sessione.commit()
    telaio = crea_assemblaggio(sessione, "TEL-010", componenti=[], descrizione="Telaio")
    sessione.commit()

    risposta = client.post(
        f"/oggetti/{telaio.id}/distinta/aggiungi",
        data={"figlio_id": str(vite.id), "quantita": "4"},
    )
    assert risposta.status_code == 200
    assert "VIT-010" in risposta.text
    assert 'value="4"' in risposta.text


def test_aggiungere_due_volte_somma_le_quantita(client):
    sessione = client.sessione
    vite = crea_parte(sessione, "VIT-011", giacenza=100)
    telaio = crea_assemblaggio(sessione, "TEL-011", componenti=[])
    sessione.commit()

    url = f"/oggetti/{telaio.id}/distinta/aggiungi"
    client.post(url, data={"figlio_id": str(vite.id), "quantita": "2"})
    client.post(url, data={"figlio_id": str(vite.id), "quantita": "3"})

    righe = client.get(f"/oggetti/{telaio.id}/righe-distinta").text
    # una sola riga, con la quantità sommata
    assert 'value="5"' in righe
    assert righe.count("btn-bottone-pericolo") == 1  # una sola riga di componente
    assert "VIT-011" in righe


def test_aggiungere_se_stesso_e_bloccato(client):
    sessione = client.sessione
    telaio = crea_assemblaggio(sessione, "TEL-012", componenti=[])
    sessione.commit()

    risposta = client.post(
        f"/oggetti/{telaio.id}/distinta/aggiungi",
        data={"figlio_id": str(telaio.id), "quantita": "1"},
    )
    assert risposta.status_code == 200
    assert "creerebbe un ciclo" in risposta.text


def test_ciclo_indiretto_e_bloccato_e_spiegato(client):
    """Il caso-complesso: Gruppo dentro Telaio, provare a mettere Telaio in Gruppo."""
    sessione = client.sessione
    vite = crea_parte(sessione, "VIT-013", giacenza=10)
    gruppo = crea_assemblaggio(sessione, "GRP-013", componenti=[(vite, 2)])
    telaio = crea_assemblaggio(sessione, "TEL-013", componenti=[(gruppo, 1)])
    sessione.commit()

    # dal Gruppo si tenta di aggiungere il Telaio
    risposta = client.post(
        f"/oggetti/{gruppo.id}/distinta/aggiungi",
        data={"figlio_id": str(telaio.id), "quantita": "1"},
    )
    assert "creerebbe un ciclo" in risposta.text
    # il percorso mostrato parte da ciò che si sta per aggiungere (TEL) e
    # arriva all'assemblaggio in cui lo si vuole mettere (GRP): così si legge
    # subito che chiuderebbe il cerchio.
    assert "TEL-013 -&gt; GRP-013" in risposta.text


def test_rimozione_componente(client):
    sessione = client.sessione
    vite = crea_parte(sessione, "VIT-014", giacenza=10)
    telaio = crea_assemblaggio(sessione, "TEL-014", componenti=[(vite, 1)])
    sessione.commit()

    from app.modelli import Componente

    componente_id = sessione.query(Componente).filter_by(padre_id=telaio.id).one().id

    risposta = client.post(f"/oggetti/{telaio.id}/distinta/rimuovi/{componente_id}")
    assert "Nessun componente" in risposta.text


def test_cambio_quantita_componente(client):
    sessione = client.sessione
    vite = crea_parte(sessione, "VIT-015", giacenza=10)
    telaio = crea_assemblaggio(sessione, "TEL-015", componenti=[(vite, 1)])
    sessione.commit()

    from app.modelli import Componente

    componente_id = sessione.query(Componente).filter_by(padre_id=telaio.id).one().id

    risposta = client.post(
        f"/oggetti/{telaio.id}/distinta/quantità/{componente_id}", data={"quantita": "8"}
    )
    assert 'value="8"' in risposta.text


def test_ricerca_componenti_esclude_se_stesso_e_antennati(client):
    sessione = client.sessione
    crea_parte(sessione, "VIT-016", giacenza=10)
    gruppo = crea_assemblaggio(sessione, "GRP-016", componenti=[(crea_parte(sessione, "VIT-016B", giacenza=10), 2)])
    telaio = crea_assemblaggio(sessione, "TEL-016", componenti=[(gruppo, 1)])
    sessione.commit()

    risposta = client.get(f"/oggetti/{telaio.id}/distinta/cerca", params={"q": "016"})
    assert "VIT-016B" in risposta.text  # il ricambio è un candidato valido
    assert "TEL-016" not in risposta.text  # se stesso: escluso

    # dal Gruppo il Telaio comparirebbe fra i candidati, ma è marcato come ciclo
    risposta_gruppo = client.get(f"/oggetti/{gruppo.id}/distinta/cerca", params={"q": "016"})
    assert "TEL-016" in risposta_gruppo.text
    assert "creerebbe un ciclo" in risposta_gruppo.text
    assert "GRP-016" not in risposta_gruppo.text  # se stesso: escluso


def test_ricerca_componenti_mostra_pulsante_aggiungi(client):
    """issue #1: il pulsante Aggiungi spariva dalla pagina, non dal server.

    Il form dei risultati portava hx-swap-oob="none": con htmx 2.0.4 un
    elemento che ha hx-swap-oob viene estratto dal frammento di risposta e
    scambiato fuori banda. Con valore "none" e senza un bersaglio con
    quell'id, htmx toglie il form dal DOM senza inserirlo da nessuna parte:
    il server restituiva il pulsante ma la pagina non lo mostrava mai.

    La regola del template e' quindi: nessun hx-swap-oob sugli elementi che
    sono parte normale dello scambio, e il pulsante Aggiungi deve stare
    nella risposta della ricerca.
    """
    sessione = client.sessione
    vite = crea_parte(sessione, "VIT-016C", giacenza=10)
    telaio = crea_assemblaggio(sessione, "TEL-016C", componenti=[])
    sessione.commit()

    risposta = client.get(f"/oggetti/{telaio.id}/distinta/cerca", params={"q": "016C"})
    assert risposta.status_code == 200
    assert "VIT-016C" in risposta.text
    assert "Aggiungi</button>" in risposta.text  # il pulsante esiste nella risposta
    assert "hx-swap-oob" not in risposta.text  # e non viene sottratto dallo scambio


def test_pulsante_aggiungi_anche_per_assemblaggio_fantasma(client):
    """Il fantasma vuoto è esattamente il caso dell'issue: distinta vuota,
    si cerca un ricambio e serve il pulsante per aggiungerlo."""
    sessione = client.sessione
    vite = crea_parte(sessione, "VIT-016D", giacenza=10)
    fantasma = crea_assemblaggio(sessione, "FAN-016D", componenti=[], stoccato=False)
    sessione.commit()

    risposta = client.get(f"/oggetti/{fantasma.id}/distinta/cerca", params={"q": "016D"})
    assert "FAN-016D" not in risposta.text  # se stesso: escluso
    assert "Aggiungi</button>" in risposta.text
    assert "hx-swap-oob" not in risposta.text


# --- stampa -----------------------------------------------------------------


def test_stampa_distinta_espande_i_sotto_assemblaggi(client):
    telaio = _popola(client.sessione)
    risposta = client.get(f"/oggetti/{telaio.id}/distinta/stampa")
    assert risposta.status_code == 200
    assert "Foglio di prelievo" in risposta.text
    assert "BAS-001" in risposta.text
    assert "INT-001" in risposta.text


def test_stampa_distinta_di_assemblaggio_reale(client):
    sessione = client.sessione
    vite = crea_parte(sessione, "VIT-017", giacenza=10)
    telaio = crea_assemblaggio(
        sessione, "TEL-017", componenti=[(vite, 8)], stoccato=True, giacenza=3
    )
    sessione.commit()

    risposta = client.get(f"/oggetti/{telaio.id}/distinta/stampa")
    assert "assemblaggio già pronto" in risposta.text
    assert "montaggio" in risposta.text.lower()


# --- eliminazione -----------------------------------------------------------


def test_elimina_articolo_libero(client):
    sessione = client.sessione
    vite = crea_parte(sessione, "VIT-018", giacenza=0)
    sessione.commit()

    risposta = client.post(f"/oggetti/{vite.id}/elimina", follow_redirects=False)
    assert risposta.status_code == 303
    assert client.get(f"/oggetti/{vite.id}").status_code == 404


def test_non_si_elimina_un_articolo_con_giacenza(client):
    sessione = client.sessione
    vite = crea_parte(sessione, "VIT-019", giacenza=7)
    sessione.commit()

    risposta = client.post(f"/oggetti/{vite.id}/elimina")
    assert risposta.status_code == 400
    assert "ha giacenza" in risposta.text


def test_non_si_elimina_un_articolo_usato_in_una_distinta(client):
    sessione = client.sessione
    vite = crea_parte(sessione, "VIT-020", giacenza=0)
    crea_assemblaggio(sessione, "TEL-020", componenti=[(vite, 1)])
    sessione.commit()

    risposta = client.post(f"/oggetti/{vite.id}/elimina")
    assert risposta.status_code == 400
    assert "distinta base" in risposta.text