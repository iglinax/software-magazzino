"""Modelli `movimento` e `movimento_riga`: il registro di magazzino.

Regole di progetto (SPEC.md 3.6):
- il registro è append-only: non si modifica e non si cancella mai;
- un movimento di scarico di un assemblaggio fantasma genera righe figlie
  con l'effetto reale sulle giacenze, collegate alla riga di primo livello;
- `forzato` segnala gli scarichi eseguiti nonostante giacenza insufficiente.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class TipoMovimento(enum.Enum):
    CARICO = "CARICO"
    SCARICO = "SCARICO"
    MONTAGGIO = "MONTAGGIO"
    GIUSTIFICAZIONE = "GIUSTIFICAZIONE"


class CausaleCarico(enum.Enum):
    ARRIVO_MERCE = "ARRIVO_MERCE"
    RITORNO_CLIENTE = "RITORNO_CLIENTE"


class OrigineMovimento(enum.Enum):
    MANUALE = "MANUALE"
    SCAN = "SCAN"
    IMPORT = "IMPORT"


class Movimento(Base):
    __tablename__ = "movimento"

    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[datetime] = mapped_column(DateTime, index=True)
    tipo: Mapped[TipoMovimento] = mapped_column(
        Enum(TipoMovimento, native_enum=False, length=16), index=True
    )
    causale: Mapped[CausaleCarico | None] = mapped_column(
        Enum(CausaleCarico, native_enum=False, length=24), default=None
    )
    riferimento: Mapped[str | None] = mapped_column(String(255), default=None)
    note: Mapped[str | None] = mapped_column(Text, default=None)
    origine: Mapped[OrigineMovimento] = mapped_column(
        Enum(OrigineMovimento, native_enum=False, length=16), default=OrigineMovimento.MANUALE
    )

    # Giacenza negativa accettata esplicitamente dall'utente.
    forzato: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    # Se questo documento annulla un altro documento di magazzino.
    storna_di: Mapped[int | None] = mapped_column(
        ForeignKey("movimento.id", ondelete="SET NULL"), default=None
    )
    # Se il movimento e' lo scarico di un modello di macchina, il modello da
    # cui e' partito. Il riferimento testuale resta comunque scritto (si
    # legge a occhio nello storico), ma il collegamento e' un dato vero: con
    # quello si puo' chiedere "quante macchine di questo modello abbiamo
    # consegnato?" senza andare a cercare una stringa.
    macchina_id: Mapped[int | None] = mapped_column(
        ForeignKey("macchina.id", ondelete="SET NULL"), default=None, index=True
    )

    creato_il: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.current_timestamp()
    )

    righe: Mapped[list["MovimentoRiga"]] = relationship(
        back_populates="movimento",
        cascade="all, delete-orphan",
        order_by="MovimentoRiga.id",
    )

    # Il modello di macchina, se il movimento ne deriva. La classe si indica
    # per nome: i modelli non si importano fra loro (evita il ciclo).
    macchina: Mapped["Macchina | None"] = relationship()  # noqa: F821

    @property
    def etichetta_tipo(self) -> str:
        return {
            TipoMovimento.CARICO: "Carico",
            TipoMovimento.SCARICO: "Scarico",
            TipoMovimento.MONTAGGIO: "Montaggio",
            TipoMovimento.GIUSTIFICAZIONE: "Giustificazione",
        }[self.tipo]


class MovimentoRiga(Base):
    __tablename__ = "movimento_riga"

    id: Mapped[int] = mapped_column(primary_key=True)
    movimento_id: Mapped[int] = mapped_column(
        ForeignKey("movimento.id", ondelete="CASCADE"), index=True
    )

    # NULL = riga di primo livello (quello che l'utente ha scelto).
    # Valorizzato = riga generata dall'esplosione della distinta.
    riga_padre_id: Mapped[int | None] = mapped_column(
        ForeignKey("movimento_riga.id", ondelete="CASCADE"), default=None, index=True
    )

    oggetto_id: Mapped[int] = mapped_column(ForeignKey("oggetto.id", ondelete="RESTRICT"))
    quantita: Mapped[int] = mapped_column(Integer)  # con segno
    esplosione: Mapped[bool] = mapped_column(Boolean, default=False)

    movimento: Mapped[Movimento] = relationship(back_populates="righe")
    oggetto: Mapped["Oggetto"] = relationship()  # noqa: F821