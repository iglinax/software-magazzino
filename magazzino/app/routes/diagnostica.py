"""Pagina di diagnosi e strumenti power-user.

La pagina e' protetta da password se si sceglie di impostarne una. La password
non e' hardcoded nel repository: si sceglie dalla pagina e viene salvato solo
un hash PBKDF2 in un file locale non versionato. Senza password impostata la
pagina resta accessibile.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import text

from app.config import BASE_DIR, impostazioni
from app.database import Base, SessionLocale, engine, get_sessione, crea_tutte_le_tabelle
from app.servizi.movimenti import ricalcola_giacenze
from app.templates import pagina

router = APIRouter()

# Token di sessione in memoria (un solo processo server).
_sessioni_valide: set[str] = set()


def _hash_password_atteso() -> str | None:
    """Legge 'salt_b64:hash_b64' dal file locale, oppure None."""
    percorso = impostazioni.diagnostica_password_file_assoluto
    if not percorso.is_file():
        return None
    try:
        dati = json.loads(percorso.read_text(encoding="utf-8"))
        salt_b64 = dati["salt_b64"]
        hash_b64 = dati["hash_b64"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not salt_b64 or not hash_b64:
        return None
    return f"{salt_b64}:{hash_b64}"


def _password_impostata() -> bool:
    return _hash_password_atteso() is not None


def _verifica_password(password: str) -> bool:
    valore = _hash_password_atteso()
    if not valore:
        return False
    try:
        salt_b64, hash_b64 = valore.split(":", 1)
        salt = base64.b64decode(salt_b64)
        atteso = base64.b64decode(hash_b64)
    except (ValueError, Exception):
        return False
    calcolato = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200000)
    return secrets.compare_digest(calcolato, atteso)


def _autenticato(richiesta: Request) -> bool:
    if not _password_impostata():
        return True
    token = richiesta.cookies.get("diag_token")
    return bool(token and token in _sessioni_valide)


def _salva_password(password: str) -> None:
    """Salva salt + hash PBKDF2, mai la password in chiaro."""
    salt = secrets.token_bytes(16)
    hash_b64 = base64.b64encode(
        hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200000)
    ).decode("ascii")
    contenuto = {
        "salt_b64": base64.b64encode(salt).decode("ascii"),
        "hash_b64": hash_b64,
    }
    percorso = impostazioni.diagnostica_password_file_assoluto
    percorso.parent.mkdir(parents=True, exist_ok=True)
    temporaneo = percorso.with_suffix(percorso.suffix + ".tmp")
    temporaneo.write_text(json.dumps(contenuto), encoding="utf-8")
    temporaneo.replace(percorso)


def _redirect(msg: str, tipo: str = "info") -> RedirectResponse:
    return RedirectResponse(
        f"/diagnostica?msg={quote(msg)}&tipo={quote(tipo)}", status_code=303
    )


# --- accesso ---------------------------------------------------------------

@router.post("/diagnostica/sblocca")
def sblocca(password: str = Form(...)):
    if _verifica_password(password):
        token = secrets.token_urlsafe(32)
        _sessioni_valide.add(token)
        risposta = RedirectResponse("/diagnostica", status_code=303)
        risposta.set_cookie("diag_token", token, httponly=True, samesite="lax")
        return risposta
    return _redirect("Password errata.", "errore")


@router.post("/diagnostica/blocca")
def blocca(richiesta: Request):
    token = richiesta.cookies.get("diag_token")
    if token:
        _sessioni_valide.discard(token)
    risposta = RedirectResponse("/diagnostica", status_code=303)
    risposta.delete_cookie("diag_token")
    return risposta


# --- pagina ----------------------------------------------------------------

@router.get("/diagnostica")
def diagnostica(
    richiesta: Request,
    msg: str = "",
    tipo: str = "info",
):
    # sessione non necessaria per la vista; placeholder per compatibilita'
    autenticato = _autenticato(richiesta)
    contesto = {
        "https": impostazioni.usa_https,
        "certificato": (
            str(impostazioni.certificato_assoluto.name)
            if impostazioni.usa_https
            else "nessuno"
        ),
        "autenticato": autenticato,
        "protetta": _password_impostata(),
        "messaggio": msg,
        "tipo_messaggio": tipo,
        "git_commit": _git_commit(),
        "percorso_db": str(impostazioni.percorso_db_assoluto),
        "versione_python": sys.version.split()[0],
    }
    return pagina(richiesta, "diagnostica.html", contesto)


def _git_commit() -> str:
    try:
        repo = BASE_DIR.parent
        out = subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out or "sconosciuto"
    except Exception:
        return "sconosciuto"


# --- azioni power-user ------------------------------------------------------

def _richiede_auth(richiesta: Request) -> RedirectResponse | None:
    if _autenticato(richiesta):
        return None
    return RedirectResponse("/diagnostica", status_code=303)


@router.post("/diagnostica/imposta-password")
def imposta_password(richiesta: Request, nuova_password: str = Form(...)):
    # Se la diagnostica e' gia' protetta, cambiare password richiede il sblocco.
    if (r := _richiede_auth(richiesta)):
        return r
    if not nuova_password.strip():
        return _redirect("Scegli una password non vuota.", "errore")
    _salva_password(nuova_password)
    _sessioni_valide.clear()
    risposta = RedirectResponse("/diagnostica", status_code=303)
    risposta.delete_cookie("diag_token")
    return risposta


@router.post("/diagnostica/azione/integrita")
def azione_integrita(richiesta: Request):
    if (r := _richiede_auth(richiesta)):
        return r
    try:
        with engine.connect() as conn:
            risultato = conn.execute(text("PRAGMA integrity_check")).scalar()
        return _redirect(f"Integrita' database: {risultato}.", "ok")
    except Exception as errore:
        return _redirect(f"Errore controllo integrita': {errore}", "errore")


@router.post("/diagnostica/azione/ricalcola")
def azione_ricalcola(richiesta: Request):
    if (r := _richiede_auth(richiesta)):
        return r
    try:
        sessione = SessionLocale()
        try:
            ricalcola_giacenze(sessione)
            sessione.commit()
        finally:
            sessione.close()
        return _redirect("Giacenze ricalcolate dal registro.", "ok")
    except Exception as errore:
        return _redirect(f"Errore ricalcolo: {errore}", "errore")


@router.post("/diagnostica/azione/vacuum")
def azione_vacuum(richiesta: Request):
    if (r := _richiede_auth(richiesta)):
        return r
    try:
        with engine.connect() as conn:
            conn.execute(text("VACUUM"))
            conn.commit()
        return _redirect("Database ottimizzato (VACUUM).", "ok")
    except Exception as errore:
        return _redirect(f"Errore VACUUM: {errore}", "errore")


@router.post("/diagnostica/azione/backup")
def azione_backup(richiesta: Request):
    if (r := _richiede_auth(richiesta)):
        return r
    try:
        cartella = impostazioni.percorso_db_assoluto.parent / "backup"
        cartella.mkdir(parents=True, exist_ok=True)
        nome = f"magazzino_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        destinazione = cartella / nome
        shutil.copy2(impostazioni.percorso_db_assoluto, destinazione)
        return _redirect(f"Backup creato: {destinazione.name}", "ok")
    except Exception as errore:
        return _redirect(f"Errore backup: {errore}", "errore")


@router.post("/diagnostica/azione/aggiorna")
def azione_aggiorna(richiesta: Request):
    if (r := _richiede_auth(richiesta)):
        return r
    try:
        repo = BASE_DIR.parent
        out = subprocess.check_output(
            ["git", "-C", str(repo), "pull", "--ff-only"],
            stderr=subprocess.STDOUT,
            text=True,
            timeout=120,
        ).strip()
        return _redirect(f"Aggiornamento GitHub: {out or 'nessuna novita'}", "ok")
    except subprocess.CalledProcessError as errore:
        return _redirect(f"Aggiornamento fallito: {errore.output.strip()}", "errore")
    except Exception as errore:
        return _redirect(f"Errore aggiornamento: {errore}", "errore")


@router.post("/diagnostica/azione/azzera")
def azione_azzera(richiesta: Request, conferma: str = Form("")):
    if (r := _richiede_auth(richiesta)):
        return r
    if conferma.strip().upper() != "AZZERA":
        return _redirect("Conferma non valida: digita AZZERA.", "errore")
    try:
        Base.metadata.drop_all(bind=engine)
        crea_tutte_le_tabelle()
        return _redirect("Database azzerato e schema ricreato.", "ok")
    except Exception as errore:
        return _redirect(f"Errore azzeramento: {errore}", "errore")


@router.post("/diagnostica/azione/riavvia")
def azione_riavvia(richiesta: Request):
    if (r := _richiede_auth(richiesta)):
        return r
    try:
        magazzino_dir = BASE_DIR  # .../magazzino
        python_exe = magazzino_dir / ".venv" / "Scripts" / "python.exe"
        if not python_exe.is_file():
            python_exe = Path(sys.executable)

        # Processo helper staccato: aspetta 2s, poi avvia il nuovo server.
        helper_code = (
            "import time, subprocess, sys; "
            "time.sleep(2); "
            f"subprocess.Popen([r'{python_exe}', '-m', 'app.server'], "
            f"cwd=r'{magazzino_dir}', creationflags=0x00000010)"
        )
        subprocess.Popen(
            [str(python_exe), "-c", helper_code],
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )

        # Chiude il processo corrente dopo aver inviato la risposta.
        import threading

        def _uscita():
            import time

            time.sleep(1)
            os._exit(0)

        threading.Thread(target=_uscita, daemon=True).start()
        return _redirect("Riavvio server avviato. Ricarica la pagina tra pochi secondi.", "ok")
    except Exception as errore:
        return _redirect(f"Errore riavvio: {errore}", "errore")


@router.get("/diagnostica/esci")
def esci_da_diagnostica():
    return RedirectResponse("/oggetti", status_code=303)