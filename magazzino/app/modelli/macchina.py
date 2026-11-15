"""Modello `macchina`: il modello di macchina, come descrizione.

Non e' un oggetto gestito a stock: non ha codice a barre, non ha giacenza
propria, non si scansiona e non si carica. E' un elenco di modelli, ciascuno
con la propria distinta base, e serve per tre cose (SPEC.md 7, Fase 3):

- verificare che ci sia tutto per costruirla ("mancano 2 esterni, 1 interno")
- scaricarla in un colpo solo, con verifica preventiva e forzatura esplicita
- stampare il foglio dei pezzi che servono

La macchina e' il terzo livello: sotto ci sono gli assemblaggi, sotto gli
assemblaggi i ricambi. Non prevede seriali, matricole ne assistenza.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Macchina(Base):
    __tablename__ = "macchina"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Identificativi
    codice: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    descrizione: Mapped[str] = mapped_column(String(255))
    note: Mapped[str | None] = mapped_column(Text, default=None)

    # Se false il modello resta nella cronologia ma non compare fra quelli
    # attivi: serve quando un modello non e' piu' in produzione.
    attivo: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    creato_il: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.current_timestamp()
    )
    aggiornato_il: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.current_timestamp(), onupdate=func.current_timestamp()
    )

    # Relazioni
    componenti: Mapped[list["MacchinaComponente"]] = relationship(
        back_populates="macchina",
        cascade="all, delete-orphan",
        order_by="MacchinaComponente.posizione, MacchinaComponente.id",
    )

    def __repr__(self) -> str:  # pragma: no cover - comodo in debug
        return f"<Macchina {self.codice} ({self.descrizione})>"


class MacchinaComponente(Base):
    """Una riga della distinta di un modello di macchina.

    Come nella distinta degli assemblaggi, un pezzo compare una volta sola:
    se serve due volte si usa la quantita' 2, non due righe uguali.
    """

    __tablename__ = "macchina_componente"
    __table_args__ = (
        UniqueConstraint("macchina_id", "oggetto_id", name="uq_macchina_oggetto"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    macchina_id: Mapped[int] = mapped_column(
        ForeignKey("macchina.id", ondelete="CASCADE"), index=True
    )
    oggetto_id: Mapped[int] = mapped_column(
        ForeignKey("oggetto.id", ondelete="RESTRICT"), index=True
    )
    quantita: Mapped[int] = mapped_column(Integer)
    posizione: Mapped[int] = mapped_column(Integer, default=0)
    note: Mapped[str | None] = mapped_column(String(255), default=None)

    macchina: Mapped["Macchina"] = relationship(back_populates="componenti")
    oggetto: Mapped["Oggetto"] = relationship()  # noqa: F821

    def __repr__(self) -> str:  # pragma: no cover
        return f"<MacchinaComponente {self.macchina_id} -> {self.oggetto_id} x{self.quantita}>"
