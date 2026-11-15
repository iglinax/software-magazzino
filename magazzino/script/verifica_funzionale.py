"""Verifica funzionale contro il server davvero in esecuzione.

Non usa TestClient: passa dal vivo da HTTPS, che e' il modo in cui ci
parlerà il magazziniere dal telefono.
"""

from __future__ import annotations

import json
import re
import ssl
import sys
import time
from pathlib import Path

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://localhost:8443"
RADICE = Path(__file__).resolve().parent.parent

errori: list[str] = []


def contesto_tls() -> ssl.SSLContext | bool:
    """Costruisce un contesto che si fida della CA di mkcert.

    Nota: Python non usa gli archivi di fiducia di Windows, quindi un
    certificato firmato da mkcert non viene accettato anche se Chrome lo
    accetta. Per uno script che *chiama* il server va indicata la CA a mano.

    Il server invece non soffre di questo: lui emette il certificato, non lo
    verifica, e chi si connette (Chrome sul telefono) usa l'archivio di
    sistema, dove la CA e' installata.
    """
    ca = RADICE / "certificati" / "rootCA.pem"
    if ca.is_file():
        contesto = ssl.create_default_context(cafile=str(ca))
        return contesto
    return False


def verifica(descrizione: str, condizione: bool, dettaglio: str = "") -> None:
    stato = "OK " if condizione else "KO "
    print(f"  [{stato}] {descrizione}" + (f"  -> {dettaglio}" if dettaglio and not condizione else ""))
    if not condizione:
        errori.append(descrizione)


with httpx.Client(
    base_url=BASE,
    follow_redirects=False,
    timeout=20,
    verify=contesto_tls(),
) as c:
    print(f"\nVerifica contro {BASE}\n")

    r = c.get("/oggetti")
    verifica("pagina articoli risponde", r.status_code == 200, str(r.status_code))

    # --- crea i pezzi del caso reale ------------------------------------
    def crea(codice, descrizione, tipo="PARTE", barcode="", stoccato=False):
        return c.post(
            "/oggetti",
            data={
                "codice": codice,
                "descrizione": descrizione,
                "tipo": tipo,
                "barcode": barcode,
                "stoccato": "true" if stoccato else "",
            },
        )

    # Il suffisso rende ogni esecuzione unica: il database può contenere
    # articoli creati da verifiche precedenti e i conteggi devono restare
    # confrontabili.
    suffisso = time.strftime("%H%M%S")
    basamento = crea("E2E-BAS-" + suffisso, f"Basamento telaio {suffisso}", barcode="800" + suffisso + "1")
    verifica("creazione ricambio", basamento.status_code == 303, str(basamento.status_code))
    id_basamento = basamento.headers["location"].rstrip("/").split("/")[-1]

    esterno = crea("E2E-EST-" + suffisso, f"Esterno telaio {suffisso}")
    id_esterno = esterno.headers["location"].rstrip("/").split("/")[-1]

    interno = crea("E2E-INT-" + suffisso, f"Interno telaio {suffisso}")
    id_interno = interno.headers["location"].rstrip("/").split("/")[-1]

    telaio = crea("E2E-TEL-" + suffisso, f"Telaio completo {suffisso}", tipo="ASSEMBLAGGIO")
    verifica(
        "assemblaggio porta subito alla distinta",
        telaio.status_code == 303 and "distinta" in telaio.headers["location"],
        telaio.headers.get("location", ""),
    )
    id_telaio = telaio.headers["location"].rstrip("/").split("/")[2]

    # --- costruisce la distinta ------------------------------------------
    for figlio, quantita in ((id_basamento, 1), (id_esterno, 1), (id_interno, 2)):
        r = c.post(
            f"/oggetti/{id_telaio}/distinta/aggiungi",
            data={"figlio_id": figlio, "quantita": str(quantita)},
        )
        verifica(f"aggiunto componente x{quantita}", r.status_code == 200, str(r.status_code))

    dettaglio = c.get(f"/oggetti/{id_telaio}")
    verifica(
        "distinta visibile nel dettaglio",
        dettaglio.text.count("E2E-BAS-") >= 1 and "2 &times;" in dettaglio.text,
    )

    # --- disponibilità calcolata (tutto a zero -> non disponibile) -------
    verifica(
        "assemblaggio non disponibile con giacenze a zero",
        "non disponibile" in dettaglio.text,
    )

    # --- controllo cicli --------------------------------------------------
    r = c.post(
        f"/oggetti/{id_telaio}/distinta/aggiungi",
        data={"figlio_id": id_telaio, "quantita": "1"},
    )
    verifica("auto-riferimento respinto", "creerebbe un ciclo" in r.text)

    # --- stampa ----------------------------------------------------------
    r = c.get(f"/oggetti/{id_telaio}/distinta/stampa")
    verifica(
        "foglio di prelievo generato",
        r.status_code == 200 and "Foglio di prelievo" in r.text,
    )
    verifica(
        "il foglio elenca i pezzi singoli",
        "E2E-BAS-" in r.text and "E2E-INT-" in r.text,
    )

    # --- ricerca ---------------------------------------------------------
    # si cerca il suffisso temporale: e' il tratto comune a tutti e quattro
    # i codici creati (E2E-BAS-<ora>, E2E-EST-<ora>, ...)
    r = c.get("/oggetti", params={"testo": suffisso})
    trovati = sorted(set(re.findall(r'class="link-codice">([^<]+)</a>', r.text)))
    verifica(
        "ricerca per codice",
        len(trovati) == 4,
        f"trovati {len(trovati)}: {trovati}",
    )

    r = c.get("/oggetti", params={"testo": f"Basamento telaio {suffisso}"})
    verifica(
        "ricerca per descrizione",
        len(re.findall(r'class="link-codice">', r.text)) == 1,
        str(len(re.findall(r'class="link-codice">', r.text))),
    )

    r = c.get("/oggetti", params={"testo": "800" + suffisso + "1"})
    verifica(
        "ricerca per codice a barre",
        len(re.findall(r'class="link-codice">', r.text)) == 1,
    )

    # --- pulizia ---------------------------------------------------------
    r = c.post(f"/oggetti/{id_telaio}/elimina")
    verifica("assemblaggio con distinta non eliminabile", r.status_code == 400, str(r.status_code))


# =============================================================================
# FASE 1 - movimenti
# =============================================================================


def movimenti(c, suffisso):
    print("\n  Movimenti")

    def righe(*coppie):
        return json.dumps([{"oggetto_id": o, "quantita": q} for o, q in coppie])

    def giacenza(codice):
        corpo = c.get("/api/oggetti", params={"q": codice}).json()
        return corpo[0]["giacenza"] if corpo else None

    def crea(codice, descrizione, tipo="PARTE"):
        return c.post(
            "/oggetti",
            data={"codice": codice, "descrizione": descrizione, "tipo": tipo},
            follow_redirects=False,
        )

    def id_di(url):
        return [s for s in url.rstrip("/").split("/") if s.isdigit()][-1]

    # anagrafiche
    basamento = id_di(
        crea(f"MV-BAS-{suffisso}", f"Basamento {suffisso}").headers["location"]
    )
    esterno = id_di(crea(f"MV-EST-{suffisso}", f"Esterno {suffisso}").headers["location"])
    interno = id_di(crea(f"MV-INT-{suffisso}", f"Interno {suffisso}").headers["location"])

    telaio_url = crea(
        f"MV-TEL-{suffisso}", f"Telaio {suffisso}", tipo="ASSEMBLAGGIO"
    ).headers["location"]
    telaio = id_di(telaio_url)

    for figlio, qta in ((basamento, 1), (esterno, 1), (interno, 2)):
        c.post(
            f"/oggetti/{telaio}/distinta/aggiungi",
            data={"figlio_id": figlio, "quantita": str(qta)},
        )

    # --- carico iniziale -------------------------------------------------
    r = c.post(
        "/movimenti/conferma",
        data={
            "tipo_pagina": "carico",
            "righe": righe((basamento, 10), (esterno, 10), (interno, 20)),
            "riferimento": f"verifica {suffisso}",
        },
    )
    verifica("carico registrato", "Registrato" in r.text, str(r.status_code))
    verifica("carico sposta le giacenze", giacenza(f"MV-BAS-{suffisso}") == 10)

    # --- API scanner ------------------------------------------------------
    r = c.get("/api/oggetto/" + f"MV-BAS-{suffisso}")
    verifica("API identifica l'articolo", r.status_code == 200)
    corpo = r.json()
    verifica("l'API riporta la disponibilita", corpo["disponibilita"] == 10, str(corpo))

    r = c.get(f"/api/oggetto/MV-TEL-{suffisso}")
    verifica(
        "l'API dice quanti telai si possono fare",
        r.json()["disponibilita"] == 10,
        str(r.json()["disponibilita"]),
    )

    # --- anteprima --------------------------------------------------------
    r = c.post(
        "/movimenti/anteprima",
        data={"tipo_pagina": "scarico", "righe": righe((telaio, 2))},
    )
    verifica(
        "l'anteprima elenca i pezzi da prendere",
        all(x in r.text for x in (f"MV-BAS-{suffisso}", f"MV-INT-{suffisso}")),
    )
    verifica("l'anteprima non scrive", giacenza(f"MV-BAS-{suffisso}") == 10)

    # --- scarico di assemblaggio -----------------------------------------
    r = c.post(
        "/movimenti/conferma",
        data={
            "tipo_pagina": "scarico",
            "righe": righe((telaio, 2)),
            "riferimento": f"Cliente {suffisso}",
        },
    )
    verifica("scarico di assemblaggio registrato", "Registrato" in r.text)
    verifica("basamenti scalati", giacenza(f"MV-BAS-{suffisso}") == 8)
    verifica("esterni scalati", giacenza(f"MV-EST-{suffisso}") == 8)
    verifica("interni scalati di due a uno", giacenza(f"MV-INT-{suffisso}") == 16)

    # --- blocco per giacenza insufficiente --------------------------------
    r = c.post(
        "/movimenti/conferma",
        data={"tipo_pagina": "scarico", "righe": righe((telaio, 99))},
    )
    verifica("giacenza insufficiente blocca", r.status_code == 409, str(r.status_code))
    verifica("il blocco parla del pezzo che manca", f"MV-BAS-{suffisso}" in r.text)
    verifica("il blocco non ha scritto", giacenza(f"MV-BAS-{suffisso}") == 8)

    # --- forzatura --------------------------------------------------------
    r = c.post(
        "/movimenti/conferma",
        data={"tipo_pagina": "scarico", "righe": righe((esterno, 50)), "forzato": "true"},
    )
    verifica("la forzatura registra", "forzatura" in r.text.lower())
    verifica("la forzatura lascia la giacenza negativa", giacenza(f"MV-EST-{suffisso}") == -42)

    # --- storico ----------------------------------------------------------
    r = c.get("/storico")
    verifica("lo storico elenca i movimenti", r.status_code == 200 and "documento-numero" in r.text)
    verifica("lo storico segnala le forzature", "in forzatura" in r.text)

    r = c.get("/storico", params={"tipo": "SCARICO"})
    verifica("il filtro per tipo restringe", r.status_code == 200)

    # --- storno -----------------------------------------------------------
    documenti = c.get("/storico", params={"tipo": "SCARICO"}).text
    import re

    numeri = re.findall(r'documento-numero">n\. (\d+)', documenti)
    if numeri:
        ultimo = numeri[0]
        prima_forzatura = giacenza(f"MV-EST-{suffisso}")
        r = c.post(f"/movimenti/{ultimo}/storna")
        verifica("lo storno annulla", r.status_code == 200, str(r.status_code))
        verifica(
            "lo storno riporta la giacenza",
            giacenza(f"MV-EST-{suffisso}") != prima_forzatura,
        )

    # --- dashboard --------------------------------------------------------
    r = c.get("/")
    verifica("la dashboard risponde", r.status_code == 200)
    verifica("la dashboard segnala le forzature", "forzatura" in r.text.lower())

    # --- report -----------------------------------------------------------
    r = c.get("/report/giacenze")
    verifica("il report delle giacenze si apre", r.status_code == 200)

    r = c.get("/report/giacenze.csv")
    verifica("l'export CSV si scarica", r.status_code == 200 and "attachment" in r.headers.get("content-disposition", ""))
    verifica(
        "il CSV contiene gli articoli della verifica",
        f"MV-BAS-{suffisso}" in r.text,
    )


# --- chiamata ---------------------------------------------------------------


with httpx.Client(
    base_url=BASE,
    follow_redirects=False,
    timeout=20,
    verify=contesto_tls(),
) as c:
    movimenti(c, time.strftime("%H%M%S"))

print()
if errori:
    print(f"{len(errori)} verifiche FALLITE:")
    for e in errori:
        print(f"  - {e}")
    raise SystemExit(1)
print("Tutte le verifiche superate.")