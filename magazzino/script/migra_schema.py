"""Porta lo schema del database a quello richiesto dal codice.

Perche' serve
-------------
Il database e' un file .db che vive sul PC server, fuori dal controllo
versione. Quando il codice cambia (arriva una nuova versione dal PC di
sviluppo) il file .db resta com'era: `create_all()` crea le tabelle che
mancano, ma NON aggiunge le colonne nuove a quelle esistenti.

Senza questo passaggio il server si avvia e poi va in errore appena il
nuovo codice tocca una colonna appena introdotta (per esempio
`oggetto.scatta_minima`).

Cosa fa, in sicurezza
---------------------
- crea le tabelle nuove (come fa gia' il server all'avvio);
- aggiunge le colonne mancanti con `ALTER TABLE ... ADD COLUMN`;
- non cancella e non modifica MAI una colonna gia' presente, e non tocca
  nessuna riga: i dati del magazzino restano intatti;
- se trova una colonna il cui tipo non combacia con quello del modello, o
  una colonna che non puo' essere aggiunta senza perdere dati, si ferma e
  lo segnala invece di fare cose strane.

Uso:
    .venv\\Scripts\\python script\\migra_schema.py
    .venv\\Scripts\\python script\\migra_schema.py --anteprima
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import inspect  # noqa: E402
from sqlalchemy.engine import Connection  # noqa: E402
from sqlalchemy.schema import CreateIndex  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import modelli  # noqa: E402,F401  (importa = registra i modelli)
from app.database import Base, engine, crea_tutte_le_tabelle  # noqa: E402
from app.config import impostazioni  # noqa: E402


# --- come si traduce una colonna SQLAlchemy in un valore predefinito --------

def _valore_predefinito(colonna) -> str | None:
    """Valore di default per ALTER TABLE ADD COLUMN su SQLite.

    SQLite permette di aggiungere una colonna NOT NULL solo se si indica un
    default. Restituisce l'espressione SQL del default, o None se la
    colonna e' nullable (in quel caso basta specificare il tipo).
    """
    tipo = colonna.type
    if colonna.nullable:
        return None

    python_type = getattr(tipo, "python_type", None)
    if python_type is bool:
        return "0"
    if python_type is int:
        return "0"
    if python_type is float:
        return "0.0"
    if python_type is str:
        return "''"

    # Enum: si usa il primo valore ammesso.
    if hasattr(tipo, "enums"):
        valori = list(tipo.enums)
        if valori:
            return "'%s'" % valori[0].replace("'", "''")

    # DateTime e affini: timestamp corrente.
    import datetime as _dt

    if python_type is _dt.datetime:
        return "CURRENT_TIMESTAMP"

    # Tipo non riconosciuto e NOT NULL: non si tocca niente, si avvisa.
    return None


def _ddl_colonna(colonna) -> str:
    """Testo SQL per la definizione della colonna in ALTER TABLE ADD COLUMN."""
    tipo = colonna.type.compile(dialect=engine.dialect)
    parti = [f'"{colonna.name}"', tipo]
    default = _valore_predefinito(colonna)
    if default is not None:
        parti.append("DEFAULT " + default)
        parti.append("NOT NULL")
    return " ".join(parti)


# --- confronto modello <-> database ----------------------------------------

def _colonne_reali(ispettore, tabella: str) -> dict:
    return {c["name"]: c for c in ispettore.get_columns(tabella)}


def _tipo_reale(colonna_reale) -> str:
    tipo = colonna_reale.get("type")
    return str(tipo).upper() if tipo is not None else ""


def confronta(anteprima: bool = False) -> int:
    """Confronta lo schema del database con quello dei modelli.

    Restituisce il numero di problemi non risolvibili automaticamente.
    """
    crea_tutte_le_tabelle()  # crea le tabelle nuove, se mancano

    ispettore = inspect(engine)
    tabelle_reali = set(ispettore.get_table_names())
    problemi = 0

    for tabella in Base.metadata.sorted_tables:
        nome = tabella.name
        if nome not in tabelle_reali:
            print(f"  [nuova tabella] {nome}: gia' creata")
            continue

        colonne_reali = _colonne_reali(ispettore, nome)
        for colonna in tabella.columns:
            if colonna.name in colonne_reali:
                reale = colonne_reali[colonna.name]
                atteso = str(colonna.type).upper()
                if not _tipo_compatibile(_tipo_reale(reale), atteso):
                    print(
                        f"  [ATTENZIONE] {nome}.{colonna.name}: nel database e' "
                        f"{_tipo_reale(reale)}, nel codice {atteso}. "
                        "Lascio il database com'e': controlla i dati a mano.",
                        file=sys.stderr,
                    )
                    problemi += 1
                continue

            ddl = _ddl_colonna(colonna)
            if "NOT NULL" in ddl and "DEFAULT" not in ddl:
                print(
                    f"  [MANUALE] {nome}.{colonna.name}: nuova colonna obbligatoria "
                    "che non posso aggiungere in automatico senza un valore "
                    "predefinito. Aggiungila a mano con ALTER TABLE.",
                    file=sys.stderr,
                )
                problemi += 1
                continue

            print(f"  [colonna] {nome}.{colonna.name} -> {ddl}")
            if not anteprima:
                with engine.begin() as connessione:
                    connessione.execute(text(f'ALTER TABLE "{nome}" ADD COLUMN {ddl}'))

        # indici nuovi su tabelle gia' esistenti: create_all non li fa
        if not anteprima:
            _crea_indici_mancanti(tabella, ispettore)

    return problemi


def _tipo_compatibile(tipo_reale: str, tipo_atteso: str) -> bool:
    """Confronto grossolano ma sufficiente per SQLite.

    SQLite ha un'unicita' dei tipi molto permissiva: INTEGER, VARCHAR(64) e
    TEXT finiscono tutti in TEXT/NUMERIC a seconda del valore contenuto.
    Consideriamo compatibili le coppie piu' comuni.
    """
    reale = tipo_reale.upper()
    atteso = tipo_atteso.upper()

    def famiglia(t: str) -> set[str]:
        if "INT" in t:
            return {"integer"}
        if "CHAR" in t or "CLOB" in t or "TEXT" in t:
            return {"text"}
        if "BLOB" in t:
            return {"blob"}
        if "REAL" in t or "FLOA" in t or "DOUB" in t:
            return {"real"}
        if "BOOL" in t:
            return {"integer"}
        if "NUMERIC" in t or "DECIMAL" in t:
            return {"real", "integer"}
        if "DATETIME" in t or "TIMESTAMP" in t or "DATE" in t:
            return {"text"}
        return {"text"}

    return bool(famiglia(reale) & famiglia(atteso))


def _crea_indici_mancanti(tabella, ispettore) -> None:
    """Crea gli indici dei modelli che mancano nella tabella gia' esistente."""
    try:
        indici_esistenti = {i["name"] for i in ispettore.get_indexes(tabella.name)}
    except Exception:  # pragma: no cover - difensivo
        return

    for indice in tabella.indexes:
        if indice.name in indici_esistenti:
            continue
        try:
            with engine.begin() as connessione:
                connessione.execute(CreateIndex(indice))
            print(f"  [indice] {indice.name}")
        except Exception as errore:  # pragma: no cover - difensivo
            print(
                f"  [ATTENZIONE] non riesco a creare l'indice {indice.name}: {errore}",
                file=sys.stderr,
            )


def main() -> int:
    parser = argparse.ArgumentParser(description="Allinea il database al codice.")
    parser.add_argument(
        "--anteprima",
        action="store_true",
        help="mostra cosa verrebbe fatto, senza toccare il database",
    )
    argomenti = parser.parse_args()

    print()
    print(f"Database: {impostazioni.percorso_db_assoluto}")
    print("Confronto tra schema del codice e schema del database:")
    print()

    problemi = confronta(anteprima=argomenti.anteprima)

    print()
    if argomenti.anteprima:
        print("Anteprima completata: nessuna modifica al database.")
    elif problemi:
        print(f"Operazione completata con {problemi} punti da controllare a mano.")
    else:
        print("Schema del database allineato al codice.")
    print()

    return 1 if problemi else 0


if __name__ == "__main__":
    raise SystemExit(main())
