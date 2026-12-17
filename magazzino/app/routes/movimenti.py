"""Schermata di movimento: carico, scarico e montaggio.

E' la pagina che il magazziniere usa tutto il giorno. Le scelte che la
rendono utilizzabile in magazzino, e non solo corretta:

- il carrello sta **nel browser** e non sul server: e' una lista di pochi
  articoli, e cosi' resta vivo anche se la rete saltella un istante;
- ogni modifica ricalcola l'anteprima chiedendolo al server, che e' l'unico
  che conosce giacenze e distinte;
- lo scanner resta aperto: si preleva un pezzo dopo l'altro senza toccare
  lo schermo.
"""

from __future__ import annotations

import json
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import impostazioni
from app.database import get_sessione
from app.modelli import (
    CausaleCarico,
    Movimento,
    MovimentoRiga,
    Oggetto,
    OrigineMovimento,
    TipoMovimento,
)
from app.servizi.idempotenza import Esito as EsitoIdempotenza
from app.servizi.idempotenza import registro as idempotenze
from app.servizi.movimenti import (
    ErroreMovimento,
    GiacenzaNegativa,
    RigaRichiesta,
    esegui,
)
from app.templates import pagina

router = APIRouter()

TIPI_PAGINA = {
    "carico": TipoMovimento.CARICO,
    "scarico": TipoMovimento.SCARICO,
    "montaggio": TipoMovimento.MONTAGGIO,
}

COLORI_TIPO = {
    TipoMovimento.CARICO: "positivo",
    TipoMovimento.SCARICO: "negativo",
    TipoMovimento.MONTAGGIO: "neutro",
}


class RigaCarrello(BaseModel):
    oggetto_id: int
    quantita: int = Field(ge=1, le=10000)


class Carrello(BaseModel):
    """Il carrello, serializzato nel campo `righe` del form."""

    righe: list[RigaCarrello] = Field(default_factory=list)


# --- pagina -----------------------------------------------------------------


@router.get("/movimenti", include_in_schema=False)
@router.get("/movimenti/{tipo_pagina}", include_in_schema=False)
def schermata(
    richiesta: Request,
    tipo_pagina: str = "scarico",
    sessione: Session = Depends(get_sessione),
):
    tipo = TIPI_PAGINA.get(tipo_pagina)
    if tipo is None:
        return RedirectResponse("/movimenti/scarico", status_code=303)

    return pagina(
        richiesta,
        "movimenti/schermata.html",
        {
            "tipo_pagina": tipo_pagina,
            "tipo": tipo,
            "colore": COLORI_TIPO[tipo],
        },
    )


# --- anteprima --------------------------------------------------------------


@router.post("/movimenti/anteprima", include_in_schema=False)
def anteprima(
    richiesta: Request,
    tipo_pagina: str = Form("scarico"),
    righe: str = Form(""),
    sessione: Session = Depends(get_sessione),
):
    """Cosa succedera' se si conferma: pezzi scalati, giacenze, blocchi.

    Non scrive niente. Serve a evitare il movimento a tentoni, che in
    magazzino significa mettere giù un pezzo per caso.
    """
    tipo = TIPI_PAGINA.get(tipo_pagina)
    if tipo is None:
        raise HTTPException(400, "Tipo di movimento sconosciuto.")

    carrello = _leggi_carrello(righe)
    analisi_ = analizza(sessione, tipo, carrello)

    return pagina(
        richiesta,
        "movimenti/_anteprima.html",
        {
            "tipo": tipo,
            "colore": COLORI_TIPO[tipo],
            "analisi": analisi_,
            # il blocco parla di PEZZI, non di assemblaggi: servono i nomi
            "nomi": _nomi(sessione, analisi_["problemi"]),
        },
    )


# --- conferma ---------------------------------------------------------------


def _esito_movimento(richiesta: Request, tipo: TipoMovimento, risultato) -> Response:
    return pagina(
        richiesta,
        "movimenti/_esito.html",
        {"risultato": risultato, "tipo": tipo},
    )


@router.post("/movimenti/conferma", include_in_schema=False)
def conferma(
    richiesta: Request,
    tipo_pagina: str = Form("scarico"),
    righe: str = Form(""),
    causale: str = Form("ARRIVO_MERCE"),
    riferimento: str = Form(""),
    note: str = Form(""),
    forzato: bool = Form(False),
    chiave: str = Form(""),
    sessione: Session = Depends(get_sessione),
):
    tipo = TIPI_PAGINA.get(tipo_pagina)
    if tipo is None:
        raise HTTPException(400, "Tipo di movimento sconosciuto.")

    carrello = _leggi_carrello(righe)
    if not carrello:
        return pagina(
            richiesta,
            "movimenti/_errore.html",
            {"messaggio": "Non c'e' niente da registrare: aggiungi almeno un articolo."},
            stato=400,
        )

    # La chiave arriva dal browser e identifica un singolo tentativo di
    # conferma: due clic ravvicinati o un nuovo invio dopo un errore di rete
    # devono produrre un solo movimento.
    chiave = (chiave or "").strip()
    if len(chiave) > 128:
        chiave = ""

    if chiave:
        stato, gia_registrato = idempotenze.avvia(chiave)
        if stato == "esistente" and gia_registrato is not None:
            return _esito_movimento(richiesta, tipo, gia_registrato)
        if stato == "in_corso":
            return pagina(
                richiesta,
                "movimenti/_errore.html",
                {
                    "messaggio": (
                        "Questa registrazione e' gia' in corso. Attendi qualche "
                        "secondo e ricarica la pagina."
                    )
                },
                stato=409,
            )

    try:
        risultato = esegui(
            sessione,
            tipo,
            [RigaRichiesta(r.oggetto_id, r.quantita) for r in carrello],
            causale=_causale(tipo, causale),
            riferimento=riferimento,
            note=note,
            origine=OrigineMovimento.SCAN,
            forzato=forzato,
        )
        # Il commit esplicito serve prima di ricordare la chiave: se il
        # salvataggio fallisce, la chiave non deve risultare completata.
        sessione.commit()
    except GiacenzaNegativa as errore:
        idempotenze.libera(chiave)
        return pagina(
            richiesta,
            "movimenti/_errore.html",
            {
                "messaggio": str(errore),
                "problemi": errore.problemi,
                "nomi": _nomi(sessione, errore.problemi),
            },
            stato=409,
        )
    except ErroreMovimento as errore:
        idempotenze.libera(chiave)
        return pagina(
            richiesta, "movimenti/_errore.html", {"messaggio": str(errore)}, stato=400
        )
    except Exception:
        idempotenze.libera(chiave)
        raise

    if chiave:
        idempotenze.completa(
            chiave,
            EsitoIdempotenza(
                movimento_id=risultato.movimento_id,
                forzato=risultato.forzato,
            ),
        )

    return _esito_movimento(richiesta, tipo, risultato)


# --- storico ----------------------------------------------------------------


@router.get("/storico", include_in_schema=False)
def storico(
    richiesta: Request,
    data_da: str = "",
    data_a: str = "",
    oggetto: str = "",
    tipo: str = "",
    sessione: Session = Depends(get_sessione),
):
    stmt = (
        select(Movimento)
        .options(
            selectinload(Movimento.righe).selectinload(MovimentoRiga.oggetto)
        )
        .order_by(Movimento.data.desc(), Movimento.id.desc())
    )

    if data_da:
        stmt = stmt.where(Movimento.data >= _data(data_da))
    if data_a:
        stmt = stmt.where(Movimento.data <= _data(data_a, fine=True))
    if tipo:
        stmt = stmt.where(Movimento.tipo == TipoMovimento(tipo))
    if oggetto:
        # Il magazziniere conosce il codice (AssFan1), non l'id numerico.
        stmt = stmt.where(
            Movimento.righe.any(
                MovimentoRiga.oggetto.has(Oggetto.codice.ilike(oggetto.strip()))
            )
        )

    movimenti = list(sessione.scalars(stmt.limit(500)))

    filtri = {"data_da": data_da, "data_a": data_a, "oggetto": oggetto, "tipo": tipo}
    filtri_query = urlencode({k: v for k, v in filtri.items() if v})

    return pagina(
        richiesta,
        "movimenti/storico.html",
        {
            "movimenti": movimenti,
            "filtri": filtri,
            "filtri_query": filtri_query,
        },
    )


@router.post("/movimenti/{movimento_id}/storna", include_in_schema=False)
def storna(
    movimento_id: int,
    richiesta: Request,
    sessione: Session = Depends(get_sessione),
):
    from app.servizi.movimenti import storna as esegui_storno

    try:
        risultato = esegui_storno(sessione, movimento_id)
    except ErroreMovimento as errore:
        raise HTTPException(400, str(errore)) from errore

    return pagina(
        richiesta,
        "movimenti/_esito_storno.html",
        {"movimento_id": risultato.movimento_id, "annullato": movimento_id},
    )


@router.post("/movimenti/{movimento_id}/rimuovi-forzatura", include_in_schema=False)
def rimuovi_forzatura(
    movimento_id: int,
    richiesta: Request,
    sessione: Session = Depends(get_sessione),
):
    movimento = sessione.get(Movimento, movimento_id)
    if movimento is None:
        raise HTTPException(404, "Movimento non trovato.")
    movimento.forzato = False
    sessione.flush()
    return RedirectResponse("/storico", status_code=303)


@router.get("/storico/stampa", include_in_schema=False)
def stampa_storico(
    richiesta: Request,
    data_da: str = "",
    data_a: str = "",
    tipo: str = "",
    sessione: Session = Depends(get_sessione),
):
    """Storico su carta, con il dettaglio delle righe di effetto."""
    from datetime import date, datetime as dt

    stmt = (
        select(Movimento)
        .options(selectinload(Movimento.righe).selectinload(MovimentoRiga.oggetto))
        .order_by(Movimento.data.desc())
    )
    if data_da:
        stmt = stmt.where(Movimento.data >= _data(data_da))
    if data_a:
        stmt = stmt.where(Movimento.data <= _data(data_a, fine=True))
    if tipo:
        stmt = stmt.where(Movimento.tipo == TipoMovimento(tipo))

    return pagina(
        richiesta,
        "movimenti/storico_stampa.html",
        {
            "movimenti": list(sessione.scalars(stmt.limit(300))),
            "data": date.today().strftime("%d/%m/%Y"),
            "azienda": impostazioni.nome_azienda,
            "periodo": f"{data_da or 'inizio'} - {data_a or 'oggi'}",
        },
    )


# --- aiuto interno ----------------------------------------------------------


def _leggi_carrello(righe: str) -> list[RigaCarrello]:
    if not righe.strip():
        return []
    try:
        dati = json.loads(righe)
    except json.JSONDecodeError as errore:
        raise HTTPException(400, "Carrello non valido.") from errore
    if not isinstance(dati, list):
        raise HTTPException(400, "Carrello non valido.")
    try:
        return [RigaCarrello(**riga) for riga in dati]
    except (TypeError, ValueError) as errore:
        raise HTTPException(400, "Carrello non valido.") from errore


def _causale(tipo: TipoMovimento, valore: str) -> CausaleCarico | None:
    if tipo is not TipoMovimento.CARICO:
        return None
    try:
        return CausaleCarico(valore)
    except ValueError:
        return CausaleCarico.ARRIVO_MERCE


def _data(valore: str, fine: bool = False):
    from datetime import date, datetime

    try:
        giorno = date.fromisoformat(valore)
    except ValueError:
        raise HTTPException(400, f"Data non valida: {valore}") from None
    return datetime.combine(giorno, datetime.max.time() if fine else datetime.min.time())


def analizza(sessione: Session, tipo: TipoMovimento, righe: list[RigaCarrello]) -> dict:
    """Simula il movimento e restituisce tutto quello che serve a schermo.

    Non scrive niente: e' la stessa logica del movimento vero, applicata a
    scopo di lettura. Se un giorno i due divergessero, la conferma
    mostrerebbe una cosa e ne farebbe un'altra: qui si riusa il codice di
    `movimenti.py` per costruire gli effetti.
    """
    from app.servizi import movimenti as mv

    if not righe:
        return {"righe": [], "problemi": [], "eseguibile": True, "totale_pezzi": 0}

    richieste = [mv.RigaRichiesta(r.oggetto_id, r.quantita) for r in righe]

    try:
        if tipo is TipoMovimento.CARICO:
            effetti = mv.effetti_carico(sessione, richieste)
        elif tipo is TipoMovimento.SCARICO:
            effetti = mv.effetti_scarico(sessione, richieste)
        else:
            effetti = mv.effetti_montaggio(sessione, richieste)
    except ErroreMovimento as errore:
        return {
            "righe": [],
            "problemi": [],
            "eseguibile": False,
            "errore": str(errore),
            "totale_pezzi": 0,
        }

    problemi = mv.problemi_disponibilita(sessione, effetti)

    gia = {
        o.id: o
        for o in sessione.scalars(
            select(Oggetto).where(Oggetto.id.in_([e.oggetto_id for e in effetti]))
        )
    }
    richieste_per_id = {r.oggetto_id: r for r in righe}

    righe_anteprima = []
    for effetto in effetti:
        oggetto = gia[effetto.oggetto_id]
        righe_anteprima.append(
            {
                "oggetto": oggetto,
                "quantita": effetto.quantita,
                "giacenza": oggetto.giacenza,
                "dopo": oggetto.giacenza + effetto.quantita,
                "richiesta": richieste_per_id.get(effetto.richiesta_oggetto_id),
                "esplosione": effetto.richiesta_oggetto_id != effetto.oggetto_id,
            }
        )

    # raggruppa gli effetti quando lo stesso pezzo compare piu' volte
    unici: dict[int, dict] = {}
    for riga in righe_anteprima:
        chiave = riga["oggetto"].id
        if chiave in unici:
            unici[chiave]["quantita"] += riga["quantita"]
            unici[chiave]["dopo"] += riga["quantita"]
        else:
            riga["richiesta_codice"] = (
                riga["richiesta"].oggetto_id
                if riga["richiesta"]
                else riga["oggetto"].id
            )
            unici[chiave] = riga

    # il codice del pezzo da cui scende l'effetto serve al template per
    # dire "questo pezzo viene da TEL-1"
    codici = {
        o.id: o.codice
        for o in sessione.scalars(
            select(Oggetto).where(
                Oggetto.id.in_(
                    [r["richiesta"].oggetto_id for r in righe_anteprima if r["richiesta"]]
                )
            )
        )
    }
    for riga in unici.values():
        riga["richiesta_codice"] = codici.get(riga["richiesta_codice"], "")

    return {
        "righe": list(unici.values()),
        "problemi": problemi,
        "eseguibile": not problemi,
        "totale_pezzi": sum(abs(r["quantita"]) for r in unici.values()),
    }


def _nomi(sessione: Session, problemi) -> dict[int, str]:
    """Codice e descrizione dei pezzi citati in un blocco.

    Il blocco parla sempre di PEZZI: se dice "manca TEL-1" il magazziniere non
    sa che cosa cercare.
    """
    if not problemi:
        return {}
    ids = [p.oggetto_id for p in problemi]
    return {
        o.id: f"{o.codice} — {o.descrizione}"
        for o in sessione.scalars(select(Oggetto).where(Oggetto.id.in_(ids)))
    }
