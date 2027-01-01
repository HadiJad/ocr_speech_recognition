/* Settings page: search/filter speech languages. Download buttons are handled by models.js. */
(function () {
  "use strict";

  function t(key) {
    return window.TinyI18n ? window.TinyI18n.t(key) : key;
  }

  function init() {
    var input = document.getElementById("language-search");
    var grid = document.getElementById("language-grid");
    if (!input || !grid) return;
    var cards = Array.prototype.slice.call(grid.querySelectorAll(".lang-install-card"));
    var empty = document.getElementById("language-search-empty");

    function apply() {
      var q = (input.value || "").trim().toLowerCase();
      var shown = 0;
      cards.forEach(function (card) {
        var hay = card.getAttribute("data-search") || "";
        var match = !q || hay.indexOf(q) !== -1;
        card.classList.toggle("hidden", !match);
        if (match) shown++;
      });
      if (empty) empty.classList.toggle("hidden", shown !== 0);
    }

    var timer = null;
    input.addEventListener("input", function () {
      if (timer) clearTimeout(timer);
      timer = setTimeout(apply, 120);
    });
    apply();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
