/* Shared UI helpers: translations, theme switch, header menus and confirm dialogs. */
(function () {
  "use strict";

  var data = { lang: "fa", dir: "rtl", strings: {} };
  var dataEl = document.getElementById("i18n-data");
  if (dataEl) {
    try { data = JSON.parse(dataEl.textContent || "{}") || data; } catch (e) {}
  }
  if (!data.strings) data.strings = {};

  var FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹";
  var AR_DIGITS = "٠١٢٣٤٥٦٧٨٩";

  function t(key, params) {
    var out = Object.prototype.hasOwnProperty.call(data.strings, key) ? data.strings[key] : key;
    if (params) {
      out = String(out).replace(/\{(\w+)\}/g, function (m, name) {
        return params[name] != null ? params[name] : m;
      });
    }
    return out;
  }

  // Convert ASCII digits to Persian digits only when the UI language is Persian.
  function digits(value) {
    var s = String(value == null ? "" : value);
    if (data.lang !== "fa") return s;
    return s.replace(/[0-9]/g, function (d) { return FA_DIGITS[+d]; });
  }

  function localizeDigits(value) {
    // Convert Eastern Arabic digits (used by some browsers) to ASCII in non-Persian UI.
    var s = String(value == null ? "" : value);
    if (data.lang === "fa") return s;
    return s.replace(/[۰-۹]/g, function (d) { return String(FA_DIGITS.indexOf(d)); })
            .replace(/[٠-٩]/g, function (d) { return String(AR_DIGITS.indexOf(d)); });
  }

  window.TinyI18n = {
    lang: data.lang,
    dir: data.dir,
    isRtl: data.dir === "rtl",
    t: t,
    digits: digits,
    localizeDigits: localizeDigits
  };
  window.t = t;

  // ------------------------------------------------------------------ theme
  function currentTheme() {
    return document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
  }
  function applyTheme(theme) {
    theme = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", theme);
    var btn = document.getElementById("theme-toggle");
    if (btn) {
      btn.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
      btn.setAttribute("title", t(theme === "dark" ? "حالت روشن" : "حالت تاریک"));
    }
  }
  function initTheme() {
    var btn = document.getElementById("theme-toggle");
    if (!btn) return;
    applyTheme(currentTheme());
    btn.addEventListener("click", function () {
      var next = currentTheme() === "dark" ? "light" : "dark";
      applyTheme(next);
      try { localStorage.setItem("tinyasr-theme", next); } catch (e) {}
    });
  }

  // ------------------------------------------------------------------ menus
  function initMenus() {
    document.addEventListener("click", function (ev) {
      document.querySelectorAll("details.menu-dd[open]").forEach(function (dd) {
        if (!dd.contains(ev.target)) dd.removeAttribute("open");
      });
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") {
        document.querySelectorAll("details.menu-dd[open]").forEach(function (dd) { dd.removeAttribute("open"); });
      }
    });
  }

  // ------------------------------------------------------------------ confirm forms
  function initConfirms() {
    document.addEventListener("submit", function (ev) {
      var form = ev.target;
      if (!form || !form.getAttribute) return;
      var msg = form.getAttribute("data-confirm");
      if (!msg) return;
      if (!window.confirm(msg)) ev.preventDefault();
    });
  }

  function init() {
    initTheme();
    initMenus();
    initConfirms();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
