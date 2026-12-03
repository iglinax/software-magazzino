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
    annuncia('');
    segnaOccupata(true);
  });

  document.addEventListener('htmx:afterRequest', (evento) => {
    const form = evento.detail.elt;
    if (!(form instanceof Element) || !form.classList.contains('form-quantita')) return;
    segnaOccupata(false);
    if (evento.detail.successful) {
      annuncia('Quantita\' salvata.');
    } else {
      annuncia('Salvataggio non riuscito. Riprova.');
    }
  });
});
