#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Avvia il server in un thread, per una verifica senza intervento umano.

Serve in sviluppo e in collaudo: colpisce lo stesso stack che usa il
telefono (HTTPS, uvicorn, rotte reali) ma si avvia e si chiude da solo,
senza lasciare un processo vivo sulla macchina.

Uso:
    python script/servizio_verifica.py            (avvia, prova, chiude)
    python script/servizio_verifica.py --resta    (lo lascia acceso)
"""

from __future__ import annotations

import argparse
import sys
import threading
import time
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import impostazioni  # noqa: E402


def avvia() -> uvicorn.Server:
    """Crea il server uvicorn pronto ma non ancora in ascolto."""
    from app.database import crea_tutte_le_tabelle

    crea_tutte_le_tabelle()

    configurazione = uvicorn.Config(
        "app.main:app",
        host="127.0.0.1",
        port=impostazioni.porta,
        ssl_certfile=(
            str(impostazioni.certificato_assoluto) if impostazioni.usa_https else None
        ),
        ssl_keyfile=(
            str(impostazioni.chiave_assoluta) if impostazioni.usa_https else None
        ),
        log_level="warning",
    )
    return uvicorn.Server(configurazione)


def aspetta(servizio: uvicorn.Server, secondi: float = 20.0) -> bool:
    scadenza = time.time() + secondi
    while time.time() < scadenza:
        if getattr(servizio, "started", False):
            return True
        time.sleep(0.1)
    return False


def protocollo() -> str:
    return "https" if impostazioni.usa_https else "http"


def base_url() -> str:
    return f"{protocollo()}://127.0.0.1:{impostazioni.porta}"


def main() -> int:
    analizzatore = argparse.ArgumentParser()
    analizzatore.add_argument(
        "--resta", action="store_true", help="lascia il server acceso e non esce"
    )
    opzioni = analizzatore.parse_args()

    servizio = avvia()
    threading.Thread(target=servizio.run, daemon=True).start()

    if not aspetta(servizio):
        print("Il server non e' partito.")
        return 1

    print(f"Server in ascolto su {base_url()}\n")

    if opzioni.resta:
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        return 0

    # la verifica funzionale parla con https://localhost:<porta>, che e'
    # esattamente l'indirizzo su cui questo server e' in ascolto
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import verifica_funzionale  # noqa: F401  (la verifica gira all'import)
    except SystemExit as uscita:
        esito = int(uscita.code or 0)
    else:
        esito = 0

    servizio.should_exit = True
    time.sleep(0.5)
    return esito


if __name__ == "__main__":
    raise SystemExit(main())