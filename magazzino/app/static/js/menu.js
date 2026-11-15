/**
 * Menu di navigazione apribile.
 *
 * Sulla barra in alto restano sempre tre voci: scarico, carico e giacenze.
 * Sono le tre operazioni del magazziniere: devono restare a portata di
 * pollice, sempre in vista.
 *
 * Tutto il resto sta in un menu che si apre e si chiude. Prima le voci
 * erano tutte in fila: sul telefono la barra non ci entrava e finiva
 * tagliata sul lato destro, senza che si potesse capire che esisteva.
 */

document.addEventListener('DOMContentLoaded', () => {
  const bottone = document.getElementById('btn-menu');
  const menu = document.getElementById('menu-navigazione');
  if (!bottone || !menu) return; // la pagina non ha la barra col menu

  function apri() {
    menu.hidden = false;
    bottone.setAttribute('aria-expanded', 'true');
  }

  function chiudi() {
    menu.hidden = true;
    bottone.setAttribute('aria-expanded', 'false');
  }

  function alterna() {
    if (menu.hidden) apri();
    else chiudi();
  }

  bottone.addEventListener('click', (evento) => {
    // senza stopPropagation il clic sul pulsante arriverebbe subito al
    // gestore "clic fuori" e il menu si richiuderebbe da solo
    evento.stopPropagation();
    alterna();
  });

  // cliccando fuori dal menu, questo si chiude
  document.addEventListener('click', (evento) => {
    if (menu.hidden) return;
    if (menu.contains(evento.target) || bottone.contains(evento.target)) return;
    chiudi();
  });

  // e con la tastiera: il tasto Esc chiude il menu
  document.addEventListener('keydown', (evento) => {
    if (evento.key !== 'Escape' || menu.hidden) return;
    chiudi();
    bottone.focus();
  });

  // si parte sempre da chiuso
  chiudi();
});
