"""API JSON per lo scanner e la ricerca rapida.

La schermata di movimento parla con questi endpoint mentre l'operatore lavora:
identifica un articolo dal codice letto e cerca quelli da scegliere a mano.
Tutto il resto gira sulla stessa sessione del server, quindi un movimento non
richiede autenticazione ne' sincronizzazione.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database import get_sessione
from app.modelli import Oggetto
from app.servizi.distinte import disponibilita
from app.servizi.movimenti import cerca_per_codice

router = APIRouter(prefix="/api", tags=["api"])


class OggettoJson(BaseModel):
    """Dati minimi per la lista e per la scheda a schermo."""

    id: int
    codice: str
    descrizione: str
    barcode: str | None
    tipo: str
    stoccato: bool
    etichetta_tipo: str
    giacenza: int
    # per i fantasmi: quanti pezzi si possono ricavare dagli stock attuali
    disponibilita: int
    componente_limitante: str | None

    @classmethod
    def da_oggetto(cls, sessione: Session, oggetto: Oggetto) -> "OggettoJson":
        disp = disponibilita(sessione, oggetto)
        return cls(
            id=oggetto.id,
            codice=oggetto.codice,
            descrizione=oggetto.descrizione,
            barcode=oggetto.barcode,
            tipo=oggetto.tipo.value,
            stoccato=oggetto.stoccato,
            etichetta_tipo=oggetto.etichetta_tipo,
            giacenza=oggetto.giacenza,
            disponibilita=disp.quantita,
            componente_limitante=disp.limitante.codice if disp.limitante else None,
        )


@router.get("/oggetto/{codice}", response_model=OggettoJson)
def per_codice(codice: str, sessione: Session = Depends(get_sessione)):
    """Identifica un articolo dal testo letto dallo scanner.

    Accetta sia il codice a barre sia il codice interno: in magazzino si
    digita quello che si ha sottomano.
    """
    oggetto = cerca_per_codice(sessione, codice)
    if oggetto is None:
        raise HTTPException(404, f"Nessun articolo con il codice '{codice}'.")
    return OggettoJson.da_oggetto(sessione, oggetto)


@router.get("/oggetti", response_model=list[OggettoJson])
def ricerca(
    sessione: Session = Depends(get_sessione),
    q: str = Query("", max_length=100),
    limite: int = Query(20, ge=1, le=50),
):
    """Ricerca per scegliere un articolo a mano (quelli senza etichetta)."""
    stmt = select(Oggetto).where(Oggetto.attivo.is_(True)).order_by(Oggetto.codice)

    testo = q.strip()
    if testo:
        ricerca = f"%{testo}%"
        stmt = stmt.where(
            or_(
                Oggetto.codice.ilike(ricerca),
                Oggetto.descrizione.ilike(ricerca),
                Oggetto.barcode.ilike(ricerca),
            )
        )

    return [OggettoJson.da_oggetto(sessione, o) for o in sessione.scalars(stmt.limit(limite))]
