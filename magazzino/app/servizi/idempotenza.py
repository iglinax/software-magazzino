"""Registro in memoria delle conferme di movimento gia' registrate.

Serve a evitare il doppio movimento quando l'operatore preme due volte
"Conferma" o quando il browser ripete una richiesta dopo un errore di rete.
Il client manda una chiave casuale insieme al movimento; qui si ricorda per
qualche minuto l'esito gia' prodotto per quella chiave.

Il server gira con un solo processo, quindi la memoria del processo basta.
Se in futuro si passasse a piu' processi, questo registro andrebbe spostato
sul database.
"""

from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from time import monotonic


@dataclass(frozen=True)
class Esito:
    """Quello che serve per rimostrare l'esito di una conferma gia' eseguita."""

    movimento_id: int
    forzato: bool


@dataclass
class _Voce:
    creato: float
    esito: Esito | None = None


class Registro:
    """Tiene le chiavi recenti e il loro esito, con scadenza automatica."""

    def __init__(self, durata_secondi: float = 600.0, massimo: int = 2000) -> None:
        self.durata_secondi = durata_secondi
        self.massimo = massimo
        self._voci: dict[str, _Voce] = {}
        self._lucchetto = Lock()

    def _pulisci(self, adesso: float) -> None:
        """Toglie le voci scadute e limita la memoria usata."""
        scadute = [
            chiave
            for chiave, voce in self._voci.items()
            if adesso - voce.creato > self.durata_secondi
        ]
        for chiave in scadute:
            self._voci.pop(chiave, None)

        if len(self._voci) > self.massimo:
            completate = sorted(
                (voce.creato, chiave)
                for chiave, voce in self._voci.items()
                if voce.esito is not None
            )
            da_togliere = len(self._voci) - self.massimo
            for _, chiave in completate[:da_togliere]:
                self._voci.pop(chiave, None)

    def avvia(self, chiave: str) -> tuple[str, Esito | None]:
        """Prenota una chiave.

        Restituisce:
        - ``("nuova", None)``: la richiesta puo' procedere;
        - ``("esistente", esito)``: era gia' stata completata, non riscrivere;
        - ``("in_corso", None)``: una richiesta con la stessa chiave e' in corso.
        """
        adesso = monotonic()
        with self._lucchetto:
            self._pulisci(adesso)
            voce = self._voci.get(chiave)
            if voce is not None:
                if voce.esito is None:
                    return "in_corso", None
                return "esistente", voce.esito
            self._voci[chiave] = _Voce(creato=adesso)
            return "nuova", None

    def completa(self, chiave: str, esito: Esito) -> None:
        """Memorizza l'esito di una richiesta andata a buon fine."""
        with self._lucchetto:
            voce = self._voci.get(chiave)
            if voce is not None:
                voce.esito = esito

    def libera(self, chiave: str) -> None:
        """Libera una chiave quando la richiesta non ha scritto nulla.

        Un blocco per giacenza insufficiente non e' un movimento: chi riprova
        (anche forzando) deve poter usare la stessa chiave.
        """
        with self._lucchetto:
            voce = self._voci.get(chiave)
            if voce is not None and voce.esito is None:
                self._voci.pop(chiave, None)

    def svuota(self) -> None:
        """Solo per i test: riparte da un registro vuoto."""
        with self._lucchetto:
            self._voci.clear()


registro = Registro()
