r"""Motore del pacchetto di installazione offline (niente rete, niente GitHub).

Questo modulo e' la parte testabile degli script di installazione:
genera e verifica manifest.json (hash SHA-256 di ogni file), confronta
le versioni, copia il codice preservando i file locali del PC aziendale
(.env, dati/, certificati/, backup/, .venv/, strumenti/) e fa lo snapshot
del codice precedente per il rollback in caso di errore durante
l'aggiornamento.

Uso da riga di comando:
    python script\pacchetto.py verifica <cartella-pacchetto>
    python script\pacchetto.py genera-manifest <cartella> <versione> <commit> <schema> <python>
    python script\pacchetto.py installa <cartella-pacchetto> <destinazione>
    python script\pacchetto.py aggiorna <cartella-pacchetto> <destinazione>
    python script\pacchetto.py schema <cartella-magazzino>
    python script\pacchetto.py controlla-versione <pacchetto> <destinazione>

Gli script PowerShell (installa_pacchetto.ps1, aggiorna_pacchetto.ps1,
crea_pacchetto.ps1) chiamano questi comandi: qui sta la logica sul
contenuto dei file, negli script PowerShell sta l'amministrazione
di Windows (Python, firewall, certificati, servizi).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

# Cartelle e file che non devono MAI entrare nel pacchetto: sono locali
# al PC aziendale (ambiente, configurazione, database, chiavi private).
CARTELLE_VIETATE = {
    ".git",
    ".venv",
    "dati",
    "certificati",
    "backup",
    "__pycache__",
    "node_modules",
    ".pytest_cache",
    "_archivio",
    "feedback",
    "magazzino.egg-info",
}
FILE_VIETATI = {".env", "opencode.jsonc", "github.md"}

# Quello che il pacchetto sostituisce a ogni aggiornamento.
CARTELLE_CODICE = ("app", "script", "deploy", "tests")
FILE_CODICE = ("pyproject.toml", ".env.example", "requirements.lock", "VERSION")

# Quello che resta sempre sul PC aziendale, mai toccato dalla copia.
CARTELLE_PRESERVATE = CARTELLE_VIETATE & {
    ".venv",
    "dati",
    "certificati",
    "backup",
}

MANIFEST_NOME = "manifest.json"
VERSIONE_NOME = "VERSION"

_RIGA_WHEEL = re.compile(
    r"^(?P<nome>[A-Za-z0-9_.]+)-(?P<versione>[^-]+)-"
    r"(?P<tag>[^-]+)-(?P<abi>[^-]+)-(?P<piattaforma>.+)\.whl$"
)


class ErrorePacchetto(Exception):
    """Un problema del pacchetto o dell'aggiornamento, spiegato all'utente."""


# --- hash e manifest -------------------------------------------------------


def sha256_file(percorso: Path) -> str:
    h = hashlib.sha256()
    with percorso.open("rb") as f:
        for blocco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(blocco)
    return h.hexdigest()


def percorso_relativo(cartella: Path, percorso: Path) -> str:
    return percorso.relative_to(cartella).as_posix()


def elenca_file(cartella: Path) -> list[Path]:
    """Tutti i file sotto cartella, escluso manifest.json alla radice."""
    cartella = Path(cartella)
    risultato = []
    for percorso in sorted(cartella.rglob("*")):
        if percorso.is_file():
            if percorso.parent == cartella and percorso.name == MANIFEST_NOME:
                continue
            risultato.append(percorso)
    return risultato


def files_vietati(cartella: Path) -> list[str]:
    """Percorsi relativi vietati presenti sotto cartella (segreti o locali)."""
    cartella = Path(cartella)
    problemi = []
    for percorso in cartella.rglob("*"):
        rel = percorso.relative_to(cartella)
        if any(parte in CARTELLE_VIETATE for parte in rel.parts):
            # segnala solo la cartella vietata piu' alta, non ogni file sotto
            if percorso.is_dir():
                problemi.append(rel.as_posix() + "/")
            continue
        if percorso.is_file():
            if percorso.name in FILE_VIETATI:
                problemi.append(rel.as_posix())
            elif percorso.suffix == ".pyc":
                problemi.append(rel.as_posix())
    # niente doppioni padre/figlio
    puliti = []
    for p in problemi:
        if not any(p != q and p.startswith(q) for q in problemi):
            if p not in puliti:
                puliti.append(p)
    return sorted(puliti)


def genera_manifest(
    cartella: Path,
    versione: str,
    commit: str,
    schema_atteso: str,
    python_richiesta: str,
) -> dict:
    """Scrive manifest.json con l'hash di ogni file (tranne se stesso)."""
    cartella = Path(cartella)
    vietati = files_vietati(cartella)
    if vietati:
        raise ErrorePacchetto(
            "file vietati nel pacchetto, rimossi prima di creare il manifest: "
            + ", ".join(vietati)
        )
    adesso = datetime.now()
    manifest = {
        "versione": versione,
        "commit": commit,
        "data": adesso.date().isoformat(),
        "data_ora": adesso.replace(microsecond=0).isoformat(),
        "schema_atteso": schema_atteso,
        "python_richiesta": python_richiesta,
        "file": {
            percorso_relativo(cartella, p): sha256_file(p)
            for p in elenca_file(cartella)
        },
    }
    (cartella / MANIFEST_NOME).write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return manifest


def leggi_manifest(cartella: Path) -> dict:
    percorso = Path(cartella) / MANIFEST_NOME
    if not percorso.is_file():
        raise ErrorePacchetto(f"manca {MANIFEST_NOME} in {cartella}")
    try:
        return json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as errore:
        raise ErrorePacchetto(f"{MANIFEST_NOME} illeggibile: {errore}") from errore


def verifica_pacchetto(cartella: Path) -> list[str]:
    """Elenco degli errori del pacchetto; lista vuota = pacchetto a posto."""
    cartella = Path(cartella)
    errori: list[str] = []
    if not cartella.is_dir():
        return [f"cartella pacchetto inesistente: {cartella}"]

    for vietato in files_vietati(cartella):
        errori.append(f"file vietato nel pacchetto: {vietato}")

    try:
        manifest = leggi_manifest(cartella)
    except ErrorePacchetto as errore:
        return errori + [str(errore)]

    versione_file = leggi_versione(cartella)
    if not versione_file:
        errori.append("manca il file VERSION alla radice del pacchetto")
    elif versione_file["versione"] != manifest.get("versione"):
        errori.append(
            "VERSION e manifest.json non concordano: "
            f"{versione_file['versione']} contro {manifest.get('versione')}"
        )

    elencati: dict = manifest.get("file") or {}
    presenti = {
        percorso_relativo(cartella, p): sha256_file(p) for p in elenca_file(cartella)
    }
    for nome, atteso in elencati.items():
        if nome not in presenti:
            errori.append(f"file del manifest assente: {nome}")
        elif presenti[nome] != atteso:
            errori.append(f"hash diverso da manifest.json: {nome}")
    for nome in presenti:
        if nome not in elencati:
            errori.append(f"file non presente nel manifest: {nome}")

    # i pezzi indispensabili
    indispensabili = [
        "magazzino/pyproject.toml",
        "magazzino/app",
        "magazzino/script/pacchetto.py",
    ]
    for necessario in indispensabili:
        if necessario == "magazzino/app":
            if not (cartella / "magazzino" / "app").is_dir():
                errori.append("manca la cartella del codice: magazzino/app")
        elif not (cartella / necessario).is_file():
            errori.append(f"manca il file indispensabile: {necessario}")
    abi = "cp" + str(manifest.get("python_richiesta") or "3.12").replace(".", "")
    errori.extend(controlla_wheelhouse(cartella / "wheels", abi_atteso=abi))

    return errori


# --- versione --------------------------------------------------------------


def leggi_versione(cartella: Path) -> dict:
    """Legge VERSION: prima riga 'AAAA.MM.GG-<commit7>', poi chiave=valore."""
    percorso = Path(cartella) / VERSIONE_NOME
    if not percorso.is_file():
        return {}
    righe = [
        r.strip().lstrip("\ufeff")
        for r in percorso.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        if r.strip()
    ]
    if not righe:
        return {}
    dati = {"versione": righe[0]}
    for riga in righe[1:]:
        if "=" in riga:
            chiave, valore = riga.split("=", 1)
            dati[chiave.strip()] = valore.strip()
    return dati


def versione_rifiutata(nuova: dict, installata: dict) -> bool:
    """True se il pacchetto e' uguale o piu' vecchio dell'installato.

    Senza VERSION installata (vecchia installazione da copia manuale)
    si aggiorna sempre: e' l'adozione dell'installazione esistente.
    """
    if not installata.get("versione") or not nuova.get("versione"):
        return False
    if nuova["versione"] == installata["versione"]:
        # stessa stringa: potrebbe essere una ricompilazione piu' tarda
        # dello stesso commit stesso giorno; decidono le date di build.
        if nuova.get("data") and installata.get("data"):
            return nuova["data"] <= installata["data"]
        return True
    data_nuova = nuova["versione"].split("-", 1)[0]
    data_vecchia = installata["versione"].split("-", 1)[0]
    if data_nuova < data_vecchia:
        return True
    if data_nuova == data_vecchia and nuova.get("data") and installata.get("data"):
        return nuova["data"] <= installata["data"]
    return False


# --- wheelhouse ------------------------------------------------------------


def controlla_wheelhouse(cartella_wheels: Path, abi_atteso: str = "cp312") -> list[str]:
    """Errori se una wheel non e' per Windows/abi atteso o mancano le wheel."""
    cartella_wheels = Path(cartella_wheels)
    errori: list[str] = []
    if not cartella_wheels.is_dir():
        return [f"cartella wheelhouse inesistente: {cartella_wheels}"]
    ruote = sorted(cartella_wheels.glob("*.whl"))
    if not ruote:
        return [f"wheelhouse vuota: {cartella_wheels}"]
    for ruota in ruote:
        m = _RIGA_WHEEL.match(ruota.name)
        if not m:
            errori.append(f"nome wheel illeggibile: {ruota.name}")
            continue
        # wheel universali (abi "none", es. py3-none-any) e stable ABI
        # (abi3, valide anche su versioni successive) vanno bene; le altre
        # devono dichiarare l'abi atteso
        abi = m.group("abi")
        if abi not in ("none", "abi3") and abi_atteso not in abi.split("."):
            errori.append(
                f"wheel per un'altra versione di Python: {ruota.name} "
                f"(atteso abi {abi_atteso})"
            )
        piattaforma = m.group("piattaforma")
        if piattaforma != "any" and "win_amd64" not in piattaforma:
            errori.append(f"wheel non per Windows a 64 bit: {ruota.name}")
    return errori


# --- schema del database ---------------------------------------------------


def impronta_schema(cartella_magazzino: Path) -> str:
    """Impronta dello schema atteso dai modelli: tabelle, colonne, tipi."""
    import importlib

    cartella_magazzino = Path(cartella_magazzino)
    inserita = str(cartella_magazzino)
    if inserita not in sys.path:
        sys.path.insert(0, inserita)
    try:
        importlib.import_module("app.modelli")
        database = importlib.import_module("app.database")
        parti = []
        for tabella in sorted(database.Base.metadata.sorted_tables, key=lambda t: t.name):
            colonne = ",".join(
                f"{c.name}:{c.type}" for c in tabella.columns
            )
            parti.append(f"{tabella.name}({colonne})")
        return hashlib.sha256("\n".join(parti).encode("utf-8")).hexdigest()
    finally:
        if inserita in sys.path:
            sys.path.remove(inserita)


# --- copia del codice (installa / aggiorna con rollback) -------------------


def _ignora(_cartella: str, nomi: list[str]) -> list[str]:
    return [
        n
        for n in nomi
        if n == "__pycache__" or n.endswith(".pyc") or n == ".pytest_cache"
    ]


def copia_codice(sorgente: Path, destinazione: Path) -> list[str]:
    """Sostituisce codice e script, senza toccare i file preservati."""
    sorgente = Path(sorgente)
    destinazione = Path(destinazione)
    if not (sorgente / "pyproject.toml").is_file():
        raise ErrorePacchetto(
            f"sorgente non valida (manca pyproject.toml): {sorgente}"
        )
    destinazione.mkdir(parents=True, exist_ok=True)
    copiati: list[str] = []
    for nome in CARTELLE_CODICE:
        origine = sorgente / nome
        if not origine.is_dir():
            continue
        meta = destinazione / nome
        if meta.is_dir():
            shutil.rmtree(meta)
        shutil.copytree(origine, meta, ignore=_ignora)
        copiati.append(nome + "/")
    for nome in FILE_CODICE:
        origine = sorgente / nome
        if origine.is_file():
            shutil.copy2(origine, destinazione / nome)
            copiati.append(nome)
    return copiati


def snapshot_codice(destinazione: Path, cartella_snapshot: Path) -> Path | None:
    """Copia dell'attuale codice prima dell'aggiornamento (per il rollback)."""
    destinazione = Path(destinazione)
    cartella_snapshot = Path(cartella_snapshot)
    presenti = [
        n
        for n in (*CARTELLE_CODICE, *FILE_CODICE)
        if (destinazione / n).exists()
    ]
    if not presenti:
        return None
    cartella_snapshot.mkdir(parents=True, exist_ok=True)
    for nome in presenti:
        origine = destinazione / nome
        meta = cartella_snapshot / nome
        if origine.is_dir():
            shutil.copytree(origine, meta, ignore=_ignora)
        else:
            shutil.copy2(origine, meta)
    return cartella_snapshot


def ripristina_snapshot(cartella_snapshot: Path, destinazione: Path) -> None:
    """Rimette il codice dello snapshot al posto del codice attuale."""
    cartella_snapshot = Path(cartella_snapshot)
    destinazione = Path(destinazione)
    for nome in (*CARTELLE_CODICE, *FILE_CODICE):
        meta = destinazione / nome
        origine = cartella_snapshot / nome
        if meta.is_dir():
            shutil.rmtree(meta)
        elif meta.is_file():
            meta.unlink()
        if origine.is_dir():
            shutil.copytree(origine, meta, ignore=_ignora)
        elif origine.is_file():
            meta.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origine, meta)


def installa(pacchetto: Path, destinazione: Path) -> list[str]:
    pacchetto = Path(pacchetto)
    destinazione = Path(destinazione)
    errori = verifica_pacchetto(pacchetto)
    if errori:
        raise ErrorePacchetto("pacchetto non valido:\n  " + "\n  ".join(errori))
    return copia_codice(pacchetto / "magazzino", destinazione)


def aggiorna(
    pacchetto: Path,
    destinazione: Path,
    dopo_copia=None,
    *,
    forza: bool = False,
) -> Path | None:
    """Aggiorna il codice: snapshot, copia, rollback se qualcosa fallisce.

    Restituisce la cartella dello snapshot (per sapere dove sta la copia
    del codice precedente), oppure None se non c'era codice precedente.
    `dopo_copia` serve ai test per simulare un errore a copia avvenuta.
    `forza` permette di reinstallare la stessa versione (riparazione).
    """
    pacchetto = Path(pacchetto)
    destinazione = Path(destinazione)
    errori = verifica_pacchetto(pacchetto)
    if errori:
        raise ErrorePacchetto("pacchetto non valido:\n  " + "\n  ".join(errori))
    nuova = leggi_versione(pacchetto)
    installata = leggi_versione(destinazione)
    if not forza and versione_rifiutata(nuova, installata):
        raise ErrorePacchetto(
            "versione gia' installata o piu' recente: "
            f"installata {installata.get('versione')}, pacchetto "
            f"{nuova.get('versione')}. Nessuna modifica fatta."
        )
    marca = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    snapshot = destinazione / "backup" / f"codice-precedente-{marca}"
    fatto = snapshot_codice(destinazione, snapshot)
    try:
        copia_codice(pacchetto / "magazzino", destinazione)
        if dopo_copia is not None:
            dopo_copia()
    except Exception as errore:
        if fatto is not None:
            ripristina_snapshot(fatto, destinazione)
        raise ErrorePacchetto(
            f"aggiornamento fallito ({errore}); codice precedente ripristinato"
        ) from errore
    return fatto


# --- riga di comando -------------------------------------------------------


def _cmd_verifica(argomenti) -> int:
    errori = verifica_pacchetto(Path(argomenti.cartella))
    if errori:
        for errore in errori:
            print(f"ERRORE: {errore}")
        return 1
    print("OK: pacchetto integro e completo.")
    return 0


def _cmd_genera_manifest(argomenti) -> int:
    manifest = genera_manifest(
        Path(argomenti.cartella),
        argomenti.versione,
        argomenti.commit,
        argomenti.schema,
        argomenti.python,
    )
    print(f"manifest scritto: {len(manifest['file'])} file")
    print("SCHEMA=" + manifest["schema_atteso"])
    return 0


def _cmd_installa_o_aggiorna(argomenti, aggiorna_funz) -> int:
    try:
        esito = aggiorna_funz(Path(argomenti.pacchetto), Path(argomenti.destinazione))
    except ErrorePacchetto as errore:
        print(f"ERRORE: {errore}")
        return 1
    if isinstance(esito, Path):
        print(f"SNAPSHOT={esito}")
    else:
        for voce in esito:
            print(f"copiato: {voce}")
    print("OK")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sott = parser.add_subparsers(dest="comando", required=True)

    p = sott.add_parser("verifica")
    p.add_argument("cartella")
    p.set_defaults(funzione=_cmd_verifica)

    p = sott.add_parser("genera-manifest")
    p.add_argument("cartella")
    p.add_argument("versione")
    p.add_argument("commit")
    p.add_argument("schema")
    p.add_argument("python")
    p.set_defaults(funzione=_cmd_genera_manifest)

    p = sott.add_parser("installa")
    p.add_argument("pacchetto")
    p.add_argument("destinazione")
    p.set_defaults(funzione=lambda a: _cmd_installa_o_aggiorna(a, installa))

    p = sott.add_parser("aggiorna")
    p.add_argument("pacchetto")
    p.add_argument("destinazione")
    p.add_argument(
        "--forza",
        action="store_true",
        help="accetta anche la stessa versione (riparazione)",
    )
    p.set_defaults(
        funzione=lambda a: _cmd_installa_o_aggiorna(
            a,
            lambda pacchetto, destinazione: aggiorna(
                pacchetto, destinazione, forza=a.forza
            ),
        )
    )

    def _ripristina(a) -> int:
        ripristina_snapshot(Path(a.snapshot), Path(a.destinazione))
        print("OK: snapshot ripristinato")
        return 0

    p = sott.add_parser("ripristina")
    p.add_argument("snapshot")
    p.add_argument("destinazione")
    p.set_defaults(funzione=_ripristina)

    p = sott.add_parser("schema")
    p.add_argument("cartella_magazzino")
    p.set_defaults(
        funzione=lambda a: print(impronta_schema(Path(a.cartella_magazzino))) or 0
    )

    def _controlla(a) -> int:
        nuova = leggi_versione(Path(a.pacchetto))
        installata = leggi_versione(Path(a.destinazione))
        if versione_rifiutata(nuova, installata):
            print(
                "RIFIUTATA: pacchetto "
                + (nuova.get("versione") or "?")
                + ", installato "
                + (installata.get("versione") or "(nessuna versione, "
                "installazione precedente al pacchetto)")
            )
            return 1
        print("ACCETTABILE")
        return 0

    p = sott.add_parser("controlla-versione")
    p.add_argument("pacchetto")
    p.add_argument("destinazione")
    p.set_defaults(funzione=_controlla)

    argomenti = parser.parse_args(argv)
    return argomenti.funzione(argomenti)


if __name__ == "__main__":
    raise SystemExit(main())
