// DangerZone JMK – vizuální skin (trvale aktivní: Neo-Brutalismus)
// Přepínač skinů byl odstraněn na žádost uživatele – rozhraní má čistý vzhled.
(function () {
  const STORAGE_KEY = "dz-skin";

  function applySkin() {
    document.documentElement.setAttribute("data-skin", "brutal");
    try { localStorage.setItem(STORAGE_KEY, "brutal"); } catch (e) { /* private mode */ }
  }

  // Okamžitá aplikace výchozího Neo-Brutal stylu
  applySkin();
})();
