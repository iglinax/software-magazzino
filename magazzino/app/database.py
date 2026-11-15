"""Collegamento al database SQLite.

Un unico file .db contiene tutto: il backup è copiare quel file.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import impostazioni


class Base(DeclarativeBase):
    pass


def _prepara_directory(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


_prepara_directory(impostazioni.percorso_db_assoluto)

engine = create_engine(
    f"sqlite:///{impostazioni.percorso_db_assoluto}",
    connect_args={"check_same_thread": False},
    future=True,
)


@event.listens_for(engine, "connect")
def _imposta_pragmas(dbapi_connection, _record) -> None:
    """WAL: letture e scritture non si bloccano a vicenda.

    Con un solo magazziniere che scrive e un paio di consultazioni
    simultanee, WAL dà ampio margine.
    """
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.close()


SessionLocale = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_sessione() -> Iterator[Session]:
    """Dipendenza FastAPI: una sessione per richiesta."""
    sessione = SessionLocale()
    try:
        yield sessione
        sessione.commit()
    except Exception:
        sessione.rollback()
        raise
    finally:
        sessione.close()


def crea_tutte_le_tabelle() -> None:
    """Crea lo schema se non esiste (usato dai test e dal primo avvio)."""
    from app import modelli  # noqa: F401  (registra i modelli su Base.metadata)

    Base.metadata.create_all(bind=engine)