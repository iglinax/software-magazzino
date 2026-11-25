"""Dashboard, report giacenze e piccoli strumenti di manutenzione."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.config import impostazioni
from app.database import get_sessione
from app.modelli import Movimento, MovimentoRiga, Oggetto, TipoMovimento, TipoOggetto
from app.servizi.distinte import CicloInDistinta, disponibilita_bulk
from app.servizi.movimenti import ricalcola_giacenze
from app.templates import pagina

router = APIRouter()


@router.get("/", include_in_schema=False)
def dashboard(richiesta: Request, sessione: Session = Depends(get_sessione)):
    oggi = datetime.combine(date.today(), datetime.min.time())

    artisti = sessione.scalar(select(func.count()).select_from(Oggetto)) or 0
    movimenti_oggi = sessione.scalar(
        select(func.count()).select_from(Movimento).where(Movimento.data >= oggi)
    ) or 0
    forzati_oggi = sessione.scalar(
        select(func.count())
        .select_from(Movimento)
        .where(Movimento.data >= oggi, Movimento.forzato.is_(True))
    ) or 0
    in_magazzino = sessione.scalar(
        select(func.coalesce(func.sum(Oggetto.giacenza), 0)).where(Oggetto.attivo.is_(True))
    ) or 0

    ultimi = list(
        sessione.scalars(
            select(Movimento)
            .options(selectinload(Movimento.righe).selectinload(MovimentoRiga.oggetto))
            .order_by(Movimento.data.desc(), Movimento.id.desc())
            .limit(8)
        )
    )

    return pagina(
        richiesta,
        "dashboard.html",
        {
            "statistiche": {
                "artisti": artisti,
                "movimenti_oggi": movimenti_oggi,
                "forzati_oggi": forzati_oggi,
                "in_magazzino": in_magazzino,
            },
            "ultimi": ultimi,
            "allarmi": _allarmi(sessione, oggi),
        },
    )


def _allarmi(sessione: Session, oggi: datetime) -> list[dict]:
    """Le cose che non vanno e che non si risolvono da sole.

    Solo allarmi che richiedono una decisione: un pezzo sotto scorta e' un
    segnale, ma non e' un errore e non deve urlare in cima alla pagina.
    """
    gruppi: list[dict] = []

    # 1. movimenti forzati recenti: un errore che qualcuno ha scelto di ignorare
    forzati = list(
        sessione.scalars(
            select(Movimento)
            .where(Movimento.forzato.is_(True), Movimento.storna_di.is_(None))
            .order_by(Movimento.data.desc())
            .limit(10)
        )
    )
    if forzati:
        gruppi.append(
            {
                "tipo": "errore",
                "titolo": f"{len(forzati)} movimenti registrati in forzatura",
                "voci": [
                    {
                        "testo": f"n. {m.id} del {m.data.strftime('%d/%m/%Y %H:%M')} — {m.etichetta_tipo}",
                        "url": "/storico",
                    }
                    for m in forzati
                ],
            }
        )

    # 2. assemblaggi fantasma non disponibili: non si puo' promettere nulla
    fantasmi = list(
        sessione.scalars(
            select(Oggetto).where(
                Oggetto.tipo == TipoOggetto.ASSEMBLAGGIO, Oggetto.stoccato.is_(False)
            )
        )
    )
    if fantasmi:
        disponibili = _disponibilita_sicura(sessione, fantasmi)
        mancanti = [
            o for o in fantasmi if disponibili.get(o.id, 0) <= 0 and o.attivo
        ]
        if mancanti:
            gruppi.append(
                {
                    "tipo": "errore",
                    "titolo": f"{len(mancanti)} assemblaggi non disponibili",
                    "voci": [
                        {
                            "testo": _motivo(sessione, o, disponibili.get(o.id, 0)),
                            "url": f"/oggetti/{o.id}",
                        }
                        for o in mancanti[:10]
                    ],
                }
            )

    # 3. sotto scorta minima: segnale, non errore
    sotto = list(
        sessione.scalars(
            select(Oggetto).where(
                Oggetto.attivo.is_(True),
                Oggetto.scorta_minima.is_not(None),
                Oggetto.giacenza <= Oggetto.scorta_minima,
            )
        )
    )
    if sotto:
        gruppi.append(
            {
                "tipo": "info",
                "titolo": f"{len(sotto)} articoli sotto scorta minima",
                "voci": [
                    {
                        "testo": f"{o.codice} — {o.descrizione} (gia' {o.giacenza}, minimo {o.scorta_minima})",
                        "url": f"/oggetti/{o.id}",
                    }
                    for o in sotto[:10]
                ],
            }
        )

    # 4. articoli senza codice a barre: si potrebbero scansionare
    senza = sessione.scalar(
        select(func.count())
        .select_from(Oggetto)
        .where(Oggetto.attivo.is_(True), Oggetto.barcode.is_(None))
    ) or 0
    if senza:
        gruppi.append(
            {
                "tipo": "info",
                "titolo": f"{senza} articoli senza codice a barre",
                "voci": [
                    {"testo": "Si possono comunque scegliere a mano, ma non si scansionano.",
                     "url": "/oggetti"}
                ],
            }
        )

    return gruppi


def _disponibilita_sicura(sessione: Session, oggetti: list[Oggetto]) -> dict[int, int]:
    try:
        quantita = disponibilita_bulk(sessione, oggetti)
    except CicloInDistinta:
        return {o.id: 0 for o in oggetti}
    return {k: v.quantita for k, v in quantita.items()}


def _motivo(sessione: Session, oggetto: Oggetto, quantita: int) -> str:
    from app.servizi.distinte import disponibilita

    try:
        disp = disponibilita(sessione, oggetto)
    except CicloInDistinta:
        return f"{oggetto.codice} — distinta con ciclo"

    if disp.limitante is not None:
        return f"{oggetto.codice} — manca {disp.limitante.codice}"
    return f"{oggetto.codice} — distinta vuota"


# --- report giacenze --------------------------------------------------------


@router.get("/report/giacenze", include_in_schema=False)
def report_giacenze(
    richiesta: Request,
    solo_attivi: bool = True,
    sessione: Session = Depends(get_sessione),
):
    stmt = select(Oggetto).order_by(Oggetto.codice)
    if solo_attivi:
        stmt = stmt.where(Oggetto.attivo.is_(True))

    oggetti = list(sessione.scalars(stmt))
    disponibilita = disponibilita_bulk(sessione, oggetti)

    return pagina(
        richiesta,
        "report/giacenze.html",
        {
            "oggetti": oggetti,
            "disponibilita": disponibilita,
            "data": date.today().strftime("%d/%m/%Y"),
            "azienda": impostazioni.nome_azienda,
            "solo_attivi": solo_attivi,
        },
    )


@router.get("/report/giacenze/stampa", include_in_schema=False)
def report_giacenze_stampa(
    richiesta: Request, sessione: Session = Depends(get_sessione)
):
    """Foglio A4 da portare in magazzino durante l'inventario."""
    oggetti = list(sessione.scalars(select(Oggetto).where(Oggetto.attivo.is_(True))))
    return pagina(
        richiesta,
        "report/giacenze_stampa.html",
        {
            "oggetti": oggetti,
            "disponibilita": disponibilita_bulk(sessione, oggetti),
            "data": date.today().strftime("%d/%m/%Y"),
            "azienda": impostazioni.nome_azienda,
        },
    )


@router.get("/report/giacenze.csv", include_in_schema=False)
def report_giacenze_csv(
    richiesta: Request,
    solo_attivi: bool = True,
    sessione: Session = Depends(get_sessione),
):
    """Export CSV: il file da mandare a chi chiede il punto di giacenza."""
    stmt = select(Oggetto).order_by(Oggetto.codice)
    if solo_attivi:
        stmt = stmt.where(Oggetto.attivo.is_(True))

    oggetti = list(sessione.scalars(stmt))
    disponibilita = disponibilita_bulk(sessione, oggetti)

    righe = ["codice;descrizione;tipo;barcode;giacenza;disponibilita;componente_limitante;prezzo"]
    for oggetto in oggetti:
        disp = disponibilita.get(oggetto.id)
        righe.append(
            ";".join(
            [
                _csv(oggetto.codice),
                _csv(oggetto.descrizione),
                _csv(oggetto.etichetta_tipo),
                _csv(oggetto.barcode or ""),
                str(oggetto.giacenza),
                str(disp.quantita if disp else ""),
                _csv(disp.limitante.codice if disp and disp.limitante else ""),
                 "" if oggetto.prezzo is None else str(oggetto.prezzo),
            ]
            )
        )

    return PlainTextResponse(
        "\r\n".join(righe),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="giacenze.csv"'},
    )


def _csv(valore: str) -> str:
    """Il CSV si apre spesso in Excel: separatore ";" e protezione dei campi."""
    if '"' in valore:
        valore = valore.replace('"', '""')
    return '"' + valore + '"'


# --- manutenzione -----------------------------------------------------------


@router.post("/manutenzione/ricalcola", include_in_schema=False)
def ricalcola(richiesta: Request, sessione: Session = Depends(get_sessione)):
    """Ricostruisce le giacenze dal registro.

    Serve solo se qualcuno ha toccato il database a mano: il registro e' la
    verita' e questa funzione rimette in linea il valore materializzato.
    """
    giacenze = ricalcola_giacenze(sessione)
    return pagina(
        richiesta,
        "manutenzione_risultato.html",
        {
            "aggiornate": sum(1 for v in giacenze.values() if v != 0),
            "totale": len(giacenze),
        },
    )
