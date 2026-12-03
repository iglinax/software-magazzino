/**
 * Editor della distinta.
 *
 * La quantita' non si salva piu' da sola al cambio del campo: si preme
 * "Salva". Qui diamo un riscontro esplicito a chi usa il telefono, cosi'
 * non resta il dubbio se la modifica e' passata o no.
 */

document.addEventListener('DOMContentLoaded', () => {
  const esito = document.getElementById('esito-distinta');
  const tabella = document.getElementById('tabella-distinta');
  let salvataggioInCorso = false;

  function annuncia(messaggio) {
    if (!esito) return;
    esito.textContent = messaggio;
  }

  function segnaOccupata(occupata) {
    if (!tabella) return;
    if (occupata) tabella.setAttribute('aria-busy', 'true');
    else tabella.removeAttribute('aria-busy');
  }

  document.addEventListener('htmx:beforeRequest', (evento) => {
    const form = evento.detail.elt;
    if (!(form instanceof Element) || !form.classList.contains('form-quantita')) return;
    salvataggioInCorso = true;
    annuncia('');
    segnaOccupata(true);
  });

  document.addEventListener('htmx:afterRequest', (evento) => {
    // Attenzione: in HTMX 2 `afterRequest` viene sparato sul TARGET della
    // richiesta (la tabella), non sul form che l'ha innescata. Per questo
    // serve il flag scritto in `beforeRequest`: non si puo' riconoscere
    // il salvataggio controllando la classe di `evento.detail.elt`.
    if (!salvataggioInCorso || evento.detail.target !== tabella) return;
    salvataggioInCorso = false;
    segnaOccupata(false);
    if (evento.detail.successful) {
      annuncia('Quantita\' salvata.');
    } else {
      annuncia('Salvataggio non riuscito. Riprova.');
    }
  });
});
