"""Factory per costruire oggetti di prova con poco rumore."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.modelli import Componente, Oggetto, TipoOggetto


def crea_parte(sessione: Session, codice: str, giacenza: int = 0, **kw) -> Oggetto:
    oggetto = Oggetto(
        codice=codice,
        descrizione=kw.pop("descrizione", codice),
        tipo=TipoOggetto.PARTE,
        giacenza=giacenza,
        **kw,
    )
    sessione.add(oggetto)
    sessione.flush()
    return oggetto


def crea_assemblaggio(
    sessione: Session,
    codice: str,
    componenti: list[tuple[Oggetto, int]] | None = None,
    stoccato: bool = False,
    giacenza: int = 0,
    **kw,
) -> Oggetto:
    oggetto = Oggetto(
        codice=codice,
        descrizione=kw.pop("descrizione", codice),
        tipo=TipoOggetto.ASSEMBLAGGIO,
        stoccato=stoccato,
        giacenza=giacenza,
        **kw,
    )
    sessione.add(oggetto)
    sessione.flush()
    for posizione, (figlio, quantita) in enumerate(componenti or [], start=1):
        sessione.add(
            Componente(
                padre_id=oggetto.id,
                figlio_id=figlio.id,
                quantita=quantita,
                posizione=posizione,
            )
        )
    sessione.flush()
    return oggetto