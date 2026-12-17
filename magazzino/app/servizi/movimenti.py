"""Movimenti di magazzino: carico, scarico, montaggio, giustificazione, storno.

Regole che governano questo modulo (SPEC.md 3.6, 4 e 6):

- **Il registro e' append-only.** Niente viene mai modificato o cancellato: un
  errore si corregge con uno storno, non cancellando.
- **Due livelli di righe, e solo uno muove le giacenze.** La riga senza
  padre (`riga_padre_id IS NULL`) documenta cosa ha chiesto l'operatore; la
  riga con padre ed `esplosione = True` e' l'effetto reale. Sommare solo le
  seconde. Il criterio e' esplicito, non dedotto: e' l'unico modo per evitare
  il doppio conteggio quando un assemblaggio viene scaricato.
- **Solo i fantasmi si esplodono.** Un assemblaggio reale in magazzino e' un
  pezzo unico: scaricarlo non tocca i pezzi sciolti.
- **La giacenza negativa blocco**, e si scrive solo forzando. Il movimento
  forzato resta segnalato.
- **Una transazione sola.** Se un movimento fallisce a meta', le giacenze
  restano quelle di prima.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.modelli import (
    CausaleCarico,
    Movimento,
    MovimentoRiga,
    Oggetto,
    OrigineMovimento,
    TipoMovimento,
)
from app.servizi.distinte import CicloInDistinta, esplodi, esplodi_componenti

# L'unico criterio che distingue una riga che sposta le giacenze da una che
# documenta solo l'intenzione dell'operatore. Usato in un solo punto, qui, per
#che' non possa divergere dal resto del modulo.
def _sono_effetto():
    return MovimentoRiga.esplosione.is_(True)


class ErroreMovimento(ValueError):
    """Movimento non eseguibile: dati non validi o combinazione impossibile."""


class GiacenzaNegativa(ErroreMovimento):
    """Lo scarico supera la giacenza e non e' stato forzato."""

    def __init__(self, messaggio: str, problemi: list["Problema"]):
        super().__init__(messaggio)
        self.problemi = problemi


@dataclass(frozen=True)
class RigaRichiesta:
    """Cosa ha chiesto l'operatore."""

    oggetto_id: int
    quantita: int


@dataclass(frozen=True)
class RigaEffetto:
    """Effetto reale su una giacenza, con segno."""

    oggetto_id: int
    quantita: int
    richiesta_oggetto_id: int  # riga di richiesta da cui deriva


@dataclass(frozen=True)
class Problema:
    """Uno scarico che la giacenza attuale non copre."""

    oggetto_id: int
    richiesto: int
    disponibile: int

    @property
    def mancante(self) -> int:
        return self.richiesto - self.disponibile

    @property
    def messaggio(self) -> str:
        return (
            f"disponibili {self.disponibile}, ne servono {self.richiesto}, "
            f"mancano {self.mancante}"
        )


@dataclass
class Risultato:
    """Esito di un movimento."""

    movimento_id: int
    forzato: bool
    effetti: list[RigaEffetto] = field(default_factory=list)
    problemi: list[Problema] = field(default_factory=list)


# --- lettura ----------------------------------------------------------------


def carica_oggetto(sessione: Session, oggetto_id: int) -> Oggetto:
    oggetto = sessione.get(Oggetto, oggetto_id)
    if oggetto is None:
        raise ErroreMovimento(f"Articolo {oggetto_id} inesistente.")
    return oggetto


def cerca_per_codice(sessione: Session, codice: str) -> Oggetto | None:
    """Trova un articolo dal testo letto dallo scanner.

    Prima sul barcode, poi sul codice interno: in magazzino si accetta di
    digitare l'etichetta o il codice articolo indifferentemente, e la
    differenza fra poterlo fare e no si sente in tutti i movimenti.
    """
    codice = codice.strip()
    if not codice:
        return None
    return sessione.scalar(
        select(Oggetto)
        .where((Oggetto.barcode == codice) | (Oggetto.codice == codice))
        .limit(1)
    )


# --- effetti: cosa succede davvero alle giacenze ----------------------------


def _controlla_righe(righe: list[RigaRichiesta], cosa: str) -> None:
    if not righe:
        raise ErroreMovimento(f"Nessuna riga da {cosa}.")
    visti: set[int] = set()
    for riga in righe:
        if riga.quantita <= 0:
            raise ErroreMovimento(f"Le quantita' da {cosa} devono essere positive.")
        if riga.oggetto_id in visti:
            raise ErroreMovimento(
                f"Lo stesso articolo compare due volte fra le righe da {cosa}: "
                "accorpare in una riga sola."
            )
        visti.add(riga.oggetto_id)


def effetti_carico(sessione: Session, righe: list[RigaRichiesta]) -> list[RigaEffetto]:
    """Un carico non si esplode: si riceve il pezzo cosi' com'e'."""
    _controlla_righe(righe, "caricare")
    effetti: list[RigaEffetto] = []

    for riga in righe:
        oggetto = carica_oggetto(sessione, riga.oggetto_id)
        if oggetto.e_fantasma:
            raise ErroreMovimento(
                f"{oggetto.codice} e' un assemblaggio fantasma: non ha giacenza "
                "propria, quindi non si carica. Si scarica scalando i componenti."
            )
        effetti.append(
            RigaEffetto(oggetto.id, riga.quantita, oggetto.id)
        )
    return effetti


def effetti_scarico(sessione: Session, righe: list[RigaRichiesta]) -> list[RigaEffetto]:
    """Uno scarico di un fantasma si espande, di un reale no."""
    _controlla_righe(righe, "scaricare")
    effetti: list[RigaEffetto] = []

    for riga in righe:
        oggetto = carica_oggetto(sessione, riga.oggetto_id)

        if not oggetto.e_fantasma:
            effetti.append(RigaEffetto(oggetto.id, -riga.quantita, oggetto.id))
            continue

        try:
            esploso = esplodi(sessione, oggetto, riga.quantita)
        except CicloInDistinta as errore:
            raise ErroreMovimento(
                f"La distinta di {oggetto.codice} contiene un ciclo: {errore}"
            ) from errore

        for oggetto_id, quantita in esploso.items():
            effetti.append(RigaEffetto(oggetto_id, -quantita, oggetto.id))

    return effetti


def effetti_scarico_macchina(
    sessione: Session, macchina, righe: list[RigaRichiesta]
) -> list[RigaEffetto]:
    """Scarico di un modello di macchina: si scalano i pezzi che la compongono.

    Le righe sono i componenti diretti del modello (quello che l'utente ha
    scelto); gli effetti sono i pezzi veri, come per uno scarico di
    assemblaggio fantasma. Sotto un assemblaggio fantasma si scende fino
    ai ricambi, sotto un assemblaggio reale si conta il pezzo unico.
    """
    effetti: list[RigaEffetto] = []
    richiesto = {r.oggetto_id: r.quantita for r in righe}

    for componente in macchina.componenti:
        figlio = componente.oggetto
        if figlio is None:
            continue
        quantita = richiesto.get(figlio.id)
        if not quantita:
            continue

        if figlio.e_fantasma:
            for oggetto_id, pezzi in esplodi(sessione, figlio, quantita).items():
                effetti.append(RigaEffetto(oggetto_id, -pezzi, figlio.id))
        else:
            effetti.append(RigaEffetto(figlio.id, -quantita, figlio.id))

    return effetti


def esegui_scarico_macchina(
    sessione: Session,
    macchina,
    righe: list[RigaRichiesta],
    *,
    riferimento: str | None = None,
    note: str | None = None,
    origine: OrigineMovimento = OrigineMovimento.MANUALE,
    forzato: bool = False,
) -> Risultato:
    """Registra lo scarico di una macchina, con le regole di ogni scarico.

    Il blocco sulla giacenza insufficiente e la forzatura esplicita sono
    le stesse di sempre: una macchina non e' un caso speciale.
    """
    effetti = effetti_scarico_macchina(sessione, macchina, righe)
    return _registra(
        sessione,
        TipoMovimento.SCARICO,
        righe,
        effetti,
        quantita_richiesta={r.oggetto_id: -r.quantita for r in righe},
        riferimento=riferimento,
        note=note,
        origine=origine,
        forzato=forzato,
        macchina_id=macchina.id,
    )


def effetti_montaggio(
    sessione: Session, righe: list[RigaRichiesta]
) -> list[RigaEffetto]:
    """Montare un assemblaggio reale: scala i pezzi e carica l'assemblaggio.

    Si scende attraverso i fantasmi fino ai pezzi che stanno davvero in
    magazzino: un gruppo pompa fatto di due telai fantasma consuma basamenti
    ed esterni, non "due telai", perche' i telai non esistono come pezzi.
    """
    _controlla_righe(righe, "montare")
    effetti: list[RigaEffetto] = []

    for riga in righe:
        padre = carica_oggetto(sessione, riga.oggetto_id)

        if not padre.e_assemblaggio:
            raise ErroreMovimento(
                f"{padre.codice} non e' un assemblaggio: non si puo' montare."
            )
        if padre.e_fantasma:
            raise ErroreMovimento(
                f"{padre.codice} e' un assemblaggio fantasma: non esiste in "
                "magazzino, quindi non c'e' niente da montare."
            )
        if not padre.componenti:
            raise ErroreMovimento(
                f"La distinta di {padre.codice} e' vuota: da montare non c'e' nulla."
            )

        try:
            materiale = esplodi_componenti(sessione, padre, riga.quantita)
        except CicloInDistinta as errore:
            raise ErroreMovimento(
                f"La distinta di {padre.codice} contiene un ciclo: {errore}"
            ) from errore

        for oggetto_id, quantita in materiale.items():
            effetti.append(RigaEffetto(oggetto_id, -quantita, padre.id))
        effetti.append(RigaEffetto(padre.id, riga.quantita, padre.id))

    return effetti


def problemi_disponibilita(
    sessione: Session, effetti: list[RigaEffetto]
) -> list[Problema]:
    """Quali scarici non sono coperti dalle giacenze attuali.

    Il totale e' calcolato per articolo: due righe che scaricano lo stesso
    pezzo vanno valutate insieme, non una alla volta.
    """
    da_scalare: dict[int, int] = {}
    for effetto in effetti:
        if effetto.quantita < 0:
            da_scalare[effetto.oggetto_id] = (
                da_scalare.get(effetto.oggetto_id, 0) + -effetto.quantita
            )
    if not da_scalare:
        return []

    giacenze = _giacenze(sessione, list(da_scalare))
    return [
        Problema(
            oggetto_id=oggetto_id,
            richiesto=richiesto,
            disponibile=giacenze.get(oggetto_id, 0),
        )
        for oggetto_id, richiesto in da_scalare.items()
        if giacenze.get(oggetto_id, 0) < richiesto
    ]


def _giacenze(sessione: Session, ids: list[int]) -> dict[int, int]:
    if not ids:
        return {}
    return {
        o.id: o.giacenza
        for o in sessione.scalars(select(Oggetto).where(Oggetto.id.in_(ids)))
    }


# --- scrittura --------------------------------------------------------------


def _scrivi_movimento(
    sessione: Session,
    *,
    tipo: TipoMovimento,
    righe: list[RigaRichiesta],
    effetti: list[RigaEffetto],
    quantita_richiesta: dict[int, int],
    causale: CausaleCarico | None = None,
    riferimento: str | None = None,
    note: str | None = None,
    origine: OrigineMovimento = OrigineMovimento.MANUALE,
    forzato: bool = False,
    storna_di: int | None = None,
    macchina_id: int | None = None,
) -> Movimento:
    """Scrive intestazione, righe di richiesta e righe di effetto."""
    movimento = Movimento(
        data=datetime.now(),
        tipo=tipo,
        causale=causale,
        riferimento=(riferimento or "").strip() or None,
        note=(note or "").strip() or None,
        origine=origine,
        forzato=forzato,
        storna_di=storna_di,
        macchina_id=macchina_id,
    )
    sessione.add(movimento)
    sessione.flush()

    # righe di richiesta: cosa ha scritto l'operatore. Non muovono nulla.
    id_riga: dict[int, int] = {}
    for riga in righe:
        riga_db = MovimentoRiga(
            movimento_id=movimento.id,
            riga_padre_id=None,
            oggetto_id=riga.oggetto_id,
            quantita=quantita_richiesta[riga.oggetto_id],
            esplosione=False,
        )
        sessione.add(riga_db)
        sessione.flush()
        id_riga[riga.oggetto_id] = riga_db.id

    # righe di effetto: le uniche che spostano le giacenze
    for effetto in effetti:
        sessione.add(
            MovimentoRiga(
                movimento_id=movimento.id,
                riga_padre_id=id_riga[effetto.richiesta_oggetto_id],
                oggetto_id=effetto.oggetto_id,
                quantita=effetto.quantita,
                esplosione=True,
            )
        )

    return movimento


def esegui(
    sessione: Session,
    tipo: TipoMovimento,
    righe: list[RigaRichiesta],
    *,
    causale: CausaleCarico | None = None,
    riferimento: str | None = None,
    note: str | None = None,
    origine: OrigineMovimento = OrigineMovimento.MANUALE,
    forzato: bool = False,
    storna_di: int | None = None,
    blocca_negativo: bool = True,
) -> Risultato:
    """Registra il movimento e aggiorna le giacenze."""
    if tipo is TipoMovimento.CARICO:
        effetti = effetti_carico(sessione, righe)
        segno_richiesta = 1
    elif tipo is TipoMovimento.SCARICO:
        effetti = effetti_scarico(sessione, righe)
        segno_richiesta = -1
    elif tipo is TipoMovimento.MONTAGGIO:
        effetti = effetti_montaggio(sessione, righe)
        # nel montaggio la riga di richiesta non porta un segno: descrive
        # quanti pezzi si vogliono costruire, non un'uscita
        segno_richiesta = 1
    else:
        raise ErroreMovimento(f"Movimento non gestito: {tipo}")

    return _registra(
        sessione,
        tipo,
        righe,
        effetti,
        quantita_richiesta={
            r.oggetto_id: r.quantita * segno_richiesta for r in righe
        },
        causale=causale,
        riferimento=riferimento,
        note=note,
        origine=origine,
        forzato=forzato,
        storna_di=storna_di,
        blocca_negativo=blocca_negativo,
    )


def _registra(
    sessione: Session,
    tipo: TipoMovimento,
    righe: list[RigaRichiesta],
    effetti: list[RigaEffetto],
    *,
    quantita_richiesta: dict[int, int],
    causale: CausaleCarico | None = None,
    riferimento: str | None = None,
    note: str | None = None,
    origine: OrigineMovimento = OrigineMovimento.MANUALE,
    forzato: bool = False,
    storna_di: int | None = None,
    blocca_negativo: bool = True,
    macchina_id: int | None = None,
) -> Risultato:
    """Scrive il documento e muove le giacenze.

    Il passaggio comune a tutti i tipi di movimento: controlla che la
    giacenza copra, scrive il documento e applica gli effetti. Sta in un
    posto solo perche' il blocco sulla giacenza negativa e' una regola che
    non puo' valere in un modo e non in un altro.
    """
    problemi = problemi_disponibilita(sessione, effetti)
    if problemi and blocca_negativo and not forzato:
        dettaglio = "; ".join(
            f"{_etichetta(sessione, p.oggetto_id)}: {p.messaggio}" for p in problemi
        )
        raise GiacenzaNegativa(
            "Operazione bloccata per giacenza insufficiente. " + dettaglio, problemi
        )

    movimento = _scrivi_movimento(
        sessione,
        tipo=tipo,
        righe=righe,
        effetti=effetti,
        quantita_richiesta=quantita_richiesta,
        causale=causale,
        riferimento=riferimento,
        note=note,
        origine=origine,
        forzato=forzato and bool(problemi),
        storna_di=storna_di,
        macchina_id=macchina_id,
    )
    _aggiorna_giacenze(sessione, effetti)
    sessione.flush()

    return Risultato(
        movimento_id=movimento.id,
        forzato=movimento.forzato,
        effetti=effetti,
        problemi=problemi,
    )


def _aggiorna_giacenze(sessione: Session, effetti: list[RigaEffetto]) -> None:
    """Applica gli effetti sommando per articolo.

    Il totale si calcola prima di scrivere: due effetti sullo stesso pezzo
    partono dalla stessa giacenza di partenza, non dal valore riletto dopo
    il primo.
    """
    totali: dict[int, int] = {}
    for effetto in effetti:
        totali[effetto.oggetto_id] = totali.get(effetto.oggetto_id, 0) + effetto.quantita
    if not totali:
        return

    gia_caricati = {
        o.id: o
        for o in sessione.scalars(select(Oggetto).where(Oggetto.id.in_(list(totali))))
    }
    for oggetto_id, variazione in totali.items():
        gia_caricati[oggetto_id].giacenza += variazione


def storna(
    sessione: Session, movimento_id: int, *, nota: str | None = None
) -> Risultato:
    """Annulla un movimento rifacendo il contrario.

    Non si cancella nulla: si scrive un documento nuovo che riporta indietro
    le giacenze, collegato all'originale. Annullare un errore deve funzionare
    sempre, quindi lo storno non puo' essere bloccato a sua volta.
    """
    originale = sessione.scalar(
        select(Movimento)
        .where(Movimento.id == movimento_id)
        .options(selectinload(Movimento.righe))
    )
    if originale is None:
        raise ErroreMovimento(f"Movimento {movimento_id} inesistente.")
    if originale.storna_di is not None:
        raise ErroreMovimento("Questo documento e' gia' uno storno.")
    # Un documento si annulla una volta sola: un doppio clic o due operatori
    # non devono riportare indietro le giacenze due volte.
    gia_stornato = sessione.scalar(
        select(Movimento.id).where(Movimento.storna_di == originale.id).limit(1)
    )
    if gia_stornato is not None:
        raise ErroreMovimento(
            f"Il movimento {movimento_id} e' gia' stato annullato dal documento "
            f"{gia_stornato}."
        )
    if originale.tipo is TipoMovimento.GIUSTIFICAZIONE:
        raise ErroreMovimento(
            "Una giustificazione non si storna: si rifa con il conteggio."
        )

    effetti_originali = [r for r in originale.righe if r.esplosione]
    if not effetti_originali:
        raise ErroreMovimento("Movimento senza righe di effetto: non stornabile.")

    inversi = [
        RigaEffetto(r.oggetto_id, -r.quantita, r.oggetto_id)
        for r in effetti_originali
    ]
    totali = _raggruppa(inversi)
    righe = [
        RigaRichiesta(oggetto_id, abs(quantita)) for oggetto_id, quantita in totali.items()
    ]

    tipo_inverso = (
        TipoMovimento.CARICO
        if originale.tipo is TipoMovimento.SCARICO
        else TipoMovimento.SCARICO
    )
    # le righe di richiesta dello storno portano il segno del documento
    # inverso, cosi' chi legge lo storico vede "carico 3" e non "scarico -3"
    segno = 1 if tipo_inverso is TipoMovimento.CARICO else -1
    quantita_richiesta = {
        oggetto_id: abs(quantita) * segno for oggetto_id, quantita in totali.items()
    }

    movimento = _scrivi_movimento(
        sessione,
        tipo=tipo_inverso,
        righe=righe,
        effetti=inversi,
        quantita_richiesta=quantita_richiesta,
        causale=originale.causale,
        riferimento=originale.riferimento,
        note=(nota or "").strip() or f"Storno del documento #{originale.id}",
        origine=originale.origine,
        forzato=True,
        storna_di=originale.id,
        # lo storno resta legato alla stessa macchina: annullare lo scarico
        # di una macchina non deve far perdere il collegamento con il modello
        macchina_id=originale.macchina_id,
    )
    _aggiorna_giacenze(sessione, inversi)
    sessione.flush()

    return Risultato(movimento_id=movimento.id, forzato=True, effetti=inversi)


def _raggruppa(effetti: list[RigaEffetto]) -> dict[int, int]:
    totali: dict[int, int] = {}
    for effetto in effetti:
        totali[effetto.oggetto_id] = totali.get(effetto.oggetto_id, 0) + effetto.quantita
    return totali


def giustifica(
    sessione: Session,
    rettifiche: dict[int, int],
    *,
    nota: str,
    origine: OrigineMovimento = OrigineMovimento.MANUALE,
) -> Risultato:
    """Riporta gli articoli alla giacenza indicata (inventario, conteggio)."""
    if not nota.strip():
        raise ErroreMovimento(
            "La giustificazione richiede una nota: e' la traccia del perche'."
        )
    if not rettifiche:
        raise ErroreMovimento("Nessuna rettifica da registrare.")

    effetti: list[RigaEffetto] = []
    for oggetto_id, giacenza_attesa in rettifiche.items():
        oggetto = carica_oggetto(sessione, oggetto_id)
        differenza = giacenza_attesa - oggetto.giacenza
        if differenza:
            effetti.append(RigaEffetto(oggetto.id, differenza, oggetto.id))

    if not effetti:
        raise ErroreMovimento("Le giacenze coincidono gia': nulla da rettificare.")

    righe = [
        RigaRichiesta(effetto.oggetto_id, abs(effetto.quantita)) for effetto in effetti
    ]
    movimento = _scrivi_movimento(
        sessione,
        tipo=TipoMovimento.GIUSTIFICAZIONE,
        righe=righe,
        effetti=effetti,
        quantita_richiesta={e.oggetto_id: e.quantita for e in effetti},
        note=nota,
        origine=origine,
    )
    _aggiorna_giacenze(sessione, effetti)
    sessione.flush()

    return Risultato(movimento_id=movimento.id, forzato=False, effetti=effetti)


def ricalcola_giacenze(sessione: Session) -> dict[int, int]:
    """Ricostruisce ogni giacenza dal registro dei movimenti.

    Funzione di manutenzione: il registro e' la verita', `oggetto.giacenza` e'
    un valore materializzato per comodita' dei report. Se un utente tocca il
    database a mano, qui si rimette tutto a posto.
    """
    totali: dict[int, int] = {}
    for riga in sessione.scalars(select(MovimentoRiga).where(_sono_effetto())):
        totali[riga.oggetto_id] = totali.get(riga.oggetto_id, 0) + riga.quantita

    oggetti = list(sessione.scalars(select(Oggetto)))
    for oggetto in oggetti:
        nuova = totali.get(oggetto.id, 0)
        if nuova != oggetto.giacenza:
            oggetto.giacenza = nuova

    sessione.flush()
    return {o.id: totali.get(o.id, 0) for o in oggetti}


def _etichetta(sessione: Session, oggetto_id: int) -> str:
    oggetto = sessione.get(Oggetto, oggetto_id)
    return f"{oggetto.codice}" if oggetto else str(oggetto_id)
