"""
Crea un piccolo esempio di anagrafiche, con il caso descritto in riunione:
telaio composto da basamento, esterno e due interni.

Utile per vedere subito come funzionano le distinte e la stampa, e per
provare la ricerca dal telefono. Non contiene giacenze: i movimenti
arrivano in Fase 1.
"""

from __future__ import annotations

import json
import ssl
import sys
from pathlib import Path

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://localhost:8443"
RADICE = Path(__file__).resolve().parent.parent

ESEMPIO = [
    ("DEMO-BAS-001", "Basamento telaio", "8000000000011", False, 10),
    ("DEMO-EST-001", "Esterno telaio", "8000000000028", False, 10),
    ("DEMO-INT-001", "Interno telaio", "8000000000035", False, 20),
    ("DEMO-VIT-001", "Vite M8x30 zincata", "8000000000042", False, 100),
    # FANTASMA: non sta a stock. Scalarlo tocca i pezzi elencati sotto.
    ("DEMO-TEL-001", "Telaio completo", "", False, 0),
    # REALE: esiste in magazzino, si scarica come un pezzo unico.
    ("DEMO-GRP-001", "Gruppo pompa (gia' assemblato)", "8000000000059", True, 5),
]

COMPONENTI = {
    "DEMO-TEL-001": [("DEMO-BAS-001", 1), ("DEMO-EST-001", 1), ("DEMO-INT-001", 2)],
    "DEMO-GRP-001": [("DEMO-VIT-001", 4)],
}


def contesto() -> ssl.SSLContext | bool:
    ca = RADICE / "certificati" / "rootCA.pem"
    if ca.is_file():
        return ssl.create_default_context(cafile=str(ca))
    return False


def id_da_url(url: str) -> int:
    """Estrae l'id dall'URL di reindirizzamento.

    Un ricambio porta a /oggetti/7, un assemblaggio a /oggetti/7/distinta:
    l'id e' il penultimo segmento, non l'ultimo.
    """
    segmenti = [s for s in url.rstrip("/").split("/") if s.isdigit()]
    if not segmenti:
        raise ValueError(f"id non ricavabile da {url}")
    return int(segmenti[-1])


def cerca_id(codice: str) -> int | None:
    """Trova l'id di un articolo esistente, se c'e'."""
    risposta = c.get("/oggetti", params={"testo": codice})
    if f">{codice}</a>" not in risposta.text:
        return None
    import re

    m = re.search(r'href="/oggetti/(\d+)"[^>]*>' + re.escape(codice), risposta.text)
    return int(m.group(1)) if m else None


with httpx.Client(base_url=BASE, follow_redirects=False, timeout=20, verify=contesto()) as c:
    ids: dict[str, int | None] = {}

    for codice, descrizione, barcode, stoccato, giacenza_iniziale in ESEMPIO:
        risposta = c.post(
            "/oggetti",
            data={
                "codice": codice,
                "descrizione": descrizione,
                "tipo": "ASSEMBLAGGIO" if codice in COMPONENTI else "PARTE",
                "barcode": barcode,
                "stoccato": "true" if stoccato else "",
            },
        )
        if risposta.status_code == 303:
            ids[codice] = id_da_url(risposta.headers["location"])
            print(f"  creato   {codice}")
        else:
            esistente = cerca_id(codice)
            if esistente is not None:
                ids[codice] = esistente
                print(f"  esistente {codice}")
            else:
                ids[codice] = None
                print(f"  NON VALIDO {codice} ({risposta.status_code})")

    for padre, righe in COMPONENTI.items():
        if ids.get(padre) is None:
            continue
        for figlio, quantita in righe:
            if ids.get(figlio) is None:
                continue
            r = c.post(
                f"/oggetti/{ids[padre]}/distinta/aggiungi",
                data={"figlio_id": str(ids[figlio]), "quantita": str(quantita)},
            )
            if r.status_code == 200:
                print(f"  {padre} <- {figlio} x{quantita}")

    # Lo stock iniziale entra da un movimento di carico, non scrivendo il
    # campo giacenza: il registro deve essere completo, altrimenti la
    # manutenzione "ricalcola giacenze" azzererebbe tutto.
    da_caricare = [
        (ids[codice], giacenza_iniziale)
        for codice, _, _, _, giacenza_iniziale in ESEMPIO
        if giacenza_iniziale and ids.get(codice) is not None
    ]
    if da_caricare:
        righe = [{"oggetto_id": o, "quantita": q} for o, q in da_caricare]
        r = c.post(
            "/movimenti/conferma",
            data={
                "tipo_pagina": "carico",
                "righe": json.dumps(righe),
                "riferimento": "Carico iniziale di esempio",
            },
        )
        if "Registrato" in r.text:
            print(f"  stock iniziale caricato per {len(righe)} articoli")

print()
print("  Esempio pronto.")
print(f"  Anagrafica:      {BASE}/oggetti")
print(f"  Diagnosi:        {BASE}/diagnostica")
if ids.get("DEMO-TEL-001"):
    print(f"  Stampa telaio:   {BASE}/oggetti/{ids['DEMO-TEL-001']}/distinta/stampa")
