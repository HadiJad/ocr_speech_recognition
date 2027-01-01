/* Khatkhan OCR page: upload/read Persian images or PDFs via the Django API. */
(function () {
  "use strict";

  var I18N = window.TinyI18n || { lang: "fa", t: function (s) { return s; }, digits: function (s) { return String(s); } };
  function t(key, params) { return I18N.t(key, params); }
  function fa(v) { return I18N.digits(v); }
  function $(sel, root) { return (root || document).querySelector(sel); }

  function getCookie(name) {
    var m = document.cookie.match(new RegExp("(?:^|; )" + name.replace(/([.*+?^${}()|[\]\\])/g, "\\$1") + "=([^;]*)"));
    return m ? decodeURIComponent(m[1]) : "";
  }
  var csrfMeta = document.querySelector('meta[name="csrf-token"]');
  var csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : getCookie("csrftoken");

  // ------------------------------------------------------------------ shared helpers
  function formatBytes(n) {
    if (!n && n !== 0) return "";
    if (n < 1024) return fa(n) + " " + t("بایت");
    if (n < 1024 * 1024) return fa((n / 1024).toFixed(1)) + " " + t("کیلوبایت");
    return fa((n / 1048576).toFixed(1)) + " " + t("مگابایت");
  }
  function confFa(value) {
    var n = Number(value);
    if (!isFinite(n)) return "—";
    return fa(Math.round(n * 100)) + (I18N.lang === "fa" ? "٪" : "%");
  }
  function makeChip(text, cls) {
    var span = document.createElement("span");
    span.className = "chip" + (cls ? " " + cls : "");
    span.textContent = text;
    return span;
  }

  // Append text containing ⟦unsure⟧ spans as DOM nodes (text + highlighted <mark>).
  function appendMarked(container, text) {
    text = String(text == null ? "" : text);
    var re = /⟦([\s\S]*?)⟧/g;
    var last = 0, m;
    while ((m = re.exec(text)) !== null) {
      if (m.index > last) container.appendChild(document.createTextNode(text.slice(last, m.index)));
      var mark = document.createElement("mark");
      mark.className = "ocr-unsure";
      mark.title = t("کلمه یا عدد نامطمئن");
      mark.textContent = m[1];
      container.appendChild(mark);
      last = re.lastIndex;
    }
    if (last < text.length) container.appendChild(document.createTextNode(text.slice(last)));
  }

  function copyText(text, btn) {
    if (!text) return;
    var done = function () {
      if (!btn) return;
      var old = btn.getAttribute("data-label") || btn.textContent;
      btn.setAttribute("data-label", old);
      btn.textContent = t("کپی شد ✓");
      setTimeout(function () { btn.textContent = old; }, 1500);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function () { fallbackCopy(text, done); });
    } else {
      fallbackCopy(text, done);
    }
  }
  function fallbackCopy(text, done) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); done(); } catch (e) {}
    document.body.removeChild(ta);
  }

  // ------------------------------------------------------------------ detail page
  function initDetail() {
    var tabs = document.getElementById("ocr-page-tabs");
    var panels = Array.prototype.slice.call(document.querySelectorAll(".ocr-page-panel"));
    if (tabs) {
      var buttons = Array.prototype.slice.call(tabs.querySelectorAll(".ocr-page-tab"));
      buttons.forEach(function (btn) {
        btn.addEventListener("click", function () {
          var idx = btn.getAttribute("data-page-index");
          buttons.forEach(function (b) {
            var on = b === btn;
            b.classList.toggle("active", on);
            b.setAttribute("aria-selected", on ? "true" : "false");
          });
          panels.forEach(function (p) {
            p.classList.toggle("hidden", p.getAttribute("data-page-index") !== idx);
          });
        });
      });
    }
    var copyBtn = document.getElementById("ocr-copy-btn");
    var src = document.getElementById("ocr-copy-source");
    if (copyBtn && src) {
      copyBtn.addEventListener("click", function () { copyText(src.value, copyBtn); });
    }
  }

  // ------------------------------------------------------------------ index page
  function initIndex() {
    var root = $("#ocr-input-card");
    var els = {
      root: root,
      dropzone: $("#ocr-dropzone"),
      fileInput: $("#ocr-file-input"),
      fileChip: $("#ocr-file-chip"),
      fileName: $("#ocr-file-name"),
      fileSize: $("#ocr-file-size"),
      fileClear: $("#ocr-file-clear"),
      nastaliq: $("#ocr-nastaliq"),
      asPrinted: $("#ocr-as-printed"),
      pages: $("#ocr-pages"),
      submitBtn: $("#ocr-submit-btn"),
      hint: $("#ocr-hint"),
      alert: $("#ocr-alert"),
      statusCard: $("#ocr-status-card"),
      statusElapsed: $("#ocr-status-elapsed"),
      resultCard: $("#ocr-result-card"),
      resultMeta: $("#ocr-result-meta"),
      pageTabs: $("#ocr-page-tabs"),
      resultLines: $("#ocr-result-lines"),
      copyBtn: $("#ocr-copy-btn"),
      txtLink: $("#ocr-txt-link"),
      docxLink: $("#ocr-docx-link"),
      detailLink: $("#ocr-detail-link"),
      recentList: $("#ocr-recent-list")
    };
    if (!els.dropzone) return;

    var state = {
      available: root.getAttribute("data-available") === "1",
      maxUploadMb: parseInt(root.getAttribute("data-max-upload-mb") || "100", 10) || 100,
      file: null,
      submitting: false,
      timer: null,
      submitStart: 0,
      result: null,
      activePage: 0
    };

    function showAlert(msg) {
      if (!els.alert) return;
      els.alert.textContent = msg;
      els.alert.classList.remove("hidden");
      try { els.alert.scrollIntoView({ behavior: "smooth", block: "center" }); } catch (e) {}
    }
    function hideAlert() {
      if (!els.alert) return;
      els.alert.classList.add("hidden");
      els.alert.textContent = "";
    }

    function refreshUi() {
      var canSubmit = state.available && !!state.file && !state.submitting;
      els.submitBtn.disabled = !canSubmit;
      var msg = "";
      if (!state.available) {
        msg = t("موتور خط‌خوان در دسترس نیست؛ ابتدا مدل را نصب کنید.");
      } else if (!state.file) {
        msg = t("فایل تصویر یا PDF انتخاب کنید.");
      } else if (/\.pdf$/i.test(state.file.name || "")) {
        var spec = (els.pages.value || "").trim();
        msg = spec ? t("PDF آماده است؛ صفحات «{spec}» خوانده می‌شوند.", { spec: spec }) : t("PDF آماده است؛ همهٔ صفحات خوانده می‌شوند.");
      } else {
        msg = t("فایل تصویر آماده است.");
      }
      els.hint.textContent = msg;
    }

    function setFile(file) {
      if (!file) return;
      if (!file.size) { showAlert(t("فایل انتخاب‌شده خالی است.")); return; }
      var maxBytes = state.maxUploadMb * 1024 * 1024;
      if (file.size > maxBytes) {
        showAlert(t("حجم فایل بیشتر از حد مجاز ({limit_mb} مگابایت) است.", { limit_mb: fa(state.maxUploadMb) }));
        return;
      }
      state.file = file;
      els.fileName.textContent = file.name || "scan";
      els.fileSize.textContent = formatBytes(file.size) + (file.type ? " · " + file.type : "");
      els.fileChip.classList.remove("hidden");
      els.dropzone.classList.add("has-file");
      hideAlert();
      refreshUi();
    }

    function clearFile(ev) {
      if (ev) ev.stopPropagation();
      state.file = null;
      els.fileInput.value = "";
      els.fileChip.classList.add("hidden");
      els.dropzone.classList.remove("has-file");
      refreshUi();
    }

    function bindFileEvents() {
      els.dropzone.addEventListener("click", function (ev) {
        if (ev.target === els.fileInput) return;
        if (ev.target === els.fileClear || (ev.target.closest && ev.target.closest("#ocr-file-clear"))) return;
        els.fileInput.click();
      });
      els.dropzone.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); els.fileInput.click(); }
      });
      els.fileInput.addEventListener("change", function () {
        if (els.fileInput.files && els.fileInput.files[0]) setFile(els.fileInput.files[0]);
      });
      els.fileChip.addEventListener("click", function (ev) { ev.stopPropagation(); });
      els.fileClear.addEventListener("click", clearFile);
      ["dragenter", "dragover"].forEach(function (name) {
        els.dropzone.addEventListener(name, function (ev) {
          ev.preventDefault(); ev.stopPropagation();
          els.dropzone.classList.add("dragover");
        });
      });
      ["dragleave", "dragend"].forEach(function (name) {
        els.dropzone.addEventListener(name, function (ev) {
          ev.preventDefault(); ev.stopPropagation();
          els.dropzone.classList.remove("dragover");
        });
      });
      els.dropzone.addEventListener("drop", function (ev) {
        ev.preventDefault(); ev.stopPropagation();
        els.dropzone.classList.remove("dragover");
        var files = ev.dataTransfer && ev.dataTransfer.files;
        if (files && files.length) setFile(files[0]);
      });
    }

    // ----- result rendering -----
    function renderPage(index) {
      var pages = (state.result && state.result.pages) || [];
      state.activePage = index;
      var tabs = els.pageTabs.querySelectorAll(".ocr-page-tab");
      Array.prototype.forEach.call(tabs, function (tab, i) {
        var on = i === index;
        tab.classList.toggle("active", on);
        tab.setAttribute("aria-selected", on ? "true" : "false");
      });
      els.resultLines.innerHTML = "";
      var page = pages[index];
      if (!page || !page.lines || !page.lines.length) {
        var empty = document.createElement("p");
        empty.className = "empty";
        empty.textContent = t("در این صفحه خطی پیدا نشد.");
        els.resultLines.appendChild(empty);
        return;
      }
      page.lines.forEach(function (line) {
        var row = document.createElement("div");
        row.className = "ocr-line" + (line.sure ? "" : " is-unsure");

        if (!line.sure) {
          var q = document.createElement("span");
          q.className = "ocr-q";
          q.title = t("خط نامطمئن");
          q.textContent = I18N.lang === "fa" ? "؟" : "?";
          row.appendChild(q);
        }
        var body = document.createElement("div");
        body.className = "ocr-line-body";
        var textSpan = document.createElement("span");
        textSpan.className = "ocr-line-text";
        appendMarked(textSpan, line.text || "");
        body.appendChild(textSpan);
        if (line.proposed) {
          var prop = document.createElement("span");
          prop.className = "ocr-proposed";
          prop.textContent = line.proposed;
          body.appendChild(prop);
        }
        row.appendChild(body);

        var conf = document.createElement("span");
        conf.className = "ocr-conf";
        conf.title = t("میانگین اطمینان خواننده");
        conf.textContent = confFa(line.conf);
        row.appendChild(conf);

        els.resultLines.appendChild(row);
      });
    }

    function buildTabs(pages) {
      els.pageTabs.innerHTML = "";
      if (!pages || pages.length <= 1) {
        els.pageTabs.classList.add("hidden");
        return;
      }
      els.pageTabs.classList.remove("hidden");
      pages.forEach(function (p, i) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "ocr-page-tab" + (i === 0 ? " active" : "");
        btn.setAttribute("role", "tab");
        btn.setAttribute("aria-selected", i === 0 ? "true" : "false");
        btn.appendChild(document.createTextNode(t("صفحهٔ") + " " + fa(p.page) + " "));
        var small = document.createElement("small");
        small.textContent = fa(p.line_count) + " " + t("خط");
        btn.appendChild(small);
        btn.addEventListener("click", function () { renderPage(i); });
        els.pageTabs.appendChild(btn);
      });
    }

    function prependRecent(data) {
      if (!els.recentList) return;
      var empty = document.getElementById("ocr-recent-empty");
      if (empty) empty.remove();
      var a = document.createElement("a");
      a.className = "recent-item";
      a.href = data.detail_url || "#";
      var ic = document.createElement("span");
      ic.className = "recent-ic";
      ic.setAttribute("aria-hidden", "true");
      ic.textContent = "📄";
      var body = document.createElement("span");
      body.className = "recent-body";
      var strong = document.createElement("strong");
      strong.className = "recent-text";
      var text = (data.text || t("(بدون متن)")).replace(/\s+/g, " ").trim();
      strong.textContent = text.length > 90 ? text.slice(0, 89) + "…" : text;
      var small = document.createElement("small");
      small.textContent = (data.kind_label || "") + " · " + fa(data.processed_pages || 0) + " " + t("صفحه") + " · " + fa(data.lines_count || 0) + " " + t("خط") + " · " + t("الان");
      body.appendChild(strong);
      body.appendChild(small);
      a.appendChild(ic);
      a.appendChild(body);
      els.recentList.insertBefore(a, els.recentList.firstChild);
      while (els.recentList.children.length > 6) {
        els.recentList.removeChild(els.recentList.lastChild);
      }
    }

    function renderResult(data) {
      state.result = data;
      state.activePage = 0;

      els.resultMeta.innerHTML = "";
      els.resultMeta.appendChild(makeChip(data.kind_label || t("سند")));
      if (data.original_name) {
        var name = data.original_name;
        if (name.length > 36) name = name.slice(0, 35) + "…";
        els.resultMeta.appendChild(makeChip(name));
      }
      var pagesLabel = t("صفحه‌ها:") + " " + fa(data.processed_pages || 0);
      if (data.page_count > data.processed_pages) pagesLabel += " " + t("از") + " " + fa(data.page_count);
      els.resultMeta.appendChild(makeChip(pagesLabel));
      els.resultMeta.appendChild(makeChip(t("خطوط:") + " " + fa(data.lines_count || 0)));
      els.resultMeta.appendChild(makeChip(t("نامطمئن:") + " " + fa(data.unsure_words || 0) + " " + t("کلمه") + " / " + fa(data.unsure_lines || 0) + " " + t("خط")));
      els.resultMeta.appendChild(makeChip(t("زمان پردازش:") + " " + fa(Number(data.processing_time || 0).toFixed(2)) + " " + t("ثانیه")));
      if (data.nastaliq) els.resultMeta.appendChild(makeChip(t("نستعلیق")));
      if (data.as_printed) els.resultMeta.appendChild(makeChip(t("شکل چاپی (ک/گ)")));

      buildTabs(data.pages || []);
      renderPage(0);

      els.txtLink.href = data.txt_url || "#";
      els.docxLink.href = data.docx_url || "#";
      els.docxLink.classList.toggle("hidden", !data.can_docx);
      els.detailLink.href = data.detail_url || "#";

      els.resultCard.classList.remove("hidden");
      try { els.resultCard.scrollIntoView({ behavior: "smooth", block: "start" }); } catch (e) {}
      prependRecent(data);
    }

    // ----- submit -----
    function submit() {
      if (state.submitting || !state.file || !state.available) return;
      hideAlert();
      state.submitting = true;
      refreshUi();
      els.resultCard.classList.add("hidden");
      els.statusCard.classList.remove("hidden");
      state.submitStart = Date.now();
      els.statusElapsed.textContent = fa(0);
      if (state.timer) clearInterval(state.timer);
      state.timer = setInterval(function () {
        els.statusElapsed.textContent = fa(Math.floor((Date.now() - state.submitStart) / 1000));
      }, 300);
      try { els.statusCard.scrollIntoView({ behavior: "smooth", block: "nearest" }); } catch (e) {}

      var fd = new FormData();
      fd.append("file", state.file, state.file.name || "scan");
      fd.append("nastaliq", els.nastaliq.checked ? "1" : "0");
      fd.append("as_printed", els.asPrinted.checked ? "1" : "0");
      var pages = (els.pages.value || "").trim();
      if (pages) fd.append("pages", pages);

      fetch("/api/ocr/", {
        method: "POST",
        headers: { "X-CSRFToken": csrfToken, "Accept": "application/json" },
        body: fd
      }).then(function (resp) {
        return resp.json().catch(function () {
          var msg = resp.status === 403
            ? t("توکن امنیتی نامعتبر است؛ صفحه را دوباره بارگذاری کنید.")
            : t("پاسخ نامعتبر از سرور (کد {code})", { code: resp.status });
          return { ok: false, error: msg };
        }).then(function (data) { return { resp: resp, data: data }; });
      }).then(function (res) {
        if (!res.resp.ok || !res.data.ok) {
          showAlert(res.data.error || t("خطا در تشخیص متن (کد {code})", { code: res.resp.status }));
          return;
        }
        renderResult(res.data);
      }).catch(function (err) {
        showAlert(t("ارتباط با سرور برقرار نشد:") + " " + err.message);
      }).finally(function () {
        if (state.timer) { clearInterval(state.timer); state.timer = null; }
        els.statusCard.classList.add("hidden");
        state.submitting = false;
        refreshUi();
      });
    }

    bindFileEvents();
    els.submitBtn.addEventListener("click", submit);
    els.pages.addEventListener("input", refreshUi);
    els.copyBtn.addEventListener("click", function () {
      if (state.result) copyText(state.result.text, els.copyBtn);
    });
    refreshUi();
  }

  // ------------------------------------------------------------------ boot
  function boot() {
    if (document.getElementById("ocr-dropzone")) initIndex();
    else initDetail();
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
