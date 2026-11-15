"""Test del motore delle distinte: il pezzo di logica che tutto il resto usa."""

from __future__ import annotations

from app.servizi.distinte import (
    CicloInDistinta,
    contiene,
    disponibilita,
    esplodi,
    percorso_fino_a,
)
from tests.fabriche import crea_assemblaggio, crea_parte


def test_esplodi_scala_i_singoli_componenti(sessione):
    """Il caso d'uso reale: scaricare 1 telaio tocca 4 pezzi diversi."""
    basamento = crea_parte(sessione, "BAS-001", giacenza=10)
    esterno = crea_parte(sessione, "EST-001", giacenza=10)
    interno = crea_parte(sessione, "INT-001", giacenza=20)

    telaio = crea_assemblaggio(
        sessione,
        "TEL-001",
        componenti=[(basamento, 1), (esterno, 1), (interno, 2)],
    )

    assert esplodi(sessione, telaio, 1) == {
        basamento.id: 1,
        esterno.id: 1,
        interno.id: 2,
    }
    assert esplodi(sessione, telaio, 3) == {
        basamento.id: 3,
        esterno.id: 3,
        interno.id: 6,
    }


def test_assemblaggio_reale_e_foglia(sessione):
    """Un assemblaggio reale non si esplode: in magazzino c'e' l'unita' finita."""
    vite = crea_parte(sessione, "VIT-001", giacenza=100)
    telaio = crea_assemblaggio(
        sessione, "TEL-002", componenti=[(vite, 8)], stoccato=True, giacenza=5
    )

    assert esplodi(sessione, telaio, 1) == {telaio.id: 1}
    assert disponibilita(sessione, telaio).quantita == 5


def test_disponibilita_limitante_su_componente_che_scarseggia(sessione):
    basamento = crea_parte(sessione, "BAS-002", giacenza=10)
    esterno = crea_parte(sessione, "EST-002", giacenza=2)
    interno = crea_parte(sessione, "INT-002", giacenza=50)

    telaio = crea_assemblaggio(
        sessione,
        "TEL-003",
        componenti=[(basamento, 1), (esterno, 1), (interno, 2)],
    )

    disp = disponibilita(sessione, telaio)

    # 2 esterni / 1 per telaio = 2 telai, nonostante 10 basamenti e 25 interni.
    assert disp.quantita == 2
    assert disp.limitante is not None and disp.limitante.codice == "EST-002"
    assert disp.sufficiente_per_uno


def test_disponibilita_zero_quando_manca_un_pezzo(sessione):
    basamento = crea_parte(sessione, "BAS-003", giacenza=10)
    esterno = crea_parte(sessione, "EST-003", giacenza=0)

    telaio = crea_assemblaggio(
        sessione, "TEL-004", componenti=[(basamento, 1), (esterno, 1)]
    )

    disp = disponibilita(sessione, telaio)
    assert disp.quantita == 0
    assert disp.limitante is not None and disp.limitante.codice == "EST-003"
    assert not disp.sufficiente_per_uno


def test_composizione_annidata_tra_assemblaggi(sessione):
    """Un sotto assemblaggio dentro un altro: il motore deve scendere di livello."""
    bullone = crea_parte(sessione, "BUL-001", giacenza=40)
    piastra = crea_parte(sessione, "PIA-001", giacenza=10)

    gruppo = crea_assemblaggio(sessione, "GRP-001", componenti=[(bullone, 4), (piastra, 1)])
    telaio = crea_assemblaggio(sessione, "TEL-005", componenti=[(gruppo, 2)])

    # 2 gruppi per telaio = 8 bulloni + 2 piastre.
    assert esplodi(sessione, telaio, 1) == {bullone.id: 8, piastra.id: 2}

    # 40 bulloni / 8 = 5 telai; 10 piastre / 2 = 5 telai. Il limite è 5.
    assert disponibilita(sessione, telaio).quantita == 5


def test_disponibilita_rispetta_la_quantita_per_occorrenza(sessione):
    """3 interni per telaio e 10 interni a stock: 3 telai, non 10."""
    interno = crea_parte(sessione, "INT-005", giacenza=10)
    telaio = crea_assemblaggio(sessione, "TEL-006", componenti=[(interno, 3)])

    assert disponibilita(sessione, telaio).quantita == 3


def test_assemblaggio_fantasma_vuoto_non_disponibile(sessione):
    telaio = crea_assemblaggio(sessione, "TEL-007", componenti=[])
    disp = disponibilita(sessione, telaio)
    assert disp.quantita == 0
    assert disp.limitante is None


def test_ricambio_semplice_usa_la_giacenza(sessione):
    vite = crea_parte(sessione, "VIT-010", giacenza=42)
    assert disponibilita(sessione, vite).quantita == 42


def test_quantita_zero_o_negativa_non_esplode(sessione):
    basamento = crea_parte(sessione, "BAS-010", giacenza=10)
    telaio = crea_assemblaggio(sessione, "TEL-010", componenti=[(basamento, 1)])

    assert esplodi(sessione, telaio, 0) == {}
    assert esplodi(sessione, telaio, -3) == {}


# --- controllo dei cicli ----------------------------------------------------


def test_contains_rileva_se_stesso(sessione):
    telaio = crea_assemblaggio(sessione, "TEL-C1", componenti=[])
    assert contiene(sessione, telaio.id, telaio.id)


def test_contains_rileva_ciclo_indiretto(sessione):
    """Gruppo dentro Telaio: inserire il Telaio dentro il Gruppo deve essere vietato."""
    from app.modelli import Componente

    gruppo = crea_assemblaggio(sessione, "GRP-C2", componenti=[])
    telaio = crea_assemblaggio(sessione, "TEL-C2", componenti=[(gruppo, 1)])
    sessione.add(
        Componente(padre_id=gruppo.id, figlio_id=telaio.id, quantita=1)
    )
    sessione.flush()

    # il ciclo si rileva in entrambe le direzioni: i due oggetti sono già
    # collegati da un ciclo
    assert contiene(sessione, telaio.id, gruppo.id)
    assert contiene(sessione, gruppo.id, telaio.id)


def test_contains_true_solo_per_gli_antecedenti(sessione):
    """Semantica: contiene(radice, bersaglio) = bersaglio sta sotto radice.

    Nell'editor la domanda utile è "il padre sta sotto il figlio?": è la
    condizione che renderebbe ciclica una nuova riga.
    """
    vite = crea_parte(sessione, "VIT-C3", giacenza=1)
    gruppo = crea_assemblaggio(sessione, "GRP-C3", componenti=[(vite, 2)])
    telaio = crea_assemblaggio(sessione, "TEL-C3", componenti=[(gruppo, 1)])

    # il telaio è antenato del gruppo e della vite: contains(telaio, gruppo) è True,
    # ed è esattamente la domanda che l'editor fa quando si prova ad
    # aggiungere il Gruppo dentro il Telaio ("il padre sta sotto il figlio?")
    assert contiene(sessione, telaio.id, gruppo.id)
    assert contiene(sessione, telaio.id, vite.id)
    # nel verso opposto non c'e' relazione: GRP è sopra VITE, non il contrario
    assert not contiene(sessione, gruppo.id, telaio.id)
    assert not contiene(sessione, vite.id, gruppo.id)
    assert not contiene(sessione, vite.id, telaio.id)


def test_contains_ammette_un_componente_gia_presente(sessione):
    """Ripetere un componente già nella distinta non è un ciclo.

    E' il caso in cui si vuole sommare la quantità: deve passare.
    """
    vite = crea_parte(sessione, "VIT-C3B", giacenza=1)
    telaio = crea_assemblaggio(sessione, "TEL-C3B", componenti=[(vite, 2)])

    # chiediamo se il padre (telaio) sta sotto il figlio (vite): no
    assert not contiene(sessione, vite.id, telaio.id)


def test_percorso_fino_a_riporta_la_catena(sessione):
    vite = crea_parte(sessione, "VIT-C4", giacenza=1)
    gruppo = crea_assemblaggio(sessione, "GRP-C4", componenti=[(vite, 2)])
    telaio = crea_assemblaggio(sessione, "TEL-C4", componenti=[(gruppo, 1)])

    catena = percorso_fino_a(sessione, telaio.id, vite.id)
    assert catena is not None
    assert [o.codice for o in catena] == ["TEL-C4", "GRP-C4", "VIT-C4"]

    assert percorso_fino_a(sessione, vite.id, telaio.id) is None


def test_esplodi_rileva_ciclo_e_non_ricorsa_all_infinito(sessione):
    """Difensivo: se un ciclo finisce comunque nel database, deve esplodere
    in un errore leggibile, non in un crash."""
    from app.modelli import Componente

    a = crea_assemblaggio(sessione, "GRP-X1", componenti=[])
    b = crea_assemblaggio(sessione, "GRP-X2", componenti=[(a, 1)])
    sessione.add(Componente(padre_id=a.id, figlio_id=b.id, quantita=1))
    sessione.flush()
    sessione.refresh(a)
    sessione.expire_all()

    try:
        esplodi(sessione, sessione.get(type(a), a.id), 1)
    except CicloInDistinta:
        pass
    else:  # pragma: no cover - segnala una regressione
        raise AssertionError("Il ciclo avrebbe dovuto essere rilevato")