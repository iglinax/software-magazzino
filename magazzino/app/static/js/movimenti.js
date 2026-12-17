/**
 * Schermata di movimento.
 *
 * Il carrello sta nel browser: sono pochi articoli e una lista in memoria
 * non si perde se la rete salta un istante. Il server viene interrogato solo
 * per due cose che da solo non puo' fare: sapere quanto materiale serve
 * davvero (distinte e giacenze) e registrare il movimento.
 */

document.addEventListener('DOMContentLoaded', () => {
  const area = document.getElementById('area-movimento');
  if (!area) return; // la pagina non e' quella dei movimenti

  const tipoPagina = area.dataset.tipo;

  // stato: [{id, codice, descrizione, quantita, etichetta_tipo, giacenza, disponibilita}]
  let carrello = [];
  let scannerAperto = false;
  let appenaLettuto = null; // evita che uno scanner legga due volte lo stesso codice
  let chiaveConferma = null; // identifica un tentativo, per non registrarlo due volte
  let confermaInCorso = false;

  const $ = (id) => document.getElementById(id);
  const video = $('video');

  // --- utili ---------------------------------------------------------------

  async function api(url, opzioni) {
    const risposta = await fetch(url, opzioni);
    if (!risposta.ok) {
      let dettaglio = `Errore ${risposta.status}`;
      try {
        const corpo = await risposta.json();
        dettaglio = corpo.detail || dettaglio;
      } catch (e) { /* non e' JSON: tasto il messaggio generico */ }
      throw new Error(dettaglio);
    }
    return risposta.text();
  }

  function esito(casella, testo, tipo) {
    const box = $(casella);
    box.hidden = false;
    box.textContent = testo;
    box.className = 'avviso avviso-' + tipo;
  }

  function feedbackScansione(testo, tipo) {
    esito('esito-scansione', testo, tipo);
  }

  function rigaEsistente(riga) {
    return carrello.find((r) => r.id === riga.id);
  }

  function nuovaChiave() {
    if (globalThis.crypto && typeof globalThis.crypto.randomUUID === 'function') {
      return globalThis.crypto.randomUUID();
    }
    return 'k-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2);
  }

  // Il carrello e' cambiato: la prossima conferma e' un'altra operazione.
  function dimenticaChiave() {
    chiaveConferma = null;
  }

  // --- carrello -------------------------------------------------------------

  function aggiungi(articolo, quantita = 1) {
    const esistente = rigaEsistente(articolo);
    if (esistente) {
      esistente.quantita += quantita;
    } else {
      carrello.push({ ...articolo, quantita });
    }
    dimenticaChiave();
    disegna();
  }

  function disegna() {
    const contenitore = $('carrello');
    contenitore.innerHTML = '';

    for (const riga of carrello) {
      const voce = document.createElement('div');
      voce.className = 'voce-carrello';

      const testo = document.createElement('div');
      testo.className = 'voce-testo';
      testo.innerHTML =
        `<span class="mono voce-codice"></span>` +
        `<span class="voce-descrizione"></span>` +
        `<span class="etichetta etichetta-neutro voce-tipo"></span>`;
      testo.querySelector('.voce-codice').textContent = riga.codice;
      testo.querySelector('.voce-descrizione').textContent = riga.descrizione;
      testo.querySelector('.voce-tipo').textContent = riga.etichetta_tipo;

      const quantita = document.createElement('input');
      quantita.type = 'number';
      quantita.min = '1';
      quantita.max = '10000';
      quantita.value = String(riga.quantita);
      quantita.className = 'input-quantita mono';
      quantita.setAttribute('aria-label', 'Quantita di ' + riga.codice);
      quantita.addEventListener('change', () => {
        const valore = parseInt(quantita.value, 10);
        if (!valore || valore < 1) {
          quantita.value = String(riga.quantita);
          return;
        }
        riga.quantita = valore;
        dimenticaChiave();
        aggiornaAnteprima();
      });

      const tutto = document.createElement('button');
      tutto.type = 'button';
      tutto.className = 'btn-bottone';
      tutto.textContent = 'Tutto';
      tutto.title = 'Prendi tutta la giacenza disponibile';
      tutto.addEventListener('click', () => {
        const massimo = riga.tipo === 'ASSEMBLAGGIO' && !riga.stoccato
          ? riga.disponibilita
          : Math.max(riga.giacenza, 1);
        riga.quantita = Math.max(massimo, 1);
        dimenticaChiave();
        disegna();
      });

      const togli = document.createElement('button');
      togli.type = 'button';
      togli.className = 'btn-bottone btn-bottone-pericolo';
      togli.textContent = 'Togli';
      togli.setAttribute('aria-label', 'Togli ' + riga.codice + ' dal movimento');
      togli.addEventListener('click', () => {
        carrello = carrello.filter((r) => r.id !== riga.id);
        dimenticaChiave();
        disegna();
      });

      const azioni = document.createElement('div');
      azioni.className = 'voce-azioni';
      azioni.append(quantita, tutto, togli);

      voce.append(testo, azioni);
      contenitore.appendChild(voce);
    }

    $('carrello-vuoto').hidden = carrello.length > 0;
    $('btn-svuota').hidden = carrello.length === 0;
    $('zona-conferma').hidden = carrello.length === 0;

    // la zona dei campi compatti appena comparsa: i campi si misurano qui,
    // perche' nascosti avrebbero altezza zero
    if (!$('zona-conferma').hidden) adattaCampiCompatti();

    aggiornaAnteprima();
  }

  // --- anteprima ------------------------------------------------------------

  async function aggiornaAnteprima() {
    if (carrello.length === 0) {
      $('anteprima').innerHTML =
        '<p class="testo-vuoto">Conferma solo dopo aver visto cosa viene scalato.</p>';
      $('btn-forza').hidden = true;
      $('aiuto-forzatura').hidden = true;
      $('btn-conferma').disabled = false;
      return;
    }

    const corpo = new URLSearchParams({
      tipo_pagina: tipoPagina,
      righe: JSON.stringify(carrello.map((r) => ({ oggetto_id: r.id, quantita: r.quantita }))),
    });

    try {
      const html = await api('/movimenti/anteprima', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: corpo.toString(),
      });
      $('anteprima').innerHTML = html;
      // la forzatura compare solo se il server ha detto che il blocco c'e'
      const bloccato = html.includes('avviso-errore');
      $('btn-conferma').disabled = bloccato;
      $('btn-forza').hidden = !bloccato;
      $('aiuto-forzatura').hidden = !bloccato;
    } catch (errore) {
      $('anteprima').innerHTML =
        '<div class="avviso avviso-errore">Non riesco a calcolare l\'anteprima: ' +
        errore.message +
        '</div>';
    }
  }

  // --- scanner --------------------------------------------------------------

  async function apriScanner() {
    const modoRadio = document.querySelector('input[name="modo-scanner"]:checked');
    const modo = modoRadio ? modoRadio.value : 'continua';

    $('area-video').hidden = false;
    $('btn-scansiona').disabled = true;
    feedbackScansione('Avvio della fotocamera…', 'info');

    const livello = await LettoreBarcode.avvia(
      video,
      (codice) => {
        // uno scanner in continuo rilegge lo stesso codice piu' volte:
        // si accetta un codice nuovo solo dopo un secondo di silenzio
        const ora = Date.now();
        if (appenaLettuto && appenaLettuto.codice === codice && ora - appenaLettuto.ora < 1500) {
          return;
        }
        appenaLettuto = { codice, ora };

        aggiungiDaCodice(codice, 1);

        if (modo === 'singolo') {
          chiudiScanner();
        }
      },
      (messaggio) => {
        feedbackScansione(messaggio, 'errore');
        chiudiScanner();
      }
    );

    scannerAperto = livello !== 'manuale';
    $('btn-ferma-scanner').hidden = !scannerAperto;
    $('stato-lettore').textContent =
      livello === 'nativo' ? 'lettore nativo'
      : livello === 'zxing' ? 'lettore di riserva'
      : 'solo inserimento manuale';

    if (livello === 'nativo') {
      feedbackScansione('Inquadra il codice. Ogni lettura aggiunge un pezzo.', 'ok');
    }
  }

  function chiudiScanner() {
    LettoreBarcode.ferma();
    scannerAperto = false;
    $('area-video').hidden = true;
    $('btn-scansiona').disabled = false;
    $('btn-ferma-scanner').hidden = true;
    $('stato-lettore').textContent = 'pronto';
  }

  async function aggiungiDaCodice(codice, quantita) {
    try {
      const risposta = await fetch(`/api/oggetto/${encodeURIComponent(codice)}`);
      if (!risposta.ok) {
        feedbackScansione(`Nessun articolo con il codice ${codice}.`, 'errore');
        return;
      }
      const articolo = await risposta.json();
      aggiungi(articolo, quantita);
      feedbackScansione(`${articolo.codice} — ${articolo.descrizione}`, 'ok');
    } catch (errore) {
      feedbackScansione('Server non raggiungibile: ' + errore.message, 'errore');
    }
  }

  // --- ricerca a mano -------------------------------------------------------

  let ricercaInCorso = null;

  async function cerca(testo) {
    const stato = $('stato-ricerca');
    if (stato) stato.hidden = false;
    try {
      const risposta = await fetch('/api/oggetti?q=' + encodeURIComponent(testo) + '&limite=20');
      if (!risposta.ok) return [];
      return risposta.json();
    } finally {
      if (stato) stato.hidden = true;
    }
  }

  function disegnaRisultati(elenco) {
    const lista = $('risultati-ricerca');
    lista.innerHTML = '';

    if (elenco.length === 0) {
      lista.innerHTML = '<li class="testo-vuoto">Nessun articolo trovato.</li>';
      return;
    }

    for (const articolo of elenco) {
      const voce = document.createElement('li');
      voce.className = 'riga-risultato';

      const info = document.createElement('div');
      info.className = 'riga-risultato-info';
      const codice = document.createElement('span');
      codice.className = 'mono risultato-codice';
      codice.textContent = articolo.codice;
      const descrizione = document.createElement('span');
      descrizione.className = 'risultato-descrizione';
      descrizione.textContent = articolo.descrizione;
      info.append(codice, descrizione);

      const azione = document.createElement('button');
      azione.type = 'button';
      azione.className = 'btn-bottone';
      azione.textContent = 'Aggiungi';
      azione.addEventListener('click', () => {
        aggiungi(articolo, 1);
        azione.textContent = 'Aggiunto';
        azione.disabled = true;
      });

      voce.append(info, azione);
      lista.appendChild(voce);
    }
  }

  // --- conferma -------------------------------------------------------------

  async function conferma(forza) {
    // Il pulsante viene disabilitato, ma il controllo esplicito copre anche
    // un secondo clic arrivato prima che il browser aggiorni lo stato.
    if (confermaInCorso || carrello.length === 0) return;
    confermaInCorso = true;
    if (!chiaveConferma) chiaveConferma = nuovaChiave();

    const corpo = new URLSearchParams({
      tipo_pagina: tipoPagina,
      righe: JSON.stringify(carrello.map((r) => ({ oggetto_id: r.id, quantita: r.quantita }))),
      causale: $('causale') ? $('causale').value : 'ARRIVO_MERCE',
      riferimento: $('riferimento') ? $('riferimento').value : '',
      note: $('note') ? $('note').value : '',
      forzato: forza ? 'true' : 'false',
      chiave: chiaveConferma,
    });

    $('btn-conferma').disabled = true;
    $('btn-forza').disabled = true;

    try {
      const html = await api('/movimenti/conferma', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: corpo.toString(),
      });
      $('esito-operazione').innerHTML = html;
      carrello = [];
      chiaveConferma = null; // la prossima conferma e' un movimento nuovo
      disegna();
      $('esito-operazione').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    } catch (errore) {
      // il server risponde 409 quando la giacenza non copre: e' un blocco
      // previsto, non un guasto. Si legge il messaggio e si offre la forzatura.
      if (errore.message.includes('insufficiente')) {
        const corpo2 = new URLSearchParams({
          tipo_pagina: tipoPagina,
          righe: JSON.stringify(carrello.map((r) => ({ oggetto_id: r.id, quantita: r.quantita }))),
          causale: $('causale') ? $('causale').value : 'ARRIVO_MERCE',
          riferimento: $('riferimento') ? $('riferimento').value : '',
          note: $('note') ? $('note').value : '',
          forzato: 'false',
          chiave: chiaveConferma,
        });
        const risposta = await fetch('/movimenti/conferma', {
          method: 'POST',
          headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
          body: corpo2.toString(),
        });
        const testo = await risposta.text();
        $('anteprima').innerHTML = testo;
        $('btn-conferma').disabled = true;
        $('btn-forza').disabled = false;
        $('btn-forza').hidden = false;
        $('aiuto-forzatura').hidden = false;
      } else {
        $('esito-operazione').innerHTML =
          '<div class="avviso avviso-errore">' + errore.message + '</div>';
      }
    } finally {
      confermaInCorso = false;
      $('btn-conferma').disabled = false;
      $('btn-forza').disabled = false;
    }
  }

  // --- sezione "perche' entra" richiudibile -------------------------------
  /*
   * Il blocco con causale, riferimento e note si richiude con una freccina:
   * in magazzino si mette via i pezzi, non si compila un modulo. Chiuso,
   * rimane solo il pulsante "Conferma".
   */

  function adattaAltezza(campo) {
    if (!campo) return;
    // un campo non ancora visibile non ha altezza misurabile: si rimanda
    // a quando la sezione che lo contiene viene aperta
    if (campo.offsetParent === null) return;
    campo.style.height = 'auto';
    // scrollHeight non conta i bordi: con box-sizing: border-box vanno
    // aggiunti, altrimenti il campo resta tagliato di qualche pixel.
    const stile = typeof getComputedStyle === 'function' ? getComputedStyle(campo) : null;
    const bordi = stile
      ? (parseFloat(stile.borderTopWidth) || 0) +
        (parseFloat(stile.borderBottomWidth) || 0)
      : 0;
    campo.style.height = Math.ceil(campo.scrollHeight + bordi) + 'px';
  }

  function adattaCampiCompatti() {
    adattaAltezza($('riferimento'));
    adattaAltezza($('note'));
  }

  function preparaCampiCompatti() {
    for (const id of ['riferimento', 'note']) {
      const campo = $(id);
      if (!campo) continue;
      campo.addEventListener('input', () => adattaAltezza(campo));
    }
  }

  function preparaSezioneRichiudibile() {
    // il blocco "perche' entra" si chiude con la freccina: in magazzino si
    // mette via i pezzi, non si compila un modulo. Chiuso, resta solo il
    // pulsante "Conferma".
    Richiudibile.collega('btn-perche-entra', 'zona-perche-entra', adattaCampiCompatti);
  }

  // --- eventi ---------------------------------------------------------------

  $('btn-scansiona').addEventListener('click', apriScanner);
  $('btn-ferma-scanner').addEventListener('click', chiudiScanner);
  $('btn-conferma').addEventListener('click', () => conferma(false));
  $('btn-forza').addEventListener('click', () => {
    if (confirm('Registrare il movimento anche con la giacenza negativa?')) {
      conferma(true);
    }
  });

  $('btn-svuota').addEventListener('click', () => {
    if (carrello.length && confirm('Togliere tutto quello che hai preparato?')) {
      carrello = [];
      dimenticaChiave();
      disegna();
      $('esito-operazione').innerHTML = '';
    }
  });

  // Il pannello di ricerca e' un dialog: si apre col pulsante, si chiude
  // con Esc o con "Chiudi" e restituisce il focus a chi l'ha aperto.
  let ultimoFocus = null;

  function apriRicerca() {
    ultimoFocus = document.activeElement || $('btn-ricerca');
    $('area-ricerca').hidden = false;
    $('input-ricerca').focus();
  }

  function chiudiRicerca() {
    $('area-ricerca').hidden = true;
    if (ultimoFocus && typeof ultimoFocus.focus === 'function') ultimoFocus.focus();
  }

  $('btn-ricerca').addEventListener('click', apriRicerca);

  $('btn-chiudi-ricerca').addEventListener('click', chiudiRicerca);

  document.addEventListener('keydown', (evento) => {
    if (!$('area-ricerca').hidden && evento && evento.key === 'Escape') chiudiRicerca();
  });

  $('input-ricerca').addEventListener('input', (evento) => {
    clearTimeout(ricercaInCorso);
    const testo = evento.target.value.trim();
    if (ricercaInCorso) clearTimeout(ricercaInCorso);
    ricercaInCorso = setTimeout(async () => {
      try {
        disegnaRisultati(await cerca(testo));
      } catch (e) { /* rete assente: si riprovera' scrivendo */ }
    }, 220);
  });

  // --- avvio ----------------------------------------------------------------
  disegna();
  preparaCampiCompatti();
  preparaSezioneRichiudibile();
});
