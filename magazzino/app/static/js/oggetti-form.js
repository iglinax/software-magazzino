/**
 * Logica del form articolo (anagrafica), con supporto scansione codice a barre per il codice interno.
 */

document.addEventListener('DOMContentLoaded', () => {
  const btnScansiona = document.getElementById('btn-scansiona');
  if (!btnScansiona) return; // non siamo nel form anagrafica

  const inputCodice = document.getElementById('codice');
  const areaVideo = document.getElementById('area-video');
  const video = document.getElementById('video');
  const esitoScansione = document.getElementById('esito-scansione');

  function esito(testo, tipo) {
    if (!esitoScansione) return;
    esitoScansione.hidden = false;
    esitoScansione.textContent = testo;
    esitoScansione.className = 'avviso avviso-' + tipo;
  }

  async function apriScanner() {
    if (!areaVideo || !video) return;
    areaVideo.hidden = false;
    btnScansiona.disabled = true;
    esito('Avvio della fotocamera…', 'info');

    const livello = await LettoreBarcode.avvia(
      video,
      (codice) => {
        if (inputCodice) inputCodice.value = codice;
        esito(`Codice acquisito: ${codice}`, 'ok');
        if (navigator.vibrate) navigator.vibrate(60);
        chiudiScanner();
      },
      (messaggio) => {
        esito(messaggio, 'errore');
        chiudiScanner();
      }
    );

    if (livello === 'manuale') {
      esito('Nessun lettore disponibile: inserisci il codice a mano.', 'errore');
      chiudiScanner();
    }
  }

  function chiudiScanner() {
    LettoreBarcode.ferma();
    if (areaVideo) areaVideo.hidden = true;
    if (btnScansiona) btnScansiona.disabled = false;
  }

  btnScansiona.addEventListener('click', apriScanner);
});
