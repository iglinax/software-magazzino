"""Motore delle distinte base.

Due operazioni, entrambe ricorsive e con controllo dei cicli:

- `esplodi`     : quanto materiale serve per N pezzi di un assemblaggio
- `disponibilità`: quanti pezzi si possono costruire, e cosa lo impedisce

Sono la stessa meccanica usata anche in Fase 3 per la verifica delle
macchine: cambia solo la radice dell'albero.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.modelli import Componente, Oggetto


class CicloInDistinta(ValueError):
    """Sollevata quando una modifica alla distinta creerebbe un ciclo."""


@dataclass
class RigaAlbero:
    """Un nodo dell'albero di esplosione, pronto per la vista/ stampa."""

    oggetto: Oggetto
    quantita: int
    profondita: int = 0
    figli: list["RigaAlbero"] = field(default_factory=list)

    @property
    def e_foglia(self) -> bool:
        return not self.figli


@dataclass
class Disponibilita:
    """Quanti pezzi si possono ricavare dagli stock attuali."""

    quantita: int
    limitante: Oggetto | None = None
    percorso_limitante: tuple[Oggetto, ...] = ()

    @property
    def sufficiente_per_uno(self) -> bool:
        return self.quantita >= 1


def _carica_albero(sessione: Session, oggetti_ids: Iterable[int]) -> dict[int, Oggetto]:
    """Carica gli oggetti con i loro componenti in una sola passata."""
    ids = list({i for i in oggetti_ids})
    if not ids:
        return {}
    stmt = (
        select(Oggetto)
        .where(Oggetto.id.in_(ids))
        .options(
            selectinload(Oggetto.componenti).selectinload(Componente.figlio),
        )
    )
    return {o.id: o for o in sessione.scalars(stmt)}


def costruisci_albero(
    sessione: Session,
    radice: Oggetto,
    quantita: int,
    profondita: int = 0,
    percorso: tuple[int, ...] = (),
) -> RigaAlbero:
    """Esplode un oggetto fino alle foglie realmente stoccate.

    Un assemblaggio reale è una foglia: in magazzino c'e' l'unita' finita,
    quindi non si scende oltre. Solo i fantasmi si esplodono.
    """
    nodo = RigaAlbero(oggetto=radice, quantita=quantita, profondita=profondita)

    if radice.id in percorso:
        raise CicloInDistinta(
            f"Ciclo nella distinta: {' -> '.join(str(i) for i in (*percorso, radice.id))}"
        )
    if not radice.e_assemblaggio or radice.stoccato:
        return nodo

    nuovi_figli = _carica_albero(sessione, [c.figlio_id for c in radice.componenti])
    for comp in sorted(radice.componenti, key=lambda c: (c.posizione, c.id)):
        figlio = nuovi_figli.get(comp.figlio_id)
        if figlio is None:
            # Componente orfano (articolo cancellato): non blocca, ma va visto.
            continue
        nodo.figli.append(
            costruisci_albero(
                sessione,
                figlio,
                comp.quantita * quantita,
                profondita + 1,
                (*percorso, radice.id),
            )
        )
    return nodo


def esplodi(
    sessione: Session, radice: Oggetto, quantita: int = 1
) -> dict[int, int]:
    """Ritorna {id_oggetto: quantità} delle foglie servite per `quantità` pezzi.

    Contiene solo oggetti su cui si muovono davvero le giacenze: ricambi
    singoli e assemblaggi reali.
    """
    if quantita <= 0:
        return {}
    albero = costruisci_albero(sessione, radice, quantita)
    totali: dict[int, int] = {}

    def _somma(nodo: RigaAlbero) -> None:
        if nodo.e_foglia:
            totali[nodo.oggetto.id] = totali.get(nodo.oggetto.id, 0) + nodo.quantita
            return
        for figlio in nodo.figli:
            _somma(figlio)

    _somma(albero)
    return totali


def _foglie(nodo: RigaAlbero, out: list[RigaAlbero]) -> None:
    if nodo.e_foglia:
        out.append(nodo)
        return
    for figlio in nodo.figli:
        _foglie(figlio, out)


def disponibilita(sessione: Session, oggetto: Oggetto) -> Disponibilita:
    """Quanti pezzi si possono ricavare dagli stock attuali.

    Su ricambi e assemblaggi reali coincide con la giacenza. Sugli assemblaggi
    fantasma è il minimo fra i componenti, rispetto a quanto ne serve
    ciascuno: è l'oggetto "telaio" a essere limitante se, per fare 3 telai,
    servono 3 basamenti e di basamenti ne hai 2.
    """
    return _disponibilita(sessione, oggetto, ())


def _disponibilita(
    sessione: Session, oggetto: Oggetto, percorso: tuple[int, ...]
) -> Disponibilita:
    if oggetto.id in percorso:
        raise CicloInDistinta(f"Ciclo nella distinta attorno a {oggetto.codice}")
    if not oggetto.e_assemblaggio or oggetto.stoccato:
        return Disponibilita(quantita=oggetto.giacenza, limitante=None)

    albero = costruisci_albero(sessione, oggetto, 1)
    # Se la radice è essa stessa una foglia, la distinta non porta da nessuna
    # parte: vuota, oppure composta solo da componenti orfani. In entrambi i
    # casi non si può ricavare nulla.
    if albero.e_foglia:
        return Disponibilita(quantita=0, limitante=None)

    foglie: list[RigaAlbero] = []
    _foglie(albero, foglie)
    if not foglie:
        return Disponibilita(quantita=0, limitante=None)

    oggetti = _carica_albero(sessione, [f.oggetto.id for f in foglie])

    quantita_disponibile: int | None = None
    limitante: Oggetto | None = None
    percorso_limitante: tuple[Oggetto, ...] = ()

    for foglia in foglie:
        reale = oggetti.get(foglia.oggetto.id, foglia.oggetto)
        # Per N pezzi di assemblaggio servono N * quantita_foglia del pezzo.
        richiesto = max(foglia.quantita, 1)
        if reale.e_assemblaggio and not reale.stoccato:
            disp_componente = _disponibilita(
                sessione, reale, (*percorso, oggetto.id)
            ).quantita
        else:
            disp_componente = reale.giacenza

        ottenibili = disp_componente // richiesto
        if quantita_disponibile is None or ottenibili < quantita_disponibile:
            quantita_disponibile = ottenibili
            limitante = reale
            percorso_limitante = (oggetto, reale)

    return Disponibilita(
        quantita=max(quantita_disponibile or 0, 0),
        limitante=limitante,
        percorso_limitante=percorso_limitante,
    )


def disponibilita_bulk(sessione: Session, oggetti: Iterable[Oggetto]) -> dict[int, Disponibilita]:
    """Disponibilita' di più oggetti, caricando gli stock una sola volta.

    Usata dalla lista anagrafica: senza questo, una pagina da 50 righe
    diventerebbero centinaia di query.
    """
    lista = list(oggetti)
    if not lista:
        return {}

    # Una sola passata per tutti gli stock e le distinte di primo livello.
    ids_radice = [o.id for o in lista]
    ids_figli: set[int] = set()
    if ids_radice:
        stmt = select(Componente.figlio_id).where(Componente.padre_id.in_(ids_radice))
        ids_figli = set(sessione.scalars(stmt))

    _carica_albero(sessione, [*ids_radice, *ids_figli])

    risultato: dict[int, Disponibilita] = {}
    for oggetto in lista:
        try:
            risultato[oggetto.id] = disponibilita(sessione, oggetto)
        except CicloInDistinta:
            risultato[oggetto.id] = Disponibilita(quantita=0, limitante=oggetto)
    return risultato


def esplodi_componenti(
    sessione: Session, padre: Oggetto, quantita: int = 1
) -> dict[int, int]:
    """Materiale che serve per costruire `quantita` pezzi di `padre`.

    Diversamente da `esplodi`, che si ferma appena trova un assemblaggio
    reale, qui si scende **attraverso** i pezzi finiti di cui `padre` e'
    formato: un gruppo pompa reale fatto di due telai fantasma consuma i
    basamenti e gli esterni, non "due telai", perche' i telai non esistono
    in magazzino.

    Restano foglie gli assemblaggi reali che compaiono come componenti: se
    sono in magazzino sono un pezzo unico e basta contarli.
    """
    if quantita <= 0 or not padre.componenti:
        return {}

    figli = _carica_albero(
        sessione, [c.figlio_id for c in padre.componenti]
    )
    righe = [
        (figli[c.figlio_id], c.quantita)
        for c in padre.componenti
        if c.figlio_id in figli
    ]
    return esplodi_righe(sessione, righe, quantita)


def esplodi_righe(
    sessione: Session,
    righe: Iterable[tuple[Oggetto, int]],
    quantita: int = 1,
) -> dict[int, int]:
    """Materiale per costruire `quantita` pezzi, date le righe (oggetto, quantita).

    E' la stessa meccanica di `esplodi_componenti`, ma con le righe date da
    fuori invece che lette dalla distinta di un assemblaggio: serve anche
    alle macchine, che hanno la struttura di una distinta ma non sono
    oggetti.

    Un componente che e' un assemblaggio fantasma viene scomposto nei suoi
    pezzi; tutto il resto (ricambi e assemblaggi reali) resta un pezzo
    unico e viene contato cosi' com'e'.
    """
    righe = list(righe)
    if quantita <= 0 or not righe:
        return {}

    # i pezzi devono avere gia' i loro componenti caricati
    caricati = _carica_albero(sessione, [o.id for o, _ in righe])

    totali: dict[int, int] = {}
    for oggetto, quantita_riga in righe:
        figlio = caricati.get(oggetto.id, oggetto)
        richiesto = quantita_riga * quantita
        if figlio.e_assemblaggio and not figlio.stoccato:
            sotto = esplodi(sessione, figlio, richiesto)
            for chiave, valore in sotto.items():
                totali[chiave] = totali.get(chiave, 0) + valore
        else:
            totali[figlio.id] = totali.get(figlio.id, 0) + richiesto

    return totali


def contiene(sessione: Session, radice_id: int, bersaglio_id: int) -> bool:
    """True se `bersaglio_id` si trova da qualche parte sotto `radice_id`.

    La domanda che interessa all'editor distinte è pero' l'inversa: se
    voglio aggiungere il componente X dentro l'assemblaggio P, X crea un
    ciclo solo se P sta già dentro X (cioe' P è un antenato di X).

    Per questo nel chiamante si usa contiene(figlio.id, padre.id) e non il
    contrario: con i due argomenti scambiati si rifiuterebbe anche il caso
    legittimo in cui un componente già presente nella distinta viene
    semplicemente ripetuto.
    """
    if radice_id == bersaglio_id:
        return True

    da_visitare = [radice_id]
    visti: set[int] = set()
    while da_visitare:
        corrente = da_visitare.pop()
        if corrente in visti:
            continue
        visti.add(corrente)
        if corrente == bersaglio_id:
            return True
        stmt = select(Componente.figlio_id).where(Componente.padre_id == corrente)
        da_visitare.extend(sessione.scalars(stmt))
    return False


def percorso_fino_a(
    sessione: Session, radice_id: int, bersaglio_id: int
) -> list[Oggetto] | None:
    """Restituisce la catena di oggetti che porta da `radice_id` a `bersaglio_id`.

    Serve a spiegare all'utente *perché* un componente non può essere
    aggiunto ("sarebbe un ciclo: Telaio -> Gruppo -> Telaio").
    """
    catena: list[int] = []
    visti: set[int] = set()

    def _scendi(corrente: int) -> bool:
        if corrente in visti:
            return False
        visti.add(corrente)
        catena.append(corrente)
        if corrente == bersaglio_id:
            return True
        stmt = select(Componente.figlio_id).where(Componente.padre_id == corrente)
        for figlio in sessione.scalars(stmt):
            if _scendi(figlio):
                return True
        catena.pop()
        return False

    if not _scendi(radice_id):
        return None

    per_codice = _carica_albero(sessione, catena)
    return [per_codice[i] for i in catena if i in per_codice]