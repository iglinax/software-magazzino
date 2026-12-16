"""Anagrafica oggetti (ricambi e assemblaggi) ed editor delle distinte base."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.config import impostazioni
from app.database import get_sessione
from app.modelli import (
    CausaleCarico,
    Componente,
    Oggetto,
    TipoMovimento,
    TipoOggetto,
    OrigineMovimento,
)
from app.servizi.distinte import (
    CicloInDistinta,
    RigaAlbero,
    contiene,
    costruisci_albero,
    disponibilita,
    disponibilita_bulk,
    percorso_fino_a,
)
from app.servizi.movimenti import RigaEffetto, RigaRichiesta, _registra
from app.templates import pagina

router = APIRouter()


class DatiOggetto(BaseModel):
    """Valori del form anagrafica.

    I campi sono dichiarati con Form() altrimenti FastAPI li leggerebbe
    come parametri nella query string e il form arriverebbe vuoto.
    """

    model_config = ConfigDict(extra="ignore")

    codice: str = Form("")
    descrizione: str = Form("")
    tipo: str = Form("PARTE")
    barcode: str = Form("")
    descrizione_lunga: str = Form("")
    stoccato: bool = Form(False)
    scorta_minima: str = Form("")
    prezzo: str = Form("")
    fornitore: str = Form("")
    note: str = Form("")
    giacenza: int = Form(0)

    def tipo_valido(self) -> TipoOggetto:
        return TipoOggetto(self.tipo) if self.tipo in ("PARTE", "ASSEMBLAGGIO") else TipoOggetto.PARTE


FormDati = Annotated[DatiOggetto, Form()]


# --- lettura ----------------------------------------------------------------


@router.get("/oggetti")
def lista_oggetti(
    richiesta: Request,
    testo: str = Query("", max_length=100),
    tipo: str = Query(""),
    sessione: Session = Depends(get_sessione),
):
    """Elenco con ricerca e filtro."""
    stmt = select(Oggetto).order_by(Oggetto.codice)

    testo = testo.strip()
    if testo:
        ricerca = f"%{testo}%"
        stmt = stmt.where(
            or_(
                Oggetto.codice.ilike(ricerca),
                Oggetto.descrizione.ilike(ricerca),
                Oggetto.barcode.ilike(ricerca),
            )
        )
    if tipo in ("PARTE", "ASSEMBLAGGIO"):
        stmt = stmt.where(Oggetto.tipo == TipoOggetto(tipo))

    oggetti = list(sessione.scalars(stmt))

    return pagina(
        richiesta,
        "oggetti/lista.html",
        {
            "oggetti": oggetti,
            "disponibilita": disponibilita_bulk(sessione, oggetti),
            "testo": testo,
            "tipo": tipo,
        },
    )


# --- creazione: il form ------------------------------------------------------
#
# Attenzione all'ordine: FastAPI abbina le rotte in ordine di dichiarazione,
# quindi "/oggetti/nuovo" va dichiarata PRIMA di "/oggetti/{oggetto_id}".
# Altrimenti la rotta col parametro intero cattura "nuovo" e risponde 422:
# il pulsante "Nuovo ricambio" sembrerebbe morto.


@router.get("/oggetti/nuovo")
def form_nuovo(richiesta: Request, tipo: str = Query("PARTE")):
    tipo_valido = tipo if tipo in ("PARTE", "ASSEMBLAGGIO") else "PARTE"
    return pagina(
        richiesta,
        "oggetti/form.html",
        {
            "oggetto": None,
            "dati": DatiOggetto(tipo=tipo_valido, stoccato=tipo_valido == "ASSEMBLAGGIO"),
            "errori": {},
        },
    )


@router.get("/oggetti/{oggetto_id}")
def dettaglio_oggetto(
    oggetto_id: int,
    richiesta: Request,
    sessione: Session = Depends(get_sessione),
):
    oggetto = _carica_oggetto(sessione, oggetto_id)
    return pagina(
        richiesta,
        "oggetti/dettaglio.html",
        {
            "oggetto": oggetto,
            "disp": disponibilita(sessione, oggetto),
            "esplosione": _albero(sessione, oggetto),
        },
    )


# --- creazione e modifica ---------------------------------------------------


@router.post("/oggetti")
def crea_oggetto(richiesta: Request, dati: FormDati, sessione: Session = Depends(get_sessione)):
    errori = _valida(dati, sessione)

    if errori:
        return pagina(
            richiesta,
            "oggetti/form.html",
            {"oggetto": None, "dati": dati, "errori": errori},
            stato=400,
        )

    oggetto = Oggetto(
        codice=dati.codice.strip(),
        descrizione=dati.descrizione.strip(),
        tipo=dati.tipo_valido(),
        barcode=dati.barcode.strip() or None,
        descrizione_lunga=dati.descrizione_lunga.strip() or None,
        stoccato=dati.stoccato,
        scorta_minima=_scorta(dati.scorta_minima),
        prezzo=_prezzo(dati.prezzo),
        fornitore=dati.fornitore.strip() or None,
        note=dati.note.strip() or None,
    )
    sessione.add(oggetto)
    sessione.flush()

    # Se e' indicata una giacenza iniziale, la registra come movimento di carico
    # invece di impostare il campo a mano: il registro dei movimenti e' l'unica
    # fonte di verità per le giacenze.
    if dati.giacenza and dati.giacenza > 0:
        _registra(
            sessione,
            tipo=TipoMovimento.CARICO,
            righe=[RigaRichiesta(oggetto_id=oggetto.id, quantita=dati.giacenza)],
            effetti=[
                RigaEffetto(
                    oggetto_id=oggetto.id,
                    quantita=dati.giacenza,
                    richiesta_oggetto_id=oggetto.id,
                )
            ],
            quantita_richiesta={oggetto.id: dati.giacenza},
            causale=CausaleCarico.ARRIVO_MERCE,
            riferimento="Creazione articolo",
            note=f"Giacenza iniziale per {dati.descrizione}",
            origine=OrigineMovimento.MANUALE,
        )

    # Se nasce come assemblaggio si va subito alla distinta: è il passo
    # successivo naturale, e evita una pagina di dettaglio vuota.
    destinazione = (
        f"/oggetti/{oggetto.id}/distinta" if oggetto.e_assemblaggio else f"/oggetti/{oggetto.id}"
    )
    return RedirectResponse(destinazione, status_code=303)


@router.get("/oggetti/{oggetto_id}/modifica")
def form_modifica(oggetto_id: int, richiesta: Request, sessione: Session = Depends(get_sessione)):
    oggetto = _carica_oggetto(sessione, oggetto_id)
    return pagina(
        richiesta,
        "oggetti/form.html",
        {
            "oggetto": oggetto,
            "dati": _da_oggetto(oggetto),
            "errori": {},
        },
    )


@router.post("/oggetti/{oggetto_id}")
def modifica_oggetto(
    oggetto_id: int,
    richiesta: Request,
    dati: FormDati,
    sessione: Session = Depends(get_sessione),
):
    oggetto = _carica_oggetto(sessione, oggetto_id)
    errori = _valida(dati, sessione, ignora_id=oggetto_id)

    # Il tipo non è modificabile: riconvertire un articolo che ha già
    # una distinta o dei movimenti lascerebbe dati incoerenti.
    if not errori and dati.tipo_valido() is not oggetto.tipo:
        errori["tipo"] = "Il tipo non è modificabile dopo la creazione."

    if errori:
        return pagina(
            richiesta,
            "oggetti/form.html",
            {"oggetto": oggetto, "dati": dati, "errori": errori},
            stato=400,
        )

    oggetto.codice = dati.codice.strip()
    oggetto.descrizione = dati.descrizione.strip()
    oggetto.barcode = dati.barcode.strip() or None
    oggetto.descrizione_lunga = dati.descrizione_lunga.strip() or None
    oggetto.stoccato = dati.stoccato
    oggetto.scorta_minima = _scorta(dati.scorta_minima)
    oggetto.prezzo = _prezzo(dati.prezzo)
    oggetto.fornitore = dati.fornitore.strip() or None
    oggetto.note = dati.note.strip() or None
    oggetto.giacenza = dati.giacenza

    return RedirectResponse(f"/oggetti/{oggetto.id}", status_code=303)


@router.post("/oggetti/{oggetto_id}/elimina")
def elimina_oggetto(
    oggetto_id: int, richiesta: Request, sessione: Session = Depends(get_sessione)
):
    """Elimina solo se l'articolo non è ancora stato usato.

    Se ha giacenza o compare in una distinta, si preferisce disattivarlo:
    cancellarlo farebbe sparire pezzi di storia dello magazzino.
    """
    oggetto = _carica_oggetto(sessione, oggetto_id)

    if oggetto.giacenza != 0:
        raise HTTPException(400, "Impossibile eliminare: l'articolo ha giacenza.")
    if sessione.scalar(
        select(func.count()).select_from(Componente).where(Componente.figlio_id == oggetto_id)
    ):
        raise HTTPException(400, "Impossibile eliminare: l'articolo è usato in una distinta base.")
    if sessione.scalar(
        select(func.count()).select_from(Componente).where(Componente.padre_id == oggetto_id)
    ):
        raise HTTPException(400, "Impossibile eliminare: la sua distinta base contiene dei componenti.")

    sessione.delete(oggetto)
    return RedirectResponse("/oggetti", status_code=303)


# --- editor distinte base ---------------------------------------------------


@router.get("/oggetti/{oggetto_id}/distinta")
def editor_distinta(
    oggetto_id: int, richiesta: Request, sessione: Session = Depends(get_sessione)
):
    oggetto = _carica_oggetto(sessione, oggetto_id)
    _esige_assemblaggio(oggetto)
    return pagina(richiesta, "oggetti/distinta.html", {"oggetto": oggetto})


@router.get("/oggetti/{oggetto_id}/righe-distinta")
def righe_distinta(
    oggetto_id: int,
    richiesta: Request,
    sessione: Session = Depends(get_sessione),
    errore: str = Query(""),
):
    """Partial ricaricato via HTMX dopo ogni aggiunta o rimozione."""
    oggetto = _carica_oggetto(sessione, oggetto_id)
    return pagina(
        richiesta,
        "oggetti/_righe_distinta.html",
        {"oggetto": oggetto, "errore_distinta": errore},
    )


@router.get("/oggetti/{oggetto_id}/esplosione")
def esplosione(
    oggetto_id: int,
    richiesta: Request,
    quantita: int = Query(1, ge=1, le=1000),
    sessione: Session = Depends(get_sessione),
):
    oggetto = _carica_oggetto(sessione, oggetto_id)
    return pagina(
        richiesta,
        "oggetti/_esplosione.html",
        {"oggetto": oggetto, "esplosione": _albero(sessione, oggetto, quantita)},
    )


@router.get("/oggetti/{oggetto_id}/distinta/cerca")
def cerca_componenti(
    oggetto_id: int,
    richiesta: Request,
    q: str = Query("", max_length=100),
    sessione: Session = Depends(get_sessione),
):
    """Ricerca componenti candidati per la distinta (partial HTMX).

    Esclude l'assemblaggio stesso e ciò che già gli sta sotto: aggiungere
    un proprio antenato creerebbe un ciclo, e l'editor lo segnala già.
    """
    padre = _carica_oggetto(sessione, oggetto_id)
    _esige_assemblaggio(padre)

    testo = q.strip()
    stmt = select(Oggetto).where(Oggetto.attivo.is_(True), Oggetto.id != padre.id)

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
    gia_presenti = {c.figlio_id for c in padre.componenti}
    vietati = {o.id for o in candidati if contiene(sessione, o.id, padre.id)}

    return pagina(
        richiesta,
        "oggetti/_risultati_ricerca.html",
        {
            "padre": padre,
            "candidati": candidati,
            "gia_presenti": gia_presenti,
            "vietati": vietati,
            "testo": testo,
        },
    )


@router.post("/oggetti/{oggetto_id}/distinta/aggiungi")
def aggiungi_componente(
    oggetto_id: int,
    richiesta: Request,
    figlio_id: str = Form(...),
    quantita: int = Form(1, ge=1, le=10000),
    sessione: Session = Depends(get_sessione),
):
    padre = _carica_oggetto(sessione, oggetto_id)
    _esige_assemblaggio(padre)

    try:
        figlio_id_int = int(figlio_id)
    except (TypeError, ValueError):
        return _righe_con_errore(
            sessione, richiesta, padre, "Seleziona un componente dalla ricerca."
        )

    figlio = sessione.get(Oggetto, figlio_id_int)
    if figlio is None:
        return _righe_con_errore(sessione, richiesta, padre, "Componente non valido.")

    # Controllo cicli: è il punto in cui si impedisce che un assemblaggio
    # finisca dentro se stesso, direttamente o tramite un altro assemblaggio.
    if contiene(sessione, figlio.id, padre.id):
        catena = percorso_fino_a(sessione, figlio.id, padre.id) or []
        percorso_testo = " -> ".join(o.codice for o in catena)
        return _righe_con_errore(
            sessione,
            richiesta,
            padre,
            f"Aggiungere '{figlio.codice}' creerebbe un ciclo: {percorso_testo}.",
        )

    esistente = sessione.scalar(
        select(Componente).where(
            Componente.padre_id == padre.id, Componente.figlio_id == figlio.id
        )
    )
    if esistente is not None:
        # Non due righe identiche: si somma la quantità.
        esistente.quantita += quantita
    else:
        prossima = (
            sessione.scalar(
                select(func.max(Componente.posizione)).where(Componente.padre_id == padre.id)
            )
            or 0
        ) + 1
        sessione.add(
            Componente(
                padre_id=padre.id, figlio_id=figlio.id, quantita=quantita, posizione=prossima
            )
        )
    sessione.flush()

    # La collection componenti era già caricata (selectinload) quando l'oggetto
    # è stato letto. Senza invalidarla, il template che stiamo per rendere
    # mostrerebbe ancora la lista di prima e la riga appena aggiunta sembrerebbe
    # sparita: l'utente la aggiungerebbe due volte senza accorgersene.
    sessione.expire(padre, ["componenti"])

    return pagina(richiesta, "oggetti/_righe_distinta.html", {"oggetto": padre, "errore_distinta": ""})


@router.post("/oggetti/{oggetto_id}/distinta/rimuovi/{componente_id}")
def rimuovi_componente(
    oggetto_id: int,
    componente_id: int,
    richiesta: Request,
    sessione: Session = Depends(get_sessione),
):
    padre = _carica_oggetto(sessione, oggetto_id)
    _esige_assemblaggio(padre)
    sessione.delete(
        sessione.scalar(
            select(Componente).where(
                Componente.id == componente_id, Componente.padre_id == padre.id
            )
        )
    )
    sessione.flush()
    sessione.expire(padre, ["componenti"])
    return pagina(richiesta, "oggetti/_righe_distinta.html", {"oggetto": padre, "errore_distinta": ""})


@router.post("/oggetti/{oggetto_id}/distinta/quantità/{componente_id}")
def cambia_quantita_componente(
    oggetto_id: int,
    componente_id: int,
    richiesta: Request,
    quantita: int = Form(..., ge=1, le=10000),
    sessione: Session = Depends(get_sessione),
):
    padre = _carica_oggetto(sessione, oggetto_id)
    _esige_assemblaggio(padre)
    componente = sessione.scalar(
        select(Componente).where(
            Componente.id == componente_id, Componente.padre_id == padre.id
        )
    )
    if componente is not None:
        componente.quantita = quantita
        sessione.flush()
        sessione.expire(padre, ["componenti"])
    return pagina(richiesta, "oggetti/_righe_distinta.html", {"oggetto": padre, "errore_distinta": ""})


# --- stampe -----------------------------------------------------------------


@router.get("/oggetti/{oggetto_id}/distinta/stampa")
def stampa_distinta(
    oggetto_id: int,
    richiesta: Request,
    quantita: int = Query(1, ge=1, le=1000),
    sessione: Session = Depends(get_sessione),
):
    """Foglio di prelievo A4, da portare in magazzino."""
    oggetto = _carica_oggetto(sessione, oggetto_id)
    return pagina(
        richiesta,
        "stampa/distinta.html",
        {
            "oggetto": oggetto,
            "esplosione": _albero(sessione, oggetto, quantita),
            "quantita": quantita,
            "azienda": impostazioni.nome_azienda,
            "data": date.today().strftime("%d/%m/%Y"),
        },
    )


# --- helper -----------------------------------------------------------------


def _carica_oggetto(sessione: Session, oggetto_id: int) -> Oggetto:
    oggetto = sessione.scalar(
        select(Oggetto)
        .where(Oggetto.id == oggetto_id)
        .options(selectinload(Oggetto.componenti).selectinload(Componente.figlio))
    )
    if oggetto is None:
        raise HTTPException(404, "Articolo non trovato.")
    return oggetto


def _esige_assemblaggio(oggetto: Oggetto) -> None:
    if not oggetto.e_assemblaggio:
        raise HTTPException(400, "Solo gli assemblaggi hanno una distinta base.")


def _albero(sessione: Session, oggetto: Oggetto, quantita: int = 1) -> RigaAlbero | None:
    try:
        return costruisci_albero(sessione, oggetto, quantita)
    except CicloInDistinta:
        return None


def _righe_con_errore(
    sessione: Session, richiesta: Request, padre: Oggetto, messaggio: str
):
    return pagina(
        richiesta,
        "oggetti/_righe_distinta.html",
        {"oggetto": padre, "errore_distinta": messaggio},
    )


def _da_oggetto(oggetto: Oggetto) -> DatiOggetto:
    return DatiOggetto(
        codice=oggetto.codice,
        descrizione=oggetto.descrizione,
        tipo=oggetto.tipo.value,
        barcode=oggetto.barcode or "",
        descrizione_lunga=oggetto.descrizione_lunga or "",
        stoccato=oggetto.stoccato,
        scorta_minima="" if oggetto.scorta_minima is None else str(oggetto.scorta_minima),
        prezzo="" if oggetto.prezzo is None else str(oggetto.prezzo),
        fornitore=oggetto.fornitore or "",
        note=oggetto.note or "",
        giacenza=oggetto.giacenza,
    )


def _scorta(valore: str) -> int | None:
    valore = valore.strip()
    return int(valore) if valore else None


def _prezzo(valore: str) -> float | None:
    valore = valore.strip().replace(",", ".")
    if not valore:
        return None
    return float(valore)


def _valida(dati: DatiOggetto, sessione: Session, *, ignora_id: int | None = None) -> dict[str, str]:
    errori: dict[str, str] = {}
    codice = dati.codice.strip()
    descrizione = dati.descrizione.strip()
    barcode = dati.barcode.strip()

    if not codice:
        errori["codice"] = "Il codice è obbligatorio."
    elif len(codice) > 64:
        errori["codice"] = "Il codice è troppo lungo (massimo 64 caratteri)."
    elif sessione.scalar(
        select(Oggetto).where(Oggetto.codice == codice, Oggetto.id != ignora_id)
    ):
        errori["codice"] = "Esiste già un articolo con questo codice."

    if not descrizione:
        errori["descrizione"] = "La descrizione è obbligatoria."
    elif len(descrizione) > 255:
        errori["descrizione"] = "La descrizione è troppo lunga (massimo 255 caratteri)."

    if barcode:
        if len(barcode) > 128:
            errori["barcode"] = "Il codice a barre è troppo lungo."
        elif sessione.scalar(
            select(Oggetto).where(Oggetto.barcode == barcode, Oggetto.id != ignora_id)
        ):
            errori["barcode"] = "Questo codice a barre è già assegnato a un altro articolo."

    if dati.scorta_minima.strip():
        try:
            if int(dati.scorta_minima.strip()) < 0:
                raise ValueError
        except ValueError:
            errori["scorta_minima"] = "La scorta minima deve essere un numero intero positivo."

    if dati.prezzo.strip():
        try:
            if float(dati.prezzo.strip().replace(",", ".")) < 0:
                raise ValueError
        except ValueError:
            errori["prezzo"] = "Il prezzo deve essere un numero positivo."

    if dati.fornitore.strip() and len(dati.fornitore.strip()) > 255:
        errori["fornitore"] = "Il fornitore è troppo lungo (massimo 255 caratteri)."

    if dati.giacenza < 0:
        errori["giacenza"] = "La giacenza non puo' essere negativa."

    return errori