/**
 * Logica della pagina di diagnosi.
 *
 * Ogni controllo scrive un esito accanto al nome: verde se passa, rosso se
 * no. L'obiettivo e' che chi legge la pagina capisca in un colpo d'occhio
 * dove si ferma la catena, senza dover leggere la console del browser.
 */

document.addEventListener('DOMContentLoaded', () => {
  const scheda = document.querySelector('.scheda');
  const serverHTTPS = scheda.dataset.https === 'true';
  const certificato = scheda.dataset.certificato;

  const $ = (id) => document.getElementById(id);

  const messaggi = {
    ok: 'Funziona',
    ko: 'Non funziona',
    attesa: 'In attesa',
  };

  /** Scrive l'esito di un controllo. */
  function segna(idEsito, stato, dettaglio) {
    const riga = $(idEsito);
    if (!riga) return;
    const segno = riga.querySelector('.esito');
    segno.textContent = messaggi[stato];
    segno.className = 'esito esito-' + stato;
    if (dettaglio) {
      let nota = riga.querySelector('.nota');
      if (!nota) {
        nota = document.createElement('span');
        nota.className = 'nota';
        riga.appendChild(nota);
      }
      nota.textContent = dettaglio;
    }
  }

  /** Colore del riquadro in alto. */
  function esitoGrande(testo, tipo) {
    const box = $('esito-contesto');
    box.textContent = testo;
    box.className = 'avviso avviso-' + tipo;
  }

  async function controlla() {
    const esito = await LettoreBarcode.analizza();

    segna('chk-contesto', esito.contestoSicuro ? 'ok' : 'ko',
      esito.contestoSicuro ? null : 'aprire la pagina con https');

    segna('chk-https', serverHTTPS ? 'ok' : 'ko',
      serverHTTPS ? null : 'impostare CONSENTI_HTTP=false in .env');

    segna('chk-cert', serverHTTPS ? 'ok' : 'attesa',
      serverHTTPS ? certificato : 'nessun certificato in uso');

    const livello = await LettoreBarcode.scegli();
    const nomi = { nativo: 'BarcodeDetector nativo', zxing: 'ZXing (fallback)', manuale: 'solo manuale' };
    segna('chk-lettore', livello === 'manuale' ? 'ko' : 'ok', nomi[livello]);

    segna('chk-foto', esito.fotocamere.length > 0 ? 'ok' : 'ko',
      esito.fotocamere.length
        ? esito.fotocamere.length + ' fotocamera/e rilevate'
        : 'nessuna fotocamera trovata');

    if (!esito.contestoSicuro) {
      segna('chk-permesso', 'ko', 'senza contesto sicuro non si puo\' chiedere');
      esitoGrande(
        'La pagina non e\' in HTTPS, quindi il browser non concede la fotocamera. ' +
        'Questa e\' la condizione prevista: senza HTTPS la lettura dal telefono non puo\' funzionare.',
        'errore'
      );
      return;
    }

    try {
      await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
      segna('chk-permesso', 'ok', 'permesso concesso');
      esitoGrande(
        'Catena completa: pagina sicura, permesso concesso, lettore ' + nomi[livello] + '.',
        'ok'
      );
    } catch (e) {
      segna('chk-permesso', 'ko', descriviErroreFotocamera(e));
      esitoGrande(descriviErroreFotocamera(e), 'errore');
    }
  }

  // --- lettura vera -------------------------------------------------------

  let avviato = false;

  $('btn-avvia').addEventListener('click', async () => {
    const modoRadio = document.querySelector('input[name="modo-scanner-diag"]:checked');
    const modo = modoRadio ? modoRadio.value : 'continua';

    $('area-video').hidden = false;
    $('esito-lettura').hidden = false;
    $('esito-lettura').textContent = 'Avvio della fotocamera…';
    $('esito-lettura').className = 'avviso avviso-info';
    $('btn-avvia').disabled = true;

    const livello = await LettoreBarcode.avvia(
      $('video'),
      (codice) => {
        // niente beep ripetuti: si distingue la prima lettura
        if (!avviato) avviato = true;
        $('esito-lettura').textContent = 'Codice letto: ' + codice;
        $('esito-lettura').className = 'avviso avviso-ok';
        if (navigator.vibrate) navigator.vibrate(60);

        if (modo === 'singolo') {
          LettoreBarcode.ferma();
          $('area-video').hidden = true;
          $('btn-ferma').hidden = true;
          $('btn-avvia').disabled = false;
        }
      },
      (messaggio) => {
        $('esito-lettura').textContent = messaggio;
        $('esito-lettura').className = 'avviso avviso-errore';
      }
    );

    if (livello !== 'manuale') {
      $('btn-ferma').hidden = false;
      $('btn-ferma').focus();
    }
    $('btn-avvia').disabled = false;
  });

  $('btn-ferma').addEventListener('click', () => {
    LettoreBarcode.ferma();
    $('area-video').hidden = true;
    $('btn-ferma').hidden = true;
    $('btn-avvia').disabled = false;
  });

  // --- livello 3: inserimento manuale -------------------------------------

  $('form-manuale').addEventListener('submit', (evento) => {
    evento.preventDefault();
    const valore = $('input-manuale').value.trim();
    const box = $('esito-manuale');
    box.hidden = false;
    if (!valore) {
      box.textContent = 'Nessun codice digitato.';
      box.className = 'avviso avviso-errore';
      return;
    }
    box.textContent =
      'Codice acquisito manualmente: ' + valore + '. ' +
      'Su questo valore il sistema cerca l\'articolo: e\' cosi\' che si lavora ' +
      'anche con un articolo senza etichetta o con l\'etichetta illeggibile.';
    box.className = 'avviso avviso-ok';
  });

  controlla();
});
