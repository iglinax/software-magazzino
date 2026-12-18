"""Punto d'ingresso dell'applicazione.

La dashboard risponde su '/' ed e' definita in routes/report.py: non va
registrata anche qui, altrimenti due rotte sullo stesso indirizzo e
complicano il debug di un comportamento che sembra solo.
"""

from __future__ import annotations

import mimetypes

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import BASE_DIR, impostazioni

# Su alcune versioni di Python (es. 3.12 su Windows) il registro dei
# tipi MIME non conosce i font woff2 e StaticFiles li servirebbe come
# application/octet-stream: lo dichiariamo noi, uguale ovunque.
mimetypes.add_type("font/woff2", ".woff2")
from app.routes import api, diagnostica, macchine, movimenti, oggetti, report

app = FastAPI(title=impostazioni.nome_app, docs_url=None, redoc_url=None)

app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "app" / "static"),
    name="static",
)

app.include_router(api.router)
app.include_router(oggetti.router)
app.include_router(macchine.router)
app.include_router(diagnostica.router)
app.include_router(movimenti.router)
app.include_router(report.router)