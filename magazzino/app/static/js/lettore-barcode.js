/**
 * Lettore di codici a barre con degradazione automatica.
 *
 * Tre livelli, dal piu' affidabile al piu' rozzo:
 *
 *   1. BarcodeDetector nativo  - Chrome su Android, veloce, gira fuori dal
 *                                 main thread. E' quello che si usa in magazzino.
 *   2. ZXing in WASM            - dove il nativo non c'e', cioe' su Chrome
 *                                 Windows. Piu' pesante, ma funziona con la webcam.
 *   3. Inserimento manuale      - sempre disponibile: se la fotocamera e'
 *                                 negata, non esiste o il codice non c'e',
 *                                 si digita il codice e si va avanti.
 *
 * Il punto 3 non e' un ripiego ma una garanzia: in magazzino non deve mai
 * capitare di trovarsi davanti a un articolo che non si puo' identificare.
 */

const LettoreBarcode = (() => {
  'use strict';

  const FORMATI_RICHIESTI = [
    'code_128', 'ean_13', 'ean_8', 'upc_a', 'upc_e',
    'code_39', 'code_93', 'itf', 'codabar', 'qr_code',
  ];

  const stato = {
    livello: null,        // 'nativo' | 'zxing' | 'manuale'
    formati: [],
    detector: null,
    controlli: null,      // controlli ZXing
    stream: null,         // MediaStream nativo
    fermo: false,
  };

  /** Descrive cosa e' disponibile, senza avviare nulla. */
  async function analizza() {
    const esito = {
      contestoSicuro: window.isSecureContext === true,
      permesso: null,
      haNativo: typeof window.BarcodeDetector === 'function',
      formati: [],
      fotocamere: [],
      errore: null,
    };

    if (!esito.contestoSicuro) {
      esito.errore =
        'Pagina non sicura: senza HTTPS il browser non concede la fotocamera.';
      return esito;
    }

    if (esito.haNativo) {
      try {
        esito.formati = await window.BarcodeDetector.getSupportedFormats();
      } catch (e) {
        esito.formati = [];
      }
    }

    try {
      const dispositivi = await navigator.mediaDevices.enumerateDevices();
      esito.fotocamere = dispositivi.filter((d) => d.kind === 'videoinput');
    } catch (e) {
      esito.errore = 'Fotocamera non raggiungibile: ' + e.message;
    }

    return esito;
  }

  /** Sceglie il livello 1 se c'e', altrimenti il 2, altrimenti segnala il 3. */
  async function scegli() {
    if (typeof window.BarcodeDetector === 'function') {
      try {
        const supportati = await window.BarcodeDetector.getSupportedFormats();
        const utili = FORMATI_RICHIESTI.filter((f) => supportati.includes(f));
        if (utili.length > 0) {
          stato.livello = 'nativo';
          stato.formati = utili;
          stato.detector = new window.BarcodeDetector({ formats: utili });
          return stato.livello;
        }
      } catch (e) {
        // si prosegue con il livello 2
      }
    }

    if (window.ZXing && window.ZXing.BrowserMultiFormatReader) {
      stato.livello = 'zxing';
      stato.formati = ['CODE_128', 'EAN_13', 'EAN_8', 'UPC_A', 'UPC_E',
                       'CODE_39', 'CODE_93', 'ITF', 'CODABAR', 'QR_CODE'];
      return stato.livello;
    }

    stato.livello = 'manuale';
    return stato.livello;
  }

  /**
   * Avvia la lettura sul tag <video> indicato.
   * onRilevato(codice, metodo) viene chiamata a ogni lettura.
   * Restituisce il livello effettivamente usato.
   */
  async function avvia(elementoVideo, onRilevato, suErrore) {
    const livello = await scegli();

    if (livello === 'manuale') {
      suErrore('Nessun lettore disponibile: usa l’inserimento manuale.');
      return livello;
    }

    stato.fermo = false;

    try {
      if (livello === 'nativo') {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: 'environment' } },
          audio: false,
        });
        stato.stream = stream;
        elementoVideo.srcObject = stream;
        await elementoVideo.play();
        let inCorso = false;
        const ciclo = async () => {
          if (stato.fermo || inCorso) return;
          inCorso = true;
          try {
            const trovati = await stato.detector.detect(elementoVideo);
            if (trovati.length > 0) onRilevato(trovati[0].rawValue, 'nativo');
          } catch (e) {
            // un frame non leggibile e' normale, si prosegue
          } finally {
            inCorso = false;
          }
          if (!stato.fermo) requestAnimationFrame(ciclo);
        };
        requestAnimationFrame(ciclo);
      } else {
        const lettore = new window.ZXing.BrowserMultiFormatReader();
        stato.controlli = await lettore.decodeFromVideoDevice(
          undefined,
          elementoVideo,
          (risultato, errore) => {
            if (risultato) onRilevato(risultato.getText(), 'zxing');
          }
        );
      }
    } catch (e) {
      suErrore(descriviErroreFotocamera(e));
      return 'manuale';
    }

    return livello;
  }

  /** Ferma la lettura e libera la fotocamera. */
  function ferma() {
    stato.fermo = true;
    if (stato.controlli) {
      try { stato.controlli.stop(); } catch (e) { /* gia' fermato */ }
      stato.controlli = null;
    }
    if (stato.stream) {
      stato.stream.getTracks().forEach((t) => t.stop());
      stato.stream = null;
    }
  }

  return { analizza, scegli, avvia, ferma, stato, FORMATI_RICHIESTI };
})();

/** Traduce gli errori della fotocamera in qualcosa di leggibile. */
function descriviErroreFotocamera(e) {
  const nome = e && e.name ? e.name : '';
  if (nome === 'NotAllowedError') {
    return 'Permesso fotocamera negato. Concedilo dalle impostazioni del sito.';
  }
  if (nome === 'NotFoundError' || nome === 'OverconstrainedError') {
    return 'Nessuna fotocamera trovata su questo dispositivo.';
  }
  if (nome === 'NotReadableError') {
    return 'La fotocamera è occupata da un’altra applicazione.';
  }
  if (!window.isSecureContext) {
    return 'Serve HTTPS: sulla rete locale in chiaro la fotocamera non può partire.';
  }
  return 'Errore fotocamera: ' + (e && e.message ? e.message : String(e));
}