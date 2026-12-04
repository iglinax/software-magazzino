# Verifica Fase D — dispositivo reale (in sospeso)

La Fase D è implementata nel codice, ma il controllo finale va fatto su
**Xiaomi Redmi 14C** (450 nit), come richiesto da `PIANO_STILE_MD3.md`.
Questo documento è la checklist da seguire quando il telefono è disponibile.

## Come collegarsi

1. **In casa, stessa rete locale:** apri `https://192.168.1.18:8443` sul telefono.
   Il certificato locale è già accettato dal dispositivo (verificato in Fase 1).
2. **Da fuori casa con Tailscale:** avvia Tailscale sul PC e sul telefono,
   poi apri `https://<nome-macchina-tailscale>:8443`.
   Se il certificato locale non copre il nome Tailscale, il browser mostrerà
   un avviso: in quel caso usare la rete locale oppure aggiungere il nome
   al certificato (da fare solo se necessario, non toccare `.env` alla cieca).

## Cosa controllare (in ordine)

- [ ] **Tema chiaro**: numeri KPI e testi secondari leggibili alla luce della stanza.
- [ ] **Tema scuro**: attiva `prefers-color-scheme: dark` nelle impostazioni
      Android (o "Aspetto scuro"). Nessun testo invisibile: KPI, etichette 11–12px,
      chip `Carico`/`Scarico`, esiti diagnostica e tabelle.
- [ ] **Bottom navigation**: 5 voci raggiungibili col pollice, voce attiva
      evidenziata, nessuna sovrapposizione con il contenuto o la barra di sistema.
- [ ] **Tabelle → card**: anagrafica, giacenze, distinta, storico e dashboard
      non scrollano orizzontalmente a 390px; ogni valore ha la sua etichetta.
- [ ] **Target 48px**: nav, bottoni di riga, "Salva" quantità e link codice.
- [ ] **Distinta**: cambiare quantità e premere "Salva": messaggio di successo
      annunciato, nessun dubbio su salvataggio avvenuto.
- [ ] **Ricerca a mano**: si apre, si chiude con Esc e con "Chiudi", il focus
      torna al pulsante; indicatore "Cerco…" visibile durante la richiesta.
- [ ] **Lettore barcode**: scansione nativa e fallback manuale (Fase 1, da non dare per persa).

## Cosa fare se qualcosa non torna

Segnalare la pagina, il tema (chiaro/scuro) e un screenshot, poi correggere
con un commit separato. Non modificare il DB a mano durante la verifica.
