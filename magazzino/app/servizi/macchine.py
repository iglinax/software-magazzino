"""Verifica di disponibilita' delle macchine (Fase 3).

La macchina e' un terzo livello: sotto ci sono gli assemblaggi, sotto gli
assemblaggi i ricambi. La verifica ricalca esattamente la meccanica gia'
usata per gli assemblaggi fantasma — cambia solo la radice dell'albero.

La macchina pero' non e' un oggetto: non ha giacenza, non si scansiona.
Questo modulo parla solo di pezzi: di quanto materiale serve per costruire
una macchina, di quanto ne c'e' e di cosa manca.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.modelli import Macchina, MacchinaComponente, Oggetto
from app.servizi.distinte import CicloInDistinta, esplodi_righe


@dataclass
class RigaVerifica:
    """Un pezzo serve per costruire la macchina."""

    oggetto: Oggetto
    richiesto_per_macchina: int
    disponibile: int
    richiesto: int  # per la quantita' di macchine richiesta

    @property
    def mancante(self) -> int:
        return max(0, self.richiesto - self.disponibile)


@dataclass
class VerificaMacchina:
    """Esito della verifica su un modello di macchina."""

    macchina: Macchina
    quantita: int = 0  # quante macchine si possono costruire
    limitante: Oggetto | None = None
    righe: list[RigaVerifica] = field(default_factory=list)
    distinta_vuota: bool = False

    @property
    def mancanti(self) -> list[RigaVerifica]:
        """I pezzi che non bastano, nell'ordine in cui si cercano in magazzino."""
        return [r for r in self.righe if r.mancante > 0]

    @property
    def completa(self) -> bool:
        """Si puo' costruire tutto quello che e' stato chiesto."""
        return not self.mancanti and not self.distinta_vuota

    @property
    def sufficiente_per_uno(self) -> bool:
        return self.quantita >= 1


def carica_macchina(sessione: Session, macchina_id: int) -> Macchina | None:
    """Carica un modello con i suoi componenti e i pezzi che gli servono."""
    return sessione.scalar(
        select(Macchina)
        .where(Macchina.id == macchina_id)
        .options(
            selectinload(Macchina.componenti)
            .selectinload(MacchinaComponente.oggetto)
            .selectinload(Oggetto.componenti)
        )
    )


def righe_macchina(sessione: Session, macchina: Macchina) -> list[tuple[Oggetto, int]]:
    """I componenti diretti del modello: (oggetto, quantita' per macchina)."""
    return [
        (componente.oggetto, componente.quantita)
        for componente in macchina.componenti
        if componente.oggetto is not None
    ]


def esplodi_macchina(
    sessione: Session, macchina: Macchina, quantita: int = 1
) -> dict[int, int]:
    """Materiale che serve per costruire `quantita` macchine.

    Stessa meccanica della distinta di un assemblaggio: si scende attraverso
    gli assemblaggi fantasma fino ai pezzi che stanno davvero in magazzino.
    """
    return esplodi_righe(sessione, righe_macchina(sessione, macchina), quantita)


def verifica(
    sessione: Session, macchina: Macchina, quantita: int = 1
) -> VerificaMacchina:
    """Quante macchine si possono costruire e cosa manca.

    `quantita` e' quante macchine si vuole costruire: il confronto con la
    disponibilita' e' fatto su quella quantita', e l'elenco dei mancanti
    riguarda il materiale per costruirle tutte.
    """
    quantita = max(1, quantita)
    righe = righe_macchina(sessione, macchina)
    if not righe:
        return VerificaMacchina(macchina=macchina, quantita=0, distinta_vuota=True)

    # materiale per una macchina: serve a sapere quante se ne possono fare
    try:
        per_macchina = esplodi_macchina(sessione, macchina, 1)
        richiesto = (
            per_macchina
            if quantita == 1
            else esplodi_macchina(sessione, macchina, quantita)
        )
    except CicloInDistinta:
        return VerificaMacchina(macchina=macchina, quantita=0)

    giacenze = _giacenze(sessione, list(per_macchina))
    pezzi = _carica_oggetti(sessione, list(per_macchina))

    quante = None
    limitante: Oggetto | None = None
    for oggetto_id, serve_per_macchina in per_macchina.items():
        disponibile = giacenze.get(oggetto_id, 0)
        ottenibili = disponibile // max(serve_per_macchina, 1)
        if quante is None or ottenibili < quante:
            quante = ottenibili
            limitante = pezzi.get(oggetto_id)

    righe_verifica = []
    for oggetto_id, serve_per_macchina in per_macchina.items():
        oggetto = pezzi.get(oggetto_id)
        if oggetto is None:
            continue
        righe_verifica.append(
            RigaVerifica(
                oggetto=oggetto,
                richiesto_per_macchina=serve_per_macchina,
                disponibile=giacenze.get(oggetto_id, 0),
                richiesto=richiesto.get(oggetto_id, serve_per_macchina * quantita),
            )
        )

    righe_verifica.sort(key=lambda r: (r.mancante == 0, r.oggetto.codice))

    return VerificaMacchina(
        macchina=macchina,
        quantita=max(quante or 0, 0),
        limitante=limitante,
        righe=righe_verifica,
    )


def _giacenze(sessione: Session, ids: list[int]) -> dict[int, int]:
    if not ids:
        return {}
    return {
        o.id: o.giacenza
        for o in sessione.scalars(select(Oggetto).where(Oggetto.id.in_(ids)))
    }


def _carica_oggetti(sessione: Session, ids: list[int]) -> dict[int, Oggetto]:
    if not ids:
        return {}
    return {
        o.id: o
        for o in sessione.scalars(select(Oggetto).where(Oggetto.id.in_(ids)))
    }
