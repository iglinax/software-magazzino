"""Anagrafica dei modelli di macchina e verifica della disponibilita' (Fase 3).

La macchina non e' un oggetto di magazzino: non ha giacenza, non si
scansiona, non si carica. E' un modello con la propria distinta base, e
serve a tre cose:

- elencare i pezzi che servono per costruirla
- dire se quei pezzi ci sono ("mancano 2 esterni, 1 interno")
- scaricarla in un colpo solo, con la verifica e la forzatura di sempre
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.config import impostazioni
from app.database import get_sessione
from app.modelli import Macchina, MacchinaComponente, Oggetto
from app.servizi.distinte import CicloInDistinta
from app.servizi.macchine import (
    VerificaMacchina,
    carica_macchina,
    verifica,
)
from app.servizi.movimenti import (
    ErroreMovimento,
    GiacenzaNegativa,
    RigaRichiesta,
    esegui_scarico_macchina,
)
from app.templates import pagina

router = APIRouter()


class DatiMacchina(BaseModel):
    """Valori del form anagrafica."""

    model_config = ConfigDict(extra="ignore")

    codice: str = Form("")
    descrizione: str = Form("")
    note: str = Form("")

    def pulito(self) -> tuple[str, str, str]:
        return (
            self.codice.strip(),
            self.descrizione.strip(),
            self.note.strip(),
        )


FormDati = Annotated[DatiMacchina, Form()]


# --- lettura ----------------------------------------------------------------
#
# Attenzione all'ordine: "/macchine/nuovo" va dichiarata PRIMA di
# "/macchine/{macchina_id}". FastAPI abbina le rotte in ordine di
# dichiarazione e la rotta col parametro intero catturerebbe "nuovo",
# rispondendo 422.


@router.get("/macchine")
def lista_macchine(
    richiesta: Request,
    sessione: Session = Depends(get_sessione),
):
    """Elenco dei modelli."""
    macchine = list(
        sessione.scalars(
            select(Macchina)
            .options(
                selectinload(Macchina.componenti).selectinload(MacchinaComponente.oggetto)
            )
            .order_by(Macchina.codice)
        )
    )

    return pagina(
        richiesta,
        "macchine/lista.html",
        {"macchine": macchine},
    )


@router.get("/macchine/nuovo")
def form_nuovo(richiesta: Request):
    return pagina(
        richiesta,
        "macchine/form.html",
        {"macchina": None, "dati": DatiMacchina(), "errori": {}},
    )


@router.get("/macchine/{macchina_id}")
def dettaglio_macchina(
    macchina_id: int,
    richiesta: Request,
    quantita: int = Query(1, ge=1, le=1000),
    sessione: Session = Depends(get_sessione),
):
    """Il modello: i suoi componenti e la verifica di disponibilita'."""
    macchina = _carica(sessione, macchina_id)
    controllo = _verifica(sessione, macchina, quantita)

    return pagina(
        richiesta,
        "macchine/dettaglio.html",
        {
            "macchina": macchina,
            "verifica": controllo,
            "quantita": quantita,
        },
    )


# --- creazione e modifica ---------------------------------------------------


@router.post("/macchine")
def crea_macchina(
    richiesta: Request,
    dati: FormDati,
    sessione: Session = Depends(get_sessione),
):
    codice, descrizione, note = dati.pulito()
    errori = _valida(sessione, codice, descrizione)

    if errori:
        return pagina(
            richiesta,
            "macchine/form.html",
            {"macchina": None, "dati": dati, "errori": errori},
            stato=400,
        )

    macchina = Macchina(codice=codice, descrizione=descrizione, note=note or None)
    sessione.add(macchina)
    sessione.flush()

    return RedirectResponse(f"/macchine/{macchina.id}", status_code=303)


@router.get("/macchine/{macchina_id}/modifica")
def form_modifica(
    macchina_id: int, richiesta: Request, sessione: Session = Depends(get_sessione)
):
    macchina = _carica(sessione, macchina_id)
    return pagina(
        richiesta,
        "macchine/form.html",
        {
            "macchina": macchina,
            "dati": DatiMacchina(
                codice=macchina.codice,
                descrizione=macchina.descrizione,
                note=macchina.note or "",
            ),
            "errori": {},
        },
    )


@router.post("/macchine/{macchina_id}")
def modifica_macchina(
    macchina_id: int,
    richiesta: Request,
    dati: FormDati,
    sessione: Session = Depends(get_sessione),
):
    macchina = _carica(sessione, macchina_id)
    codice, descrizione, note = dati.pulito()
    errori = _valida(sessione, codice, descrizione, ignora_id=macchina_id)

    if errori:
        return pagina(
            richiesta,
            "macchine/form.html",
            {"macchina": macchina, "dati": dati, "errori": errori},
            stato=400,
        )

    macchina.codice = codice
    macchina.descrizione = descrizione
    macchina.note = note or None

    return RedirectResponse(f"/macchine/{macchina.id}", status_code=303)


@router.post("/macchine/{macchina_id}/elimina")
def elimina_macchina(
    macchina_id: int, richiesta: Request, sessione: Session = Depends(get_sessione)
):
    """Elimina il modello.

    Le macchine non sono oggetti di magazzino: non hanno giacenza e non
    sono usate in nessuna distinta. Eliminarne uno non tocca i movimenti
    gia' registrati, che restano con i loro pezzi.
    """
    macchina = _carica(sessione, macchina_id)
    sessione.delete(macchina)
    return RedirectResponse("/macchine", status_code=303)


# --- editor dei componenti ---------------------------------------------------


@router.get("/macchine/{macchina_id}/righe")
def righe_macchina(
    macchina_id: int,
    richiesta: Request,
    sessione: Session = Depends(get_sessione),
):
    """Partial ricaricato via HTMX dopo ogni aggiunta o rimozione."""
    macchina = _carica(sessione, macchina_id)
    return pagina(
        richiesta,
        "macchine/_righe.html",
        {"macchina": macchina, "errore_distinta": ""},
    )


@router.get("/macchine/{macchina_id}/cerca")
def cerca_componenti(
    macchina_id: int,
    richiesta: Request,
    q: str = Query("", max_length=100),
    sessione: Session = Depends(get_sessione),
):
    """Ricerca dei pezzi da mettere nella distinta del modello."""
    macchina = _carica(sessione, macchina_id)

    testo = q.strip()
    stmt = select(Oggetto).where(Oggetto.attivo.is_(True))

    if testo:
        ricerca = f"%{testo}%"
        stmt = stmt.where(
            or_(
                Oggetto.codice.ilike(ricerca),
                Oggetto.descrizione.ilike(ricerca),
                Oggetto.barcode.ilike(ricerca),
            )
        )

    candidati = list(sessione.scalars(stmt.order_by(Oggetto.codice).limit(25)))
    gia_presenti = {c.oggetto_id for c in macchina.componenti}

    return pagina(
        richiesta,
        "macchine/_risultati_ricerca.html",
        {
            "macchina": macchina,
            "candidati": candidati,
            "gia_presenti": gia_presenti,
            "testo": testo,
        },
    )


@router.post("/macchine/{macchina_id}/aggiungi")
def aggiungi_componente(
    macchina_id: int,
    richiesta: Request,
    oggetto_id: str = Form(...),
    quantita: int = Form(1, ge=1, le=10000),
    sessione: Session = Depends(get_sessione),
):
    macchina = _carica(sessione, macchina_id)

    try:
        oggetto_id_int = int(oggetto_id)
    except (TypeError, ValueError):
        return _righe_con_errore(
            richiesta, macchina, "Seleziona un componente dalla ricerca."
        )

    oggetto = sessione.get(Oggetto, oggetto_id_int)
    if oggetto is None:
        return _righe_con_errore(richiesta, macchina, "Componente non valido.")

    esistente = sessione.scalar(
        select(MacchinaComponente).where(
            MacchinaComponente.macchina_id == macchina.id,
            MacchinaComponente.oggetto_id == oggetto.id,
        )
    )
    if esistente is not None:
        # non due righe identiche: si somma la quantita'
        esistente.quantita += quantita
    else:
        prossima = (
            sessione.scalar(
                select(func.max(MacchinaComponente.posizione)).where(
                    MacchinaComponente.macchina_id == macchina.id
                )
            )
            or 0
        ) + 1
        sessione.add(
            MacchinaComponente(
                macchina_id=macchina.id,
                oggetto_id=oggetto.id,
                quantita=quantita,
                posizione=prossima,
            )
        )
    sessione.flush()

    # la collection era gia' caricata: senza invalidarla la riga appena
    # aggiunta sembrerebbe sparita e l'utente la aggiungerebbe due volte
    sessione.expire(macchina, ["componenti"])

    return pagina(
        richiesta, "macchine/_righe.html", {"macchina": macchina, "errore_distinta": ""}
    )


@router.post("/macchine/{macchina_id}/rimuovi/{componente_id}")
def rimuovi_componente(
    macchina_id: int,
    componente_id: int,
    richiesta: Request,
    sessione: Session = Depends(get_sessione),
):
    macchina = _carica(sessione, macchina_id)
    sessione.delete(
        sessione.scalar(
            select(MacchinaComponente).where(
                MacchinaComponente.id == componente_id,
                MacchinaComponente.macchina_id == macchina.id,
            )
        )
    )
    sessione.flush()
    sessione.expire(macchina, ["componenti"])
    return pagina(
        richiesta, "macchine/_righe.html", {"macchina": macchina, "errore_distinta": ""}
    )


@router.post("/macchine/{macchina_id}/quantita/{componente_id}")
def cambia_quantita_componente(
    macchina_id: int,
    componente_id: int,
    richiesta: Request,
    quantita: int = Form(..., ge=1, le=10000),
    sessione: Session = Depends(get_sessione),
):
    macchina = _carica(sessione, macchina_id)
    componente = sessione.scalar(
        select(MacchinaComponente).where(
            MacchinaComponente.id == componente_id,
            MacchinaComponente.macchina_id == macchina.id,
        )
    )
    if componente is not None:
        componente.quantita = quantita
        sessione.flush()
        sessione.expire(macchina, ["componenti"])
    return pagina(
        richiesta, "macchine/_righe.html", {"macchina": macchina, "errore_distinta": ""}
    )


# --- scarico rapido ----------------------------------------------------------


@router.get("/macchine/{macchina_id}/scarico")
def scarico_macchina(
    macchina_id: int,
    richiesta: Request,
    quantita: int = Query(1, ge=1, le=1000),
    sessione: Session = Depends(get_sessione),
):
    """La anteprima: cosa verrebbe scalato, e cosa manca."""
    macchina = _carica(sessione, macchina_id)
    controllo = _verifica(sessione, macchina, quantita)

    return pagina(
        richiesta,
        "macchine/scarico.html",
        {
            "macchina": macchina,
            "verifica": controllo,
            "quantita": quantita,
        },
    )


@router.post("/macchine/{macchina_id}/scarico")
def conferma_scarico(
    macchina_id: int,
    richiesta: Request,
    quantita: int = Form(1, ge=1, le=1000),
    riferimento: str = Form(""),
    note: str = Form(""),
    forzato: bool = Form(False),
    sessione: Session = Depends(get_sessione),
):
    """Registra lo scarico della macchina."""
    macchina = _carica(sessione, macchina_id)

    righe = [
        RigaRichiesta(componente.oggetto_id, componente.quantita * quantita)
        for componente in macchina.componenti
    ]
    if not righe:
        return pagina(
            richiesta,
            "macchine/_errore.html",
            {"messaggio": "Il modello non ha componenti: non c'e' niente da scaricare."},
            stato=400,
        )

    try:
        risultato = esegui_scarico_macchina(
            sessione,
            macchina,
            righe,
            # senza riferimento mette il codice del modello: cosi' nello
            # storico si capisce da quale macchina e' partito lo scarico
            riferimento=riferimento.strip() or f"Macchina {macchina.codice}",
            note=note.strip() or None,
            forzato=forzato,
        )
    except GiacenzaNegativa as errore:
        controllo = _verifica(sessione, macchina, quantita)
        return pagina(
            richiesta,
            "macchine/scarico.html",
            {
                "macchina": macchina,
                "verifica": controllo,
                "quantita": quantita,
                "errore": str(errore),
            },
            stato=409,
        )
    except ErroreMovimento as errore:
        return pagina(
            richiesta, "macchine/_errore.html", {"messaggio": str(errore)}, stato=400
        )

    return pagina(
        richiesta,
        "macchine/_esito.html",
        {"risultato": risultato, "macchina": macchina},
    )


# --- report ------------------------------------------------------------------


@router.get("/report/macchine")
def report_macchine(
    richiesta: Request,
    sessione: Session = Depends(get_sessione),
):
    """Giacenze per macchina: per ogni modello, quanto se ne puo' fare."""
    macchine = list(
        sessione.scalars(
            select(Macchina)
            .options(
                selectinload(Macchina.componenti).selectinload(MacchinaComponente.oggetto)
            )
            .where(Macchina.attivo.is_(True))
            .order_by(Macchina.codice)
        )
    )

    controlli = [(macchina, _verifica(sessione, macchina, 1)) for macchina in macchine]

    return pagina(
        richiesta,
        "report/macchine.html",
        {
            "controlli": controlli,
            "data": date.today().strftime("%d/%m/%Y"),
            "azienda": impostazioni.nome_azienda,
        },
    )


@router.get("/macchine/{macchina_id}/stampa")
def stampa_macchina(
    macchina_id: int,
    richiesta: Request,
    sessione: Session = Depends(get_sessione),
):
    """Foglio A4 con i pezzi da prendere per una macchina."""
    macchina = _carica(sessione, macchina_id)
    controllo = _verifica(sessione, macchina, 1)

    return pagina(
        richiesta,
        "report/macchina_stampa.html",
        {
            "macchina": macchina,
            "verifica": controllo,
            "data": date.today().strftime("%d/%m/%Y"),
            "azienda": impostazioni.nome_azienda,
        },
    )


# --- helper ------------------------------------------------------------------


def _carica(sessione: Session, macchina_id: int) -> Macchina:
    macchina = carica_macchina(sessione, macchina_id)
    if macchina is None:
        raise HTTPException(404, "Modello di macchina non trovato.")
    return macchina


def _verifica(sessione: Session, macchina: Macchina, quantita: int) -> VerificaMacchina:
    """Verifica che non si interrompa mai: una distinta con ciclo e' un errore
    dell'utente, non una pagina che non risponde."""
    try:
        return verifica(sessione, macchina, quantita)
    except CicloInDistinta:
        return VerificaMacchina(macchina=macchina, quantita=0)


def _righe_con_errore(
    richiesta: Request, macchina: Macchina, messaggio: str
):
    return pagina(
        richiesta,
        "macchine/_righe.html",
        {"macchina": macchina, "errore_distinta": messaggio},
    )


def _valida(
    sessione: Session, codice: str, descrizione: str, *, ignora_id: int | None = None
) -> dict[str, str]:
    errori: dict[str, str] = {}

    if not codice:
        errori["codice"] = "Il codice è obbligatorio."
    elif len(codice) > 64:
        errori["codice"] = "Il codice è troppo lungo (massimo 64 caratteri)."
    elif sessione.scalar(
        select(Macchina).where(Macchina.codice == codice, Macchina.id != ignora_id)
    ):
        errori["codice"] = "Esiste già un modello di macchina con questo codice."

    if not descrizione:
        errori["descrizione"] = "La descrizione è obbligatoria."
    elif len(descrizione) > 255:
        errori["descrizione"] = "La descrizione è troppo lunga (massimo 255 caratteri)."

    return errori
