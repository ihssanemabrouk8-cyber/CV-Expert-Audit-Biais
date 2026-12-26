/* Applique le thème mémorisé avant le premier affichage (évite le flash blanc). */
try {
  var t = localStorage.getItem('cvx-theme');
  if (!t && window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches) t = 'dark';
  if (t) document.documentElement.dataset.theme = t;
} catch (e) { /* stockage indisponible : thème clair */ }
