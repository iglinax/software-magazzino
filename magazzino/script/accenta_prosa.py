#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Mette gli accenti nel testo italiano dei **commenti** del codice.

Perche' solo i commenti
-----------------------
Una prima versione di questo script correggeva anche le stringhe, e li ha
rotto: in Python una stringa non e' sempre prosa. In questo progetto le
stringhe sono nomi di campi di form ("quantita"), chiavi di dizionario
("disponibilita") e frammenti di URL (/distinta/quantita/1). Accentarle
significa che il modulo smette di trovare il proprio campo e risponde
silenziosamente a zero righe. Lo stesso vale per i modelli: "quantita" e un
identificatore, non una parola.

Per quello qui si interviene solo sui token COMMENT: non puo' capitare che
venga toccato del codice. Le stringhe di prosa (messaggi all'utente,
testi dei template) vanno corretti a mano: sono poche e ogni sostituzione
automatica rischierebbe di toccare proprio una chiave.

Uso:  python script/accenta_prosa.py            (dry run)
      python script/accenta_prosa.py --applica
"""

from __future__ import annotations

import io
import re
import sys
import tokenize
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
RADICI = ["app", "tests", "script"]

# forma senza accento -> forma con accento, applicata a parola intera
PAROLE = {
    "disponibilita": "disponibilità",
    "quantita": "quantità",
    "qualita": "qualità",
    "realta": "realtà",
    "capacita": "capacità",
    "perche": "perché",
    "piu": "più",
    "puo": "può",
    "cosi": "così",
    "gia": "già",
    "e'": "è",
}

RE_PAROLA = re.compile(r"\b(" + "|".join(map(re.escape, PAROLE)) + r")\b")


def accenta(commento: str) -> str:
    return RE_PAROLA.sub(lambda m: PAROLE[m.group(1)], commento)


def processa(sorgente: str) -> str:
    righe = sorgente.splitlines(keepends=True)
    for token in tokenize.generate_tokens(io.StringIO(sorgente).readline):
        if token.type is not tokenize.COMMENT:
            continue
        (riga, colonna), (riga_fine, _) = token.start, token.end
        # i commenti possono estendersi su più' righe solo se sono dentro
        # stringhe triple: in quel caso non li si tocca, sono docstring.
        if riga != riga_fine:
            continue
        nuovo = accenta(token.string)
        if nuovo == token.string:
            continue
        originale = righe[riga - 1]
        righe[riga - 1] = originale[:colonna] + nuovo + originale[token.end[1] :]
    return "".join(righe)


def main() -> int:
    applica = "--applica" in sys.argv
    toccati = 0

    for radice in RADICI:
        base = BASE / radice
        if not base.exists():
            continue
        for percorso in base.rglob("*.py"):
            if any(p in {"node_modules", ".venv", "__pycache__"} for p in percorso.parts):
                continue
            originale = percorso.read_text(encoding="utf-8")
            try:
                nuovo = processa(originale)
            except tokenize.TokenError as errore:  # pragma: no cover
                print(f"  saltato {percorso.name}: {errore}")
                continue
            if nuovo == originale:
                continue
            toccati += 1
            print(percorso.relative_to(BASE))
            if applica:
                percorso.write_text(nuovo, encoding="utf-8", newline="\n")

    print(f"\n{toccati} file" + ("" if applica else "  (dry run: usa --applica)"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())