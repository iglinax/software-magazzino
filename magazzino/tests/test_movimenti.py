"""Test dei movimenti di magazzino.

Qui si decide se il magazzino e' affidabile. I casi coprono le situazioni
vere: scaricare un assemblaggio fantasma, montare uno reale, bloccare un
carico che eccede la giacenza, annullare un documento sbagliato.
"""

from __future__ import annotations

import pytest

from app.modelli import Movimento, MovimentoRiga, TipoMovimento
from app.servizi import movimenti as mv
from tests.fabriche import crea_assemblaggio, crea_parte


@pytest.fixture()
def magazzino(sessione):
    """Il caso della riunione: telaio = basamento + esterno + 2 interni."""
    dati = {}
    dati["basamento"] = crea_parte(sessione, "BAS", giacenza=10)
    dati["esterno"] = crea_parte(sessione, "EST", giacenza=10)
    dati["interno"] = crea_parte(sessione, "INT", giacenza=20)
    dati["vite"] = crea_parte(sessione, "VIT", giacenza=100)
    sessione.flush()

    dati["telaio"] = crea_assemblaggio(
        sessione,
        "TEL",
        componenti=[
            (dati["basamento"], 1),
            (dati["esterno"], 1),
            (dati["interno"], 2),
        ],
    )
    # gruppo reale: si compra pronto, non si monta qui
    dati["gruppo"] = crea_assemblaggio(
        sessione, "GRP", componenti=[(dati["vite"], 4)], stoccato=True, giacenza=5
    )
    sessione.flush()
    return dati


def q(sessione, oggetto):
    return sessione.get(type(oggetto), oggetto.id).giacenza


# --- carico -----------------------------------------------------------------


def test_carico_aggiunge_la_giacenza(sessione, magazzino):
    mv.esegui(
        sessione, TipoMovimento.CARICO, [mv.RigaRichiesta(magazzino["vite"].id, 20)]
    )
    sessione.flush()
    assert q(sessione, magazzino["vite"]) == 120


def test_carico_di_assemblaggio_fantasma_e_rifiutato(sessione, magazzino):
    """Un fantasma non ha giacenza propria: caricarlo non avrebbe senso."""
    with pytest.raises(mv.ErroreMovimento) as errore:
        mv.esegui(
            sessione, TipoMovimento.CARICO, [mv.RigaRichiesta(magazzino["telaio"].id, 1)]
        )
    assert "fantasma" in str(errore.value)


def test_carico_rifiuta_quantita_non_positive(sessione, magazzino):
    with pytest.raises(mv.ErroreMovimento):
        mv.esegui(
            sessione, TipoMovimento.CARICO, [mv.RigaRichiesta(magazzino["vite"].id, 0)]
        )


def test_stesso_articolo_due_volte_e_rifiutato(sessione, magazzino):
    with pytest.raises(mv.ErroreMovimento) as errore:
        mv.esegui(
            sessione,
            TipoMovimento.CARICO,
            [
                mv.RigaRichiesta(magazzino["vite"].id, 1),
                mv.RigaRichiesta(magazzino["vite"].id, 2),
            ],
        )
    assert "compare due volte" in str(errore.value)


# --- scarico di ricambio semplice --------------------------------------------


def test_scarico_semplice_scala_la_giacenza(sessione, magazzino):
    mv.esegui(
        sessione, TipoMovimento.SCARICO, [mv.RigaRichiesta(magazzino["vite"].id, 30)]
    )
    sessione.flush()
    assert q(sessione, magazzino["vite"]) == 70


def test_scarico_di_assemblaggio_fantasma_esplode(sessione, magazzino):
    """Il caso centrale: 1 telaio scala 1 basamento, 1 esterno, 2 interni."""
    mv.esegui(
        sessione, TipoMovimento.SCARICO, [mv.RigaRichiesta(magazzino["telaio"].id, 1)]
    )
    sessione.flush()

    assert q(sessione, magazzino["basamento"]) == 9
    assert q(sessione, magazzino["esterno"]) == 9
    assert q(sessione, magazzino["interno"]) == 18
    # il telaio fantasma non ha giacenza propria: resta a zero
    assert q(sessione, magazzino["telaio"]) == 0


def test_scarico_di_telaio_non_tocca_le_giacenze_dell_assemblaggio(sessione, magazzino):
    mv.esegui(
        sessione, TipoMovimento.SCARICO, [mv.RigaRichiesta(magazzino["telaio"].id, 2)]
    )
    sessione.flush()
    assert q(sessione, magazzino["telaio"]) == 0
    assert q(sessione, magazzino["interno"]) == 16  # 20 - 2*2


def test_scarico_di_assemblaggio_reale_scala_solo_se_stesso(sessione, magazzino):
    """Regola decisa: il gruppo e' un pezzo unito, le viti dentro restano."""
    mv.esegui(
        sessione, TipoMovimento.SCARICO, [mv.RigaRichiesta(magazzino["gruppo"].id, 2)]
    )
    sessione.flush()
    assert q(sessione, magazzino["gruppo"]) == 3
    assert q(sessione, magazzino["vite"]) == 100  # intatte


# --- blocco e forzatura -----------------------------------------------------


def test_scarico_superiore_alla_giacenza_e_bloccato(sessione, magazzino):
    with pytest.raises(mv.GiacenzaNegativa) as errore:
        mv.esegui(
            sessione,
            TipoMovimento.SCARICO,
            [mv.RigaRichiesta(magazzino["esterno"].id, 50)],
        )
    assert len(errore.value.problemi) == 1
    assert errore.value.problemi[0].mancante == 40
    # niente e' stato scritto
    sessione.flush()
    assert q(sessione, magazzino["esterno"]) == 10


def test_forzatura_scrive_e_segna_il_movimento(sessione, magazzino):
    risultato = mv.esegui(
        sessione,
        TipoMovimento.SCARICO,
        [mv.RigaRichiesta(magazzino["esterno"].id, 50)],
        forzato=True,
    )
    sessione.flush()

    assert risultato.forzato is True
    assert q(sessione, magazzino["esterno"]) == -40

    movimento = sessione.get(Movimento, risultato.movimento_id)
    assert movimento.forzato is True, "il movimento forzato deve restare marcato"


def test_blocco_di_un_fantasma_indica_il_componente_che_manca(sessione, magazzino):
    """Il blocco deve dire quale PEZZO manca, non quale assemblaggio.

    E' il messaggio che il magazziniere legge: se dice "manca TEL2" non sa
    che cosa cercare.
    """
    scarso = crea_parte(sessione, "SCARSO", giacenza=0)
    telaio2 = crea_assemblaggio(sessione, "TEL2", componenti=[(scarso, 1)])
    sessione.flush()

    with pytest.raises(mv.GiacenzaNegativa) as errore:
        mv.esegui(
            sessione, TipoMovimento.SCARICO, [mv.RigaRichiesta(telaio2.id, 1)]
        )

    assert [p.oggetto_id for p in errore.value.problemi] == [scarso.id]
    assert "SCARSO" in str(errore.value)
    assert "TEL2" not in str(errore.value).split("Operazione bloccata")[1].split(".")[-1]


def test_blocco_riporta_tutti_i_pezzi_insufficienti(sessione, magazzino):
    """Se mancano due pezzi diversi, l'operatore deve vederli entrambi."""
    scarso_a = crea_parte(sessione, "SCARSO-A", giacenza=0)
    scarso_b = crea_parte(sessione, "SCARSO-B", giacenza=1)
    crea_assemblaggio(
        sessione, "TEL3", componenti=[(scarso_a, 2), (scarso_b, 2)]
    )
    sessione.flush()
    telaio3 = sessione.query(type(magazzino["vite"])).filter_by(codice="TEL3").one()

    with pytest.raises(mv.GiacenzaNegativa) as errore:
        mv.esegui(
            sessione, TipoMovimento.SCARICO, [mv.RigaRichiesta(telaio3.id, 1)]
        )

    codici = {p.oggetto_id for p in errore.value.problemi}
    assert codici == {scarso_a.id, scarso_b.id}
    # SCARSO-B ne manca uno solo
    problema_b = next(p for p in errore.value.problemi if p.oggetto_id == scarso_b.id)
    assert problema_b.mancante == 1


def test_carico_anche_su_articolo_negativo_riporta_positivo(sessione, magazzino):
    """Un rientro deve poter risistemare una giacenza negativa."""
    mv.esegui(
        sessione,
        TipoMovimento.SCARICO,
        [mv.RigaRichiesta(magazzino["esterno"].id, 50)],
        forzato=True,
    )
    mv.esegui(
        sessione, TipoMovimento.CARICO, [mv.RigaRichiesta(magazzino["esterno"].id, 45)]
    )
    sessione.flush()
    assert q(sessione, magazzino["esterno"]) == 5


# --- montaggio --------------------------------------------------------------


def test_montaggio_scala_i_pezzi_e_carica_l_assemblaggio(sessione, magazzino):
    mv.esegui(
        sessione, TipoMovimento.MONTAGGIO, [mv.RigaRichiesta(magazzino["gruppo"].id, 3)]
    )
    sessione.flush()

    assert q(sessione, magazzino["vite"]) == 100 - 12
    assert q(sessione, magazzino["gruppo"]) == 5 + 3


def test_montaggio_scende_attraverso_i_fantasmi(sessione, magazzino):
    """Un gruppo reale fatto di telai fantasma consuma i pezzi, non i telai."""
    telaio = magazzino["telaio"]
    supergruppo = crea_assemblaggio(
        sessione, "SUP", componenti=[(telaio, 2)], stoccato=True, giacenza=1
    )
    sessione.flush()

    mv.esegui(
        sessione, TipoMovimento.MONTAGGIO, [mv.RigaRichiesta(supergruppo.id, 1)]
    )
    sessione.flush()

    # 2 telai = 2 basamenti, 2 esterni, 4 interni
    assert q(sessione, magazzino["basamento"]) == 8
    assert q(sessione, magazzino["esterno"]) == 8
    assert q(sessione, magazzino["interno"]) == 16
    assert q(sessione, telaio) == 0  # il telaio non esiste come pezzo
    assert q(sessione, supergruppo) == 2


def test_montaggio_di_fantasma_e_rifiutato(sessione, magazzino):
    with pytest.raises(mv.ErroreMovimento) as errore:
        mv.esegui(
            sessione,
            TipoMovimento.MONTAGGIO,
            [mv.RigaRichiesta(magazzino["telaio"].id, 1)],
        )
    assert "fantasma" in str(errore.value)


def test_montaggio_bloccato_se_i_pezzi_non_bastano(sessione, magazzino):
    crea_assemblaggio(sessione, "PICCOLO", componenti=[(crea_parte(sessione, "PZ", giacenza=1), 5)], stoccato=True)
    sessione.flush()
    piccolo = sessione.query(type(magazzino["vite"])).filter_by(codice="PICCOLO").one()

    with pytest.raises(mv.GiacenzaNegativa):
        mv.esegui(sessione, TipoMovimento.MONTAGGIO, [mv.RigaRichiesta(piccolo.id, 1)])


# --- il registro ------------------------------------------------------------


def test_scarico_di_fantasma_registra_richiesta_e_effetti(sessione, magazzino):
    """Devono restare entrambi: cosa si chiede e cosa succede."""
    risultato = mv.esegui(
        sessione, TipoMovimento.SCARICO, [mv.RigaRichiesta(magazzino["telaio"].id, 1)]
    )
    sessione.flush()

    righe = (
        sessione.query(MovimentoRiga)
        .filter_by(movimento_id=risultato.movimento_id)
        .all()
    )
    richieste = [r for r in righe if r.riga_padre_id is None]
    effetti = [r for r in righe if r.esplosione]

    assert len(richieste) == 1
    assert richieste[0].oggetto_id == magazzino["telaio"].id
    assert richieste[0].quantita == -1

    assert len(effetti) == 3
    assert sum(r.quantita for r in effetti) == -4


def test_somma_delle_righe_di_effetto_ricostruisce_la_giacenza(sessione, magazzino):
    """La verifica piu' importante del modulo.

    Se il totale delle righe di effetto non torna con la giacenza
    materializzata, il registro e la giacenza dicono cose diverse e il primo
    errore di conteggio non si vede piu'.

    Lo stock iniziale dei pezzi entra da un movimento di carico, non
    scrivendo il campo: cosi' il registro e' completo e il confronto ha
    davvero senso.
    """
    quantita_iniziale = {
        "basamento": 10,
        "esterno": 10,
        "interno": 20,
        "vite": 100,
        "gruppo": 5,
    }
    for chiave, quantita in quantita_iniziale.items():
        magazzino[chiave].giacenza = 0
        sessione.flush()
        if quantita:
            mv.esegui(
                sessione,
                TipoMovimento.CARICO,
                [mv.RigaRichiesta(magazzino[chiave].id, quantita)],
            )
    sessione.flush()

    mv.esegui(
        sessione, TipoMovimento.CARICO, [mv.RigaRichiesta(magazzino["vite"].id, 50)]
    )
    mv.esegui(
        sessione, TipoMovimento.SCARICO, [mv.RigaRichiesta(magazzino["telaio"].id, 3)]
    )
    mv.esegui(
        sessione, TipoMovimento.MONTAGGIO, [mv.RigaRichiesta(magazzino["gruppo"].id, 2)]
    )
    sessione.flush()

    ricalcolate = mv.ricalcola_giacenze(sessione)

    for chiave in ("basamento", "esterno", "interno", "vite", "gruppo"):
        assert ricalcolate[magazzino[chiave].id] == q(sessione, magazzino[chiave]), (
            f"la giacenza di {chiave} non torna fra registro e valore materializzato"
        )


def test_ricalcola_giacenze_ripara_un_valore_sbagliato(sessione, magazzino):
    """Lo stock iniziale entra SEMPRE da un movimento, mai scrivendolo a mano.

    Il ricalcolo ricostruisce le giacenze unicamente dal registro: se uno
    stock iniziale fosse inserito direttamente sul campo, qui andrebbe perso.
    E' il motivo per cui l'importazione dei dati iniziali dovrà generare un
    movimento di carico e non aggiornare il campo giacenza.
    """
    # lo stock iniziale entra dal registro, come in produzione.
    # Il valore impostato dalla factory non e' nel registro: si azzera per
    # partire da una situazione in cui registro e giacenza coincidono.
    magazzino["vite"].giacenza = 0
    sessione.flush()

    mv.esegui(
        sessione, TipoMovimento.CARICO, [mv.RigaRichiesta(magazzino["vite"].id, 100)]
    )
    mv.esegui(
        sessione, TipoMovimento.CARICO, [mv.RigaRichiesta(magazzino["vite"].id, 7)]
    )
    sessione.flush()
    assert q(sessione, magazzino["vite"]) == 107

    # manomissione: qualcuno tocca il database a mano
    magazzino["vite"].giacenza = 999
    sessione.flush()

    mv.ricalcola_giacenze(sessione)
    assert q(sessione, magazzino["vite"]) == 107


# --- storno -----------------------------------------------------------------


def test_storno_di_uno_scarico_riporta_indietro(sessione, magazzino):
    risultato = mv.esegui(
        sessione, TipoMovimento.SCARICO, [mv.RigaRichiesta(magazzino["vite"].id, 30)]
    )
    sessione.flush()
    assert q(sessione, magazzino["vite"]) == 70

    storno = mv.storna(sessione, risultato.movimento_id)
    sessione.flush()

    assert q(sessione, magazzino["vite"]) == 100
    documento = sessione.get(Movimento, storno.movimento_id)
    assert documento.storna_di == risultato.movimento_id
    assert documento.tipo is TipoMovimento.CARICO


def test_storno_di_un_fantasma_riporta_tutti_i_pezzi(sessione, magazzino):
    risultato = mv.esegui(
        sessione, TipoMovimento.SCARICO, [mv.RigaRichiesta(magazzino["telaio"].id, 2)]
    )
    sessione.flush()
    assert q(sessione, magazzino["interno"]) == 16

    mv.storna(sessione, risultato.movimento_id)
    sessione.flush()

    assert q(sessione, magazzino["basamento"]) == 10
    assert q(sessione, magazzino["esterno"]) == 10
    assert q(sessione, magazzino["interno"]) == 20


def test_storno_funziona_anche_su_giacenza_negativa(sessione, magazzino):
    """Annullare un errore deve riuscire sempre, o il magazzino resta bloccato."""
    risultato = mv.esegui(
        sessione,
        TipoMovimento.SCARICO,
        [mv.RigaRichiesta(magazzino["esterno"].id, 50)],
        forzato=True,
    )
    sessione.flush()
    assert q(sessione, magazzino["esterno"]) == -40

    # lo storno riporta +50: da -40 a +10, nessun blocco
    mv.storna(sessione, risultato.movimento_id)
    sessione.flush()
    assert q(sessione, magazzino["esterno"]) == 10


def test_non_si_storna_un_documento_inesistente(sessione):
    with pytest.raises(mv.ErroreMovimento):
        mv.storna(sessione, 9999)


def test_documento_originale_non_viene_modificato(sessione, magazzino):
    """Il registro e' append-only: lo storno aggiunge, non tocca."""
    risultato = mv.esegui(
        sessione, TipoMovimento.SCARICO, [mv.RigaRichiesta(magazzino["vite"].id, 10)]
    )
    sessione.flush()
    prima = [
        (r.oggetto_id, r.quantita)
        for r in sessione.query(MovimentoRiga)
        .filter_by(movimento_id=risultato.movimento_id)
        .all()
    ]

    mv.storna(sessione, risultato.movimento_id)
    sessione.flush()

    dopo = [
        (r.oggetto_id, r.quantita)
        for r in sessione.query(MovimentoRiga)
        .filter_by(movimento_id=risultato.movimento_id)
        .all()
    ]
    assert prima == dopo


# --- giustificazione --------------------------------------------------------


def test_giustifica_riporta_alla_giacenza_contabile(sessione, magazzino):
    mv.giustifica(sessione, {magazzino["vite"].id: 87}, nota="Conteggio fisico")
    sessione.flush()
    assert q(sessione, magazzino["vite"]) == 87


def test_giustifica_verso_il_basso_anche_sotto_zero(sessione, magazzino):
    mv.giustifica(sessione, {magazzino["esterno"].id: -5}, nota="Pezzi persi")
    sessione.flush()
    assert q(sessione, magazzino["esterno"]) == -5


def test_giustifica_senza_nota_e_rifiutata(sessione, magazzino):
    """Senza nota non si sa perche' la giacenza e' cambiata: non si accetta."""
    with pytest.raises(mv.ErroreMovimento) as errore:
        mv.giustifica(sessione, {magazzino["vite"].id: 10}, nota="  ")
    assert "nota" in str(errore.value)


def test_giustifica_con_giacenza_gia_corretta_non_scrive_nulla(sessione, magazzino):
    with pytest.raises(mv.ErroreMovimento):
        mv.giustifica(sessione, {magazzino["vite"].id: 100}, nota="Coincide")


# --- ricerca per codice -----------------------------------------------------


def test_cerca_per_barcode(sessione, magazzino):
    magazzino["vite"].barcode = "800123"
    sessione.flush()
    assert mv.cerca_per_codice(sessione, "800123").id == magazzino["vite"].id


def test_cerca_accetta_anche_il_codice_interno(sessione, magazzino):
    assert mv.cerca_per_codice(sessione, "VIT").id == magazzino["vite"].id


def test_cerca_ignora_spazi_e_maiuscole_non_intervengono(sessione, magazzino):
    magazzino["vite"].barcode = "800123"
    sessione.flush()
    assert mv.cerca_per_codice(sessione, "  800123  ").id == magazzino["vite"].id


def test_cerca_di_codice_ignoto_resta_none(sessione):
    assert mv.cerca_per_codice(sessione, "999999") is None
