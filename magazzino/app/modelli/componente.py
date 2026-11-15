"""Modello `componente`: le righe della distinta base di un assemblaggio.

Un solo componente per figlio: se lo stesso pezzo serve due volte nella
stessa distinta si usa la quantità 2, non due righe uguali.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Componente(Base):
    __tablename__ = "componente"
    __table_args__ = (
        UniqueConstraint("padre_id", "figlio_id", name="uq_componente_padre_figlio"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    padre_id: Mapped[int] = mapped_column(
        ForeignKey("oggetto.id", ondelete="CASCADE"), index=True
    )
    figlio_id: Mapped[int] = mapped_column(
        ForeignKey("oggetto.id", ondelete="RESTRICT"), index=True
    )
    quantita: Mapped[int] = mapped_column(Integer)
    posizione: Mapped[int] = mapped_column(Integer, default=0)
    note: Mapped[str | None] = mapped_column(String(255), default=None)

    padre: Mapped["Oggetto"] = relationship(  # noqa: F821
        back_populates="componenti", foreign_keys=[padre_id]
    )
    figlio: Mapped["Oggetto"] = relationship(  # noqa: F821
        back_populates="appearenze", foreign_keys=[figlio_id]
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Componente {self.padre_id} -> {self.figlio_id} x{self.quantita}>"