/**
 * Blocchi richiudibili.
 *
 * Un bottone con la freccina apre e chiude una sezione: sul telefono non
 * serve vedere tutto sempre. "Perche' entra" nella schermata di movimento,
 * "da sistemare" sulla dashboard.
 *
 * Il punto di partenza e' sempre quello deciso dal template: la sezione
 * parte aperta (senza l'attributo `hidden`) o chiusa (con l'attributo), e il
 * bottone si mette d'accordo.
 */

globalThis.Richiudibile = (() => {
  'use strict';

  /**
   * Collega un elemento bottone alla sua sezione.
   *
   * @param {Element} bottone        il bottone con la freccia
   * @param {Element} zona           la sezione da aprire e chiudere
   * @param {Function} [alRiaprire] richiamata quando la sezione si apre
   * @returns {object|null} i comandi, oppure null se gli elementi non ci sono
   */
  function collegaElemento(bottone, zona, alRiaprire) {
    if (!bottone || !zona) return null;
    if (bottone._richiudibileCollegato) return null;
    bottone._richiudibileCollegato = true;

    function apri() {
      zona.hidden = false;
      bottone.setAttribute('aria-expanded', 'true');
      if (alRiaprire) alRiaprire();
    }

    function chiudi() {
      zona.hidden = true;
      bottone.setAttribute('aria-expanded', 'false');
    }

    function alterna() {
      if (zona.hidden) apri();
      else chiudi();
    }

    bottone.addEventListener('click', (evento) => {
      // senza stopPropagation il clic sul bottone arriverebbe subito al
      // gestore "clic fuori" e la sezione si richiuderebbe da sola
      evento.stopPropagation();
      alterna();
    });

    // il template decide lo stato iniziale: se la sezione parte chiusa
    // anche il bottone deve dirlo
    bottone.setAttribute('aria-expanded', zona.hidden ? 'false' : 'true');

    return { apri, chiudi, alterna };
  }

  function collega(idBottone, idZona, alRiaprire) {
    return collegaElemento(
      document.getElementById(idBottone),
      document.getElementById(idZona),
      alRiaprire,
    );
  }

  /**
   * Collega tutti i bottoni marcati con `data-richiudibile`.
   *
   * Il bottone deve avere `aria-controls` verso la zona da aprire: cosi'
   * il collegamento e' dichiarato nel markup e non serve un id per ogni
   * script. Lo usa lo storico per i pulsanti "Righe".
   */
  function collegaTutti(selettore = '[data-richiudibile]') {
    if (typeof document.querySelectorAll !== 'function') return;
    document.querySelectorAll(selettore).forEach((bottone) => {
      const idZona = bottone.getAttribute('aria-controls');
      if (!idZona) return;
      collegaElemento(bottone, document.getElementById(idZona));
    });
  }

  document.addEventListener('DOMContentLoaded', () => collegaTutti());

  return { collega, collegaTutti };
})();
