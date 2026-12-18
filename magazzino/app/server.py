r"""
Avvio del server.

Uso normale (produzione sul PC aziendale):
    script\avvia_server.bat

In sviluppo:
    .venv\Scripts\python -m app.server
"""

from __future__ import annotations

import os
import socket
import sys
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import impostazioni  # noqa: E402
from app.database import crea_tutte_le_tabelle  # noqa: E402

HOST = "0.0.0.0"  # raggiungibile dagli altri dispositivi della rete


def ip_locale() -> str:
    """Scopre l'indirizzo IP di questo PC sulla rete locale.

    Non è il metodo definitivo (apre e chiude un socket verso Internet), ma
    basta per stampare l'indirizzo da digitare sul telefono. Se il PC è
    offline, in assenza di connessione, si cade sull'indirizzo di loopback.
    """
    candidato = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        candidato.connect(("8.8.8.8", 80))
        return candidato.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        candidato.close()


def _protocollo() -> tuple[str | None, str | None]:
    if impostazioni.usa_https:
        return str(impostazioni.certificato_assoluto), str(impostazioni.chiave_assoluta)
    return None, None


def messaggio_avvio() -> str:
    indirizzo = ip_locale()
    porta = impostazioni.porta
    if impostazioni.usa_https:
        return f"""
  Gestione Magazzino in ascolto su

      https://{indirizzo}:{porta}      <- da digitare sul telefono
      https://localhost:{porta}         <- da aprire sul PC

  Fotocamera Android: ATTIVA (server HTTPS con certificato locale)

  Per fermare il server: chiudi questa finestra.
"""
    return f"""
  Gestione Magazzino in ascolto su

      http://{indirizzo}:{porta}       <- da digitare sul telefono
      http://localhost:{porta}

  ATTENZIONE: senza HTTPS la fotocamera del telefono NON funziona.
  Vedi deploy\\ISTRUZIONI_PC_AZIENDALE.md, sezione "Certificati".

  Per fermare il server: chiudi questa finestra.
"""


def _assicura_flussi_output() -> None:
    """Con pythonw.exe (avvio senza finestra) stdout e stderr sono None.

    Uvicorn in quel caso va in errore gia' durante la configurazione del
    logging (`sys.stdout.isatty()`). Li mandiamo a os.devnull: il server
    parte nascosto senza perdere altro, e con python.exe normale non cambia
    nulla perche' i flussi esistono gia'.
    """
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8", errors="replace")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8", errors="replace")


def main() -> int:
    _assicura_flussi_output()
    crea_tutte_le_tabelle()

    certificato, chiave = _protocollo()
    print(messaggio_avvio())

    uvicorn.run(
        "app.main:app",
        host=impostazioni.host,
        port=impostazioni.porta,
        ssl_certfile=certificato,
        ssl_keyfile=chiave,
        log_level="info",
        access_log=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())