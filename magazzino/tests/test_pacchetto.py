"""Test del pacchetto di installazione offline (script/pacchetto.py).

Coprono i punti della sezione 12.1 del piano: niente segreti nel
pacchetto, codice necessario presente, hash del manifest, versione e
commit, wheelhouse per Windows, nessuno script che scarica codice
dalla rete, rifiuto delle versioni vecchie, preservazione di
.env/dati/certificati, rollback su errore, rifiuto dei file manomessi.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import zipfile
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parent.parent  # cartella magazzino\


def carica_pacchetto():
    percorso = RADICE / "script" / "pacchetto.py"
    spec = importlib.util.spec_from_file_location("pacchetto", percorso)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


pacchetto = carica_pacchetto()

VERSIONE_FINTA = "2026.12.18-abcdef1"
COMMIT_FINTO = "abcdef1234567890abcdef1234567890abcdef12"


def scrivi(pacchetto_dir: Path, rel: str, contenuto: str) -> Path:
    percorso = pacchetto_dir / rel
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text(contenuto, encoding="utf-8")
    return percorso


def crea_pacchetto_finto(cartella: Path) -> Path:
    """Un pacchetto minimo ma completo, con lo stesso layout di produzione."""
    scrivi(
        cartella,
        "magazzino/app/main.py",
        "# codice finto\n",
    )
    scrivi(cartella, "magazzino/app/server.py", "# server finto\n")
    # il vero script del motore: l'installer lo usa dalla sorgente
    destinazione_motore = cartella / "magazzino" / "script"
    destinazione_motore.mkdir(parents=True, exist_ok=True)
    shutil.copy2(RADICE / "script" / "pacchetto.py", destinazione_motore / "pacchetto.py")
    scrivi(cartella, "magazzino/script/avvia_server.bat", "@echo off\n")
    scrivi(cartella, "magazzino/pyproject.toml", '[project]\nname = "magazzino"\n')
    scrivi(cartella, "magazzino/.env.example", "NOME_AZIENDA=\n")
    scrivi(cartella, "magazzino/requirements.lock", "fastapi==0.143.2\n")
    scrivi(cartella, "magazzino/deploy/ISTRUZIONI.md", "istruzioni\n")
    scrivi(cartella, "magazzino/tests/test_esempio.py", "def test_ok():\n    pass\n")
    scrivi(
        cartella,
        "wheels/fastapi-0.143.2-py3-none-any.whl",
        "wheel finta\n",
    )
    scrivi(cartella, "installa_magazzino.bat", "@echo off\n")
    scrivi(cartella, "aggiorna_magazzino.bat", "@echo off\n")
    scrivi(
        cartella,
        "VERSION",
        f"{VERSIONE_FINTA}\ncommit={COMMIT_FINTO}\ndata=2026-12-18T10:00:00\n",
    )
    scrivi(
        cartella,
        "magazzino/VERSION",
        f"{VERSIONE_FINTA}\ncommit={COMMIT_FINTO}\ndata=2026-12-18T10:00:00\n",
    )
    pacchetto.genera_manifest(cartella, VERSIONE_FINTA, COMMIT_FINTO, "schema-finto", "3.12")
    return cartella


def zip_pacchetto(cartella: Path, destinazione: Path) -> Path:
    with zipfile.ZipFile(destinazione, "w", zipfile.ZIP_DEFLATED) as z:
        for percorso in sorted(cartella.rglob("*")):
            if percorso.is_file():
                z.write(percorso, percorso.relative_to(cartella).as_posix())
    return destinazione


# --- 1. niente segreti -------------------------------------------------------


def test_il_pacchetto_non_contiene_segreti(tmp_path):
    cartella = crea_pacchetto_finto(tmp_path / "pacchetto")
    # infila i file che non devono mai entrare
    scrivi(cartella, "magazzino/.env", "NOME_AZIENDA=Segreto\n")
    scrivi(cartella, "magazzino/dati/magazzino.db", "dati veri")
    scrivi(cartella, "magazzino/certificati/magazzino-key.pem", "chiave privata")
    scrivi(cartella, "magazzino/.venv/pyvenv.cfg", "home = casa")

    errori = pacchetto.verifica_pacchetto(cartella)
    testo = "\n".join(errori)
    assert "magazzino/.env" in testo
    assert "magazzino/dati/" in testo
    assert "magazzino/certificati/" in testo
    assert "magazzino/.venv/" in testo
    # e genera_manifest si rifiuta di chiudere un pacchetto con segreti
    with pytest.raises(pacchetto.ErrorePacchetto):
        pacchetto.genera_manifest(cartella, VERSIONE_FINTA, COMMIT_FINTO, "x", "3.12")


# --- 2. codice necessario ----------------------------------------------------


def test_il_pacchetto_contiene_il_codice_necessario(tmp_path):
    cartella = crea_pacchetto_finto(tmp_path / "pacchetto")
    for necessario in (
        "magazzino/app/main.py",
        "magazzino/script/pacchetto.py",
        "magazzino/pyproject.toml",
        "VERSION",
        "manifest.json",
    ):
        assert (cartella / necessario).is_file(), necessario
    assert pacchetto.verifica_pacchetto(cartella) == []


def test_gli_script_di_installazione_esistono_nel_progetto():
    for nome in (
        "crea_pacchetto.ps1",
        "installa_pacchetto.ps1",
        "installa_pacchetto.bat",
        "aggiorna_pacchetto.ps1",
        "aggiorna_pacchetto.bat",
        "verifica_pacchetto.ps1",
        "pacchetto.py",
        "avvio_automatico.ps1",
        "avvio_automatico.bat",
    ):
        assert (RADICE / "script" / nome).is_file(), nome


def test_avvio_automatico_configurato_da_tutte_le_vie():
    """Installazione/aggiornamento da pacchetto e da script GitHub creano il task."""
    radice_repo = RADICE.parent
    for rel in (
        "magazzino/script/installa_pacchetto.ps1",
        "magazzino/script/aggiorna_pacchetto.ps1",
        "installazione_pc_aziendale/03_installa_magazzino.bat",
        "installazione_pc_aziendale/aggiorna_da_github.ps1",
    ):
        testo = (radice_repo / rel).read_text(encoding="utf-8", errors="replace")
        assert "avvio_automatico" in testo, rel

    aggiorna = (
        radice_repo / "magazzino" / "script" / "aggiorna.ps1"
    ).read_text(encoding="utf-8", errors="replace")
    assert "aggiorna_da_github.ps1" in aggiorna
    assert "aggiorna_pacchetto.ps1" in aggiorna

    configurazione = (
        radice_repo / "magazzino" / "script" / "avvio_automatico.ps1"
    ).read_text(encoding="utf-8", errors="replace")
    assert "New-ScheduledTaskTrigger -AtStartup" in configurazione
    assert "pythonw.exe" in configurazione
    assert "-UserId 'SYSTEM'" in configurazione
    assert "-Argument '-m app.server'" in configurazione
    assert "onlogon" not in configurazione.lower()


# --- 3. hash del manifest -----------------------------------------------------


def test_manifest_hash_coincidono(tmp_path):
    cartella = crea_pacchetto_finto(tmp_path / "pacchetto")
    manifest = pacchetto.leggi_manifest(cartella)
    for nome, atteso in manifest["file"].items():
        reale = hashlib.sha256((cartella / nome).read_bytes()).hexdigest()
        assert reale == atteso, nome


# --- 4. versione e commit ------------------------------------------------------


def test_versione_e_commit_nel_pacchetto(tmp_path):
    cartella = crea_pacchetto_finto(tmp_path / "pacchetto")
    manifest = pacchetto.leggi_manifest(cartella)
    assert manifest["versione"] == VERSIONE_FINTA
    assert manifest["commit"] == COMMIT_FINTO
    assert manifest["python_richiesta"] == "3.12"
    assert manifest["schema_atteso"]
    versione = pacchetto.leggi_versione(cartella)
    assert versione["versione"] == VERSIONE_FINTA
    assert versione["commit"] == COMMIT_FINTO


# --- 5. wheelhouse ---------------------------------------------------------------


def test_wheelhouse_completa(tmp_path):
    wheels = tmp_path / "wheels"
    wheels.mkdir()
    (wheels / "sqlalchemy-2.1.4-cp312-cp312-win_amd64.whl").write_bytes(b"x")
    (wheels / "fastapi-0.143.2-py3-none-any.whl").write_bytes(b"x")
    # abi3 e' la stable ABI: una wheel cp310-abi3 vale anche sulla 3.12
    (wheels / "watchfiles-1.3.0-cp310-abi3-win_amd64.whl").write_bytes(b"x")
    # py3-none-any e' universale: va bene anche sulla 3.12
    assert pacchetto.controlla_wheelhouse(wheels, abi_atteso="cp312") == []
    (wheels / "httptools-0.9.0-cp313-cp313-win_amd64.whl").write_bytes(b"x")
    errori = pacchetto.controlla_wheelhouse(wheels, abi_atteso="cp312")
    assert any("cp313" in e for e in errori)


def test_verifica_pacchetto_rifiuta_wheel_di_altra_versione(tmp_path):
    cartella = crea_pacchetto_finto(tmp_path / "pacchetto")
    (cartella / "wheels" / "sqlalchemy-2.1.4-cp313-cp313-win_amd64.whl").write_bytes(b"x")
    pacchetto.genera_manifest(cartella, VERSIONE_FINTA, COMMIT_FINTO, "schema-finto", "3.12")
    errori = pacchetto.verifica_pacchetto(cartella)
    assert any("cp313" in e for e in errori)


def test_requirements_lock_esiste_e_blocca_le_versioni():
    lock = RADICE / "requirements.lock"
    assert lock.is_file()
    righe = [
        r.strip()
        for r in lock.read_text(encoding="utf-8").splitlines()
        if r.strip() and not r.strip().startswith("#")
    ]
    assert righe, "requirements.lock vuoto"
    for riga in righe:
        assert "==" in riga, f"versione non bloccata: {riga}"


# --- 6. niente dipendenza dalla rete --------------------------------------------


def test_il_pacchetto_non_dipende_da_git():
    pattern = re.compile(
        r"\bgit\s+(clone|pull|fetch|push|checkout)\b|Get-Command\s+git\b|"
        r"git\.exe|github\.com/iglinax",
        re.IGNORECASE,
    )
    for percorso in sorted((RADICE / "script").rglob("*")):
        if percorso.suffix.lower() not in (".ps1", ".bat", ".py"):
            continue
        if percorso.name == "crea_pacchetto.ps1":
            continue  # gira solo sul PC di sviluppo: usa git per leggere il commit
        testo = percorso.read_text(encoding="utf-8", errors="replace")
        trovato = pattern.search(testo)
        assert not trovato, f"{percorso.name}: trovato {trovato.group(0)!r}"


# --- 7. rifiuto versioni uguali o vecchie ------------------------------------------


def test_aggiorna_rifiuta_versione_uguale_o_vecchia(tmp_path):
    cartella = crea_pacchetto_finto(tmp_path / "pacchetto")
    dest = tmp_path / "installato"
    pacchetto.installa(cartella, dest)

    # stessa versione: rifiuto, senza toccare nulla
    with pytest.raises(pacchetto.ErrorePacchetto, match="gia"):
        pacchetto.aggiorna(cartella, dest)

    # versione piu' vecchia: rifiuto
    vecchia = pacchetto.leggi_versione(cartella)
    vecchia["versione"] = "2026.01.01-0000000"
    vecchia["data"] = "2026-01-01T09:00:00"
    assert pacchetto.versione_rifiutata(vecchia, pacchetto.leggi_versione(dest))

    # versione piu' nuova: si passa
    nuova = {"versione": "2027.01.01-fffffff", "data": "2027-01-01T09:00:00"}
    assert not pacchetto.versione_rifiutata(nuova, pacchetto.leggi_versione(dest))

    # installazione precedente al pacchetto (senza VERSION): adozione libera
    (dest / "VERSION").unlink()
    assert not pacchetto.versione_rifiutata(vecchia, pacchetto.leggi_versione(dest))


def test_aggiorna_forza_ripara_la_stessa_versione(tmp_path):
    cartella = crea_pacchetto_finto(tmp_path / "pacchetto")
    dest = tmp_path / "installato"
    pacchetto.installa(cartella, dest)

    # ricostruzione dello stesso pacchetto (stessa versione) con codice nuovo
    scrivi(cartella, "magazzino/app/main.py", "# codice RIPARATO\n")
    pacchetto.genera_manifest(
        cartella, VERSIONE_FINTA, COMMIT_FINTO, "schema-finto", "3.12"
    )

    # senza --forza viene rifiutato e non tocca niente
    assert pacchetto.main(["aggiorna", str(cartella), str(dest)]) == 1
    assert "# codice finto" in (dest / "app" / "main.py").read_text(encoding="utf-8")

    # con --forza la stessa versione viene riapplicata
    assert pacchetto.main(["aggiorna", str(cartella), str(dest), "--forza"]) == 0
    assert "# codice RIPARATO" in (dest / "app" / "main.py").read_text(encoding="utf-8")


# --- 8. preservazione ---------------------------------------------------------------


def test_aggiorna_preserva_env_dati_certificati(tmp_path):
    cartella = crea_pacchetto_finto(tmp_path / "pacchetto")
    dest = tmp_path / "installato"
    pacchetto.installa(cartella, dest)

    # file locali del PC aziendale, con contenuto sentinella
    sentinelle = {
        ".env": "NOME_AZIENDA=Azienda Vera\n",
        "dati/magazzino.db": "il database vero",
        "dati/diagnostica_password.json": '{"salt_b64": "x"}',
        "certificati/magazzino.pem": "certificato vero",
        "certificati/magazzino-key.pem": "chiave vera",
        "certificati/rootCA.pem": "ca vera",
        "backup/magazzino-2026-01-01.db": "backup vecchio",
        ".venv/Scripts/python.exe": "ambiente finto",
    }
    for rel, contenuto in sentinelle.items():
        dest_file = dest / rel
        dest_file.parent.mkdir(parents=True, exist_ok=True)
        dest_file.write_text(contenuto, encoding="utf-8")

    # pacchetto piu' nuovo, con codice diverso
    scrivi(cartella, "magazzino/app/main.py", "# codice NUOVO\n")
    scrivi(
        cartella,
        "VERSION",
        "2026.12.19-bbbbbbb\ncommit=bbbbbbb\ndata=2026-12-19T10:00:00\n",
    )
    scrivi(
        cartella,
        "magazzino/VERSION",
        "2026.12.19-bbbbbbb\ncommit=bbbbbbb\ndata=2026-12-19T10:00:00\n",
    )
    pacchetto.genera_manifest(
        cartella, "2026.12.19-bbbbbbb", "bbbbbbb", "schema-finto", "3.12"
    )

    pacchetto.aggiorna(cartella, dest)

    for rel, contenuto in sentinelle.items():
        assert (dest / rel).read_text(encoding="utf-8") == contenuto, rel
    assert "# codice NUOVO" in (dest / "app" / "main.py").read_text(encoding="utf-8")


# --- 9. rollback ---------------------------------------------------------------------


def test_aggiorna_rollback_su_errore(tmp_path):
    cartella = crea_pacchetto_finto(tmp_path / "pacchetto")
    dest = tmp_path / "installato"
    pacchetto.installa(cartella, dest)
    codice_vecchio = (dest / "app" / "main.py").read_text(encoding="utf-8")
    versione_vecchia = (dest / "VERSION").read_text(encoding="utf-8")

    scrivi(cartella, "magazzino/app/main.py", "# codice NUOVO ROTTO\n")
    scrivi(
        cartella,
        "VERSION",
        "2026.12.19-bbbbbbb\ncommit=bbbbbbb\ndata=2026-12-19T10:00:00\n",
    )
    scrivi(
        cartella,
        "magazzino/VERSION",
        "2026.12.19-bbbbbbb\ncommit=bbbbbbb\ndata=2026-12-19T10:00:00\n",
    )
    pacchetto.genera_manifest(
        cartella, "2026.12.19-bbbbbbb", "bbbbbbb", "schema-finto", "3.12"
    )

    def fallisci():
        raise RuntimeError("errore simulato dopo la copia")

    with pytest.raises(pacchetto.ErrorePacchetto, match="ripristinato"):
        pacchetto.aggiorna(cartella, dest, dopo_copia=fallisci)

    assert (dest / "app" / "main.py").read_text(encoding="utf-8") == codice_vecchio
    assert (dest / "VERSION").read_text(encoding="utf-8") == versione_vecchia


# --- 10. integrita' --------------------------------------------------------------------


def test_verifica_integrita_blocca_zip_corrotto(tmp_path):
    cartella = crea_pacchetto_finto(tmp_path / "pacchetto")
    zip_path = zip_pacchetto(cartella, tmp_path / "magazzino.zip")

    estratto = tmp_path / "estratto"
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(estratto)
    assert pacchetto.verifica_pacchetto(estratto) == []

    # un file manomesso dopo la costruzione
    (estratto / "magazzino" / "app" / "main.py").write_text(
        "# manomesso\n", encoding="utf-8"
    )
    errori = pacchetto.verifica_pacchetto(estratto)
    assert any("main.py" in e for e in errori)

    # il manifest copre anche le wheel: via una wheel, verifica fallisce
    estratto2 = tmp_path / "estratto2"
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(estratto2)
    (estratto2 / "wheels" / "fastapi-0.143.2-py3-none-any.whl").unlink()
    errori = pacchetto.verifica_pacchetto(estratto2)
    assert errori, "wheelhouse rimossa ma verifica passata"

    # file extra non nel manifest: verifica fallisce
    estratto3 = tmp_path / "estratto3"
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(estratto3)
    (estratto3 / "file-extra.txt").write_text("x", encoding="utf-8")
    errori = pacchetto.verifica_pacchetto(estratto3)
    assert any("file-extra" in e for e in errori)


def test_impronta_schema_stabile():
    impronta = pacchetto.impronta_schema(RADICE)
    assert isinstance(impronta, str) and len(impronta) == 64
    assert pacchetto.impronta_schema(RADICE) == impronta


def test_manifest_json_scrive_data_e_versione(tmp_path):
    cartella = crea_pacchetto_finto(tmp_path / "pacchetto")
    dati = json.loads((cartella / "manifest.json").read_text(encoding="utf-8"))
    assert dati["data"]
