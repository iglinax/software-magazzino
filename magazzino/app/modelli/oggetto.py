"""Modello `oggetto`: unica tabella per ricambi singoli e sotto assemblaggi.

Un solo tipo di tabella semplifica ricerca, scansione e movimenti: quando si
scansiona un barcode non serve sapere preventivamente se il codice
appartiene a una parte o a un assemblaggio.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, Float, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class TipoOggetto(enum.Enum):
    PARTE = "PARTE"
    ASSEMBLAGGIO = "ASSEMBLAGGIO"


class Oggetto(Base):
    __tablename__ = "oggetto"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Identificativi
    codice: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    barcode: Mapped[str | None] = mapped_column(String(128), unique=True, index=True)
    descrizione: Mapped[str] = mapped_column(String(255))
    descrizione_lunga: Mapped[str | None] = mapped_column(Text, default=None)

    # Classificazione
    tipo: Mapped[TipoOggetto] = mapped_column(
        Enum(TipoOggetto, native_enum=False, length=16), index=True
    )
    # Solo per gli assemblaggi. False = "fantasma": non sta a stock, serve
    # solo come scorciatoia per scalare i componenti (SPEC.md 3.3 A).
    stoccato: Mapped[bool] = mapped_column(Boolean, default=True)
    attivo: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    # Giacenza: valore materializzato, aggiornato in transazione insieme al
    # movimento. Sugli assemblaggi fantasma non viene mai usata.
    giacenza: Mapped[int] = mapped_column(Integer, default=0)
    scorta_minima: Mapped[int | None] = mapped_column(Integer, default=None)
    prezzo: Mapped[float | None] = mapped_column(Float, default=None)
    fornitore: Mapped[str | None] = mapped_column(String(255), default=None)

    note: Mapped[str | None] = mapped_column(Text, default=None)

    creato_il: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.current_timestamp()
    )
    aggiornato_il: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.current_timestamp(), onupdate=func.current_timestamp()
    )

    # Relazioni
    componenti: Mapped[list["Componente"]] = relationship(
        back_populates="padre",
        cascade="all, delete-orphan",
        foreign_keys="Componente.padre_id",
        order_by="Componente.posizione, Componente.id",
    )
    # Relazione di comodo per risalire dal componente all'oggetto figlio.
    appearenze: Mapped[list["Componente"]] = relationship(
        back_populates="figlio", foreign_keys="Componente.figlio_id"
    )

    # ---- proprietà derivate -------------------------------------------------

    @property
    def e_assemblaggio(self) -> bool:
        return self.tipo is TipoOggetto.ASSEMBLAGGIO

    @property
    def e_fantasma(self) -> bool:
        """Assemblaggio virtuale: non ha giacenza propria."""
        return self.e_assemblaggio and not self.stoccato

    @property
    def etichetta_tipo(self) -> str:
        if not self.e_assemblaggio:
            return "Ricambio"
        return "Assemblaggio reale" if self.stoccato else "Assemblaggio fantasma"

    def __repr__(self) -> str:  # pragma: no cover - comodo in debug
        return f"<Oggetto {self.codice} ({self.descrizione})>"


from app.modelli.componente import Componente  # noqa: E402  (importo circolare)