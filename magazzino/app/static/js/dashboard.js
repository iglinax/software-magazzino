/**
 * Dashboard.
 *
 * Il blocco "da sistemare" sta in fondo e parte chiuso: e' la lista delle
 * cose da rimettere a posto, non il lavoro del momento. Si apre con la
 * freccia quando serve.
 */

document.addEventListener('DOMContentLoaded', () => {
  if (!document.getElementById('btn-allarmi')) return; // nessun allarme
  Richiudibile.collega('btn-allarmi', 'zona-allarmi');
});
