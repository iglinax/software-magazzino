"""Pagina di diagnosi: verifica la catena fotocamera sul dispositivo reale.

Non fa parte del programma di magazzino. Serve a una cosa sola: accertarsi,
prima di costruirci sopra, che HTTPS, il permesso fotocamera e il lettore di
codici funzionino davvero sul telefono e sul PC che verranno usati.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from app.config import impostazioni
from app.templates import pagina

router = APIRouter()


@router.get("/diagnostica")
def diagnostica(richiesta: Request):
    return pagina(
        richiesta,
        "diagnostica.html",
        {
            "https": impostazioni.usa_https,
            "certificato": (
                str(impostazioni.certificato_assoluto.name)
                if impostazioni.usa_https
                else "nessuno"
            ),
        },
    )


@router.get("/diagnostica/esci")
def esci_da_diagnostica():
    return RedirectResponse("/oggetti", status_code=303)