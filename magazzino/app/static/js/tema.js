/**
 * Tema chiaro/scuro scelto a mano, salvato solo su questo dispositivo.
 *
 * Senza scelta il tema segue il sistema (automatico). Il pulsante nella
 * testata cicla automatico -> chiaro -> scuro -> automatico. La scelta sta
 * in localStorage: ogni telefono o PC puo' avere il suo tema, e non tocca
 * gli altri dispositivi.
 */

(function () {
  const CHIAVE = 'partflow-tema';
  const MODI = ['auto', 'chiaro', 'scuro'];
  const ETICHETTE = {
    auto: 'Tema: automatico (segue il sistema). Tocca per passare al tema chiaro.',
    chiaro: 'Tema: chiaro. Tocca per passare al tema scuro.',
    scuro: 'Tema: scuro. Tocca per passare al tema automatico.',
  };

  function leggiSalvato() {
    try {
      const salvato = localStorage.getItem(CHIAVE);
      return salvato === 'chiaro' || salvato === 'scuro' ? salvato : 'auto';
    } catch (errore) {
      return 'auto';
    }
  }

  function salva(modo) {
    try {
      if (modo === 'auto') localStorage.removeItem(CHIAVE);
      else localStorage.setItem(CHIAVE, modo);
    } catch (errore) {
      // Senza localStorage la scelta vale solo finche' la pagina resta aperta.
    }
  }

  function aggiornaBarraStato(modo) {
    const chiaro = document.querySelector('meta[name="theme-color"][media*="light"]');
    const scuro = document.querySelector('meta[name="theme-color"][media*="dark"]');
    if (!chiaro || !scuro) return;
    if (modo === 'chiaro') {
      chiaro.setAttribute('media', 'all');
      scuro.setAttribute('media', 'not all');
    } else if (modo === 'scuro') {
      chiaro.setAttribute('media', 'not all');
      scuro.setAttribute('media', 'all');
    } else {
      chiaro.setAttribute('media', '(prefers-color-scheme: light)');
      scuro.setAttribute('media', '(prefers-color-scheme: dark)');
    }
  }

  function applica(modo) {
    const radice = document.documentElement;
    if (modo === 'auto') delete radice.dataset.tema;
    else radice.dataset.tema = modo;
    salva(modo);
    aggiornaBarraStato(modo);
  }

  document.addEventListener('DOMContentLoaded', () => {
    const bottone = document.getElementById('btn-tema');
    if (!bottone) return; // pagina senza testata

    let modo = leggiSalvato();

    function mostra() {
      bottone.hidden = false;
      bottone.setAttribute('aria-label', ETICHETTE[modo]);
      bottone.setAttribute('title', ETICHETTE[modo]);
    }

    // Allineamento: l'HTML si apre con l'etichetta del tema automatico.
    bottone.addEventListener('click', () => {
      const prossimo = MODI[(MODI.indexOf(modo) + 1) % MODI.length];
      modo = prossimo;
      applica(modo);
      mostra();
    });

    applica(modo);
    mostra();
  });
})();
