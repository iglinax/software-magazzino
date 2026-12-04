/**
 * Rispetto di `prefers-reduced-motion` anche lato HTMX.
 *
 * Il CSS azzera transizioni e animazioni, ma HTMX ha due tempi propri
 * (swap e settle) che resterebbero attivi: con `reduce` vanno a zero.
 * Nessun effetto con la preferenza normale.
 */

if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
  document.addEventListener('DOMContentLoaded', () => {
    if (!window.htmx) return;
    window.htmx.config.defaultSwapDelay = 0;
    window.htmx.config.defaultSettleDelay = 0;
  });
}
