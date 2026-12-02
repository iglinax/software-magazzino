"""Configurazione dell'applicazione, letta da variabili d'ambiente o file .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


def _percorso(valore: Path | str | None, predefinito: Path | None = None) -> Path | None:
    """Rende assoluti i percorsi, risolvendoli rispetto alla cartella progetto.

    Cosi' .env e .bat possono usare percorsi brevi ("certificati/x.pem") senza
    dipendere dalla directory di lavoro da cui parte il server.
    """
    if valore is None:
        return predefinito
    percorso = Path(valore)
    return percorso if percorso.is_absolute() else (BASE_DIR / percorso)


class Impostazioni(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    nome_app: str = "PartFlow"

    # Rete: 0.0.0.0 rende il server raggiungibile dagli altri dispositivi.
    host: str = "0.0.0.0"
    porta: int = 8443

    # Percorso del database. Di default dentro la cartella dati/.
    percorso_database: Path = BASE_DIR / "dati" / "magazzino.db"

    # Solo sviluppo: se True l'app si avvia anche su HTTP (senza HTTPS).
    # In produzione deve restare False, altrimenti la fotocamera su Android
    # non può funzionare (vedi SPEC.md sezione 2.3).
    consenti_http: bool = False

    # Certificati HTTPS generati da mkcert (script/prepara_certificati.ps1).
    # Vengono usati solo se esistono entrambi i file.
    certificato: Path = BASE_DIR / "certificati" / "magazzino.pem"
    chiave_privata: Path = BASE_DIR / "certificati" / "magazzino-key.pem"

    # Dati che compaiono nelle stampe.
    nome_azienda: str = ""
    indirizzo_azienda: str = ""

    # Password della pagina Diagnostica: nessun valore hardcoded nel repo.
    # Se il file esiste contiene {"salt_b64": "...", "hash_b64": "..."} in formato
    # PBKDF2-HMAC-SHA256. Senza file, la diagnostica resta accessibile e dalla
    # pagina si puo' scegliere una password salvata in questa installazione.
    diagnostica_password_file: Path = BASE_DIR / "dati" / "diagnostica_password.json"

    @property
    def percorso_db_assoluto(self) -> Path:
        return _percorso(self.percorso_database) or self.percorso_database

    @property
    def diagnostica_password_file_assoluto(self) -> Path:
        return _percorso(self.diagnostica_password_file) or self.diagnostica_password_file

    @property
    def certificato_assoluto(self) -> Path:
        return _percorso(self.certificato) or self.certificato

    @property
    def chiave_assoluta(self) -> Path:
        return _percorso(self.chiave_privata) or self.chiave_privata

    @property
    def usa_https(self) -> bool:
        """True se i certificati esistono e sono utilizzabili."""
        if self.consenti_http:
            return False
        return self.certificato_assoluto.is_file() and self.chiave_assoluta.is_file()

    @property
    def versione_static(self) -> str:
        """Firma dei file statici, per non servirne uno vecchio.

        Il browser tiene in cache CSS e JavaScript: dopo un aggiornamento
        continuerebbe a eseguire il file vecchio, e sembrerebbe che la
        correzione non sia stata fatta. Il parametro "?v=..." sull'URL cambia
        ogni volta che i file cambiano, quindi il browser li richiede.

        La firma e' la data di modifica piu' recente: basta, e non costa
        nulla a ogni richiesta.
        """
        cartella = BASE_DIR / "app" / "static"
        if not cartella.is_dir():
            return "0"
        date = [f.stat().st_mtime for f in cartella.rglob("*") if f.is_file()]
        if not date:
            return "0"
        return str(int(max(date)))


@lru_cache
def get_impostazioni() -> Impostazioni:
    return Impostazioni()


impostazioni = get_impostazioni()