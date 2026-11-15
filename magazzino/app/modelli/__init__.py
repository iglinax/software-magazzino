"""Esportazione dei modelli: l'import fa registrare le tabelle su Base.metadata."""

from app.modelli.componente import Componente
from app.modelli.macchina import Macchina, MacchinaComponente
from app.modelli.movimento import (
    CausaleCarico,
    Movimento,
    MovimentoRiga,
    OrigineMovimento,
    TipoMovimento,
)
from app.modelli.oggetto import Oggetto, TipoOggetto

__all__ = [
    "CausaleCarico",
    "Componente",
    "Macchina",
    "MacchinaComponente",
    "Movimento",
    "MovimentoRiga",
    "Oggetto",
    "OrigineMovimento",
    "TipoMovimento",
    "TipoOggetto",
]
