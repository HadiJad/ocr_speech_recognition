/* Model download buttons + progress polling on the models page. */
(function () {
  "use strict";

  var meta = document.querySelector('meta[name="csrf-token"]');
  var csrfToken = meta ? meta.getAttribute("content") : "";
  var I18N = window.TinyI18n || { lang: "fa", t: function (s) { return s; }, digits: function (s) { return String(s); } };
  function t(key, params) { return I18N.t(key, params); }
  function fa(v) { return I18N.digits(v); }
  function $(sel, root) { return (root || document).querySelector(sel); }

  function statusEl(id) { return document.querySelector('[data-status-for="' + id + '"]'); }
  function progressEl(id) { return document.querySelector('[data-progress-for="' + id + '"]'); }

  function render(id, state) {
    var st = statusEl(id);
    var pr = progressEl(id);
    if (st) st.textContent = "";
    if (pr) pr.classList.add("hidden");
    if (!state) return;
    if (state.status === "downloading") {
      var pct = Math.max(0, Math.min(1, state.progress || 0));
      if (st) {
        var mb = "";
        if (state.total) mb = " (" + fa((state.bytes / 1048576).toFixed(1)) + " " + t("از") + " " + fa((state.total / 1048576).toFixed(1)) + " " + t("مگابایت") + ")";
        st.textContent = t("در حال دانلود…") + " " + fa(Math.round(pct * 100)) + (I18N.lang === "fa" ? "٪" : "%") + mb;
      }
      if (pr) {
        pr.classList.remove("hidden");
        var bar = pr.querySelector(".progress-bar");
        if (bar) bar.style.width = (pct * 100).toFixed(1) + "%";
      }
    } else if (state.status === "error") {
      if (st) st.textContent = t("خطا:") + " " + (state.error || t("دانلود ناموفق بود"));
      if (pr) pr.classList.add("hidden");
    } else if (state.status === "done") {
      if (st) st.textContent = t("دانلود کامل شد ✓ در حال بازخوانی صفحه…");
      if (pr) {
        pr.classList.remove("hidden");
        var b = pr.querySelector(".progress-bar");
        if (b) b.style.width = "100%";
      }
      setTimeout(function () { window.location.reload(); }, 700);
    }
  }

  function poll(id) {
    fetch("/api/models/" + encodeURIComponent(id) + "/download/status/", { headers: { "Accept": "application/json" } })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) throw new Error(data.error || t("خطای ناشناخته"));
        render(id, data.state);
        if (data.state && (data.state.status === "downloading")) {
          setTimeout(function () { poll(id); }, 700);
        } else if (data.state && data.state.status === "error") {
          var btn = document.querySelector('.js-download[data-id="' + id + '"]');
          if (btn) { btn.disabled = false; btn.textContent = t("تلاش دوباره"); }
        }
      })
      .catch(function (err) {
        var st = statusEl(id);
        if (st) st.textContent = t("خطا در بررسی وضعیت:") + " " + err.message;
        setTimeout(function () { poll(id); }, 2000);
      });
  }

  document.addEventListener("click", function (ev) {
    var btn = ev.target.closest ? ev.target.closest(".js-download") : null;
    if (!btn) return;
    var id = btn.getAttribute("data-id");
    if (!id) return;
    btn.disabled = true;
    btn.textContent = t("در حال شروع…");
    var body = new FormData();
    body.append("id", id);
    fetch("/api/models/" + encodeURIComponent(id) + "/download/", {
      method: "POST",
      headers: { "X-CSRFToken": csrfToken, "Accept": "application/json" },
      body: body
    })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        if (!res.data.ok) throw new Error(res.data.error || t("شروع دانلود ناموفق بود"));
        render(id, res.data.state);
        if (res.data.state && res.data.state.status === "done") {
          setTimeout(function () { window.location.reload(); }, 600);
        } else {
          setTimeout(function () { poll(id); }, 500);
        }
      })
      .catch(function (err) {
        btn.disabled = false;
        btn.textContent = t("تلاش دوباره");
        var st = statusEl(id);
        if (st) st.textContent = t("خطا:") + " " + err.message;
      });
  });

  // Resume progress display for downloads that are already running (e.g. after reload).
  document.querySelectorAll("[data-id]:not(.installed)").forEach(function (card) {
    var id = card.getAttribute("data-id");
    if (!id) return;
    fetch("/api/models/" + encodeURIComponent(id) + "/download/status/", { headers: { "Accept": "application/json" } })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (data.ok && data.state && data.state.status === "downloading") {
          render(id, data.state);
          setTimeout(function () { poll(id); }, 700);
        }
      })
      .catch(function () {});
  });
})();
