/* tinyASR web app: upload / record audio, call the Django API, render results. */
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

  var els = {
    dropzone: $("#dropzone"),
    fileInput: $("#file-input"),
    fileChip: $("#file-chip"),
    fileName: $("#file-name"),
    fileSize: $("#file-size"),
    fileClear: $("#file-clear"),
    recordBtn: $("#record-btn"),
    recordLabel: $("#record-label"),
    recStatus: $("#rec-status"),
    recTimer: $("#rec-timer"),
    modelSelect: $("#model-select"),
    languageSelect: $("#language-select"),
    beamSelect: $("#beam-select"),
    ctxTitle: $("#ctx-title"),
    ctxDesc: $("#ctx-desc"),
    ctxCaption: $("#ctx-caption"),
    submitBtn: $("#submit-btn"),
    modelHint: $("#model-hint"),
    alert: $("#alert"),
    statusCard: $("#status-card"),
    statusTitle: $("#status-title"),
    statusElapsed: $("#status-elapsed"),
    resultCard: $("#result-card"),
    resultText: $("#result-text"),
    resultMeta: $("#result-meta"),
    resultAudio: $("#result-audio"),
    resultWords: $("#result-words"),
    wordsCount: $("#words-count"),
    copyBtn: $("#copy-btn"),
    txtLink: $("#txt-link"),
    srtLink: $("#srt-link"),
    detailLink: $("#detail-link"),
    recentList: $("#recent-list")
  };

  var state = {
    catalog: null,
    file: null,
    submitting: false,
    recording: false,
    mediaRecorder: null,
    stream: null,
    chunks: [],
    timerId: null,
    recStart: 0,
    statusTimer: null,
    submitStart: 0,
    lastResult: null
  };

  // ------------------------------------------------------------------ helpers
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
  function formatBytes(n) {
    if (!n && n !== 0) return "";
    if (n < 1024) return fa(n) + " " + t("بایت");
    if (n < 1024 * 1024) return fa((n / 1024).toFixed(1)) + " " + t("کیلوبایت");
    return fa((n / 1048576).toFixed(1)) + " " + t("مگابایت");
  }
  function formatClock(seconds) {
    seconds = Math.max(0, Math.floor(seconds));
    var m = Math.floor(seconds / 60), s = seconds % 60;
    return fa(String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0"));
  }
  function formatTime(sec) {
    sec = Math.max(0, Number(sec) || 0);
    var m = Math.floor(sec / 60), s = sec - m * 60;
    return fa(String(m)) + ":" + fa(s.toFixed(1).padStart(4, "0"));
  }

  // ------------------------------------------------------------------ catalog
  function loadCatalog() {
    fetch("/api/models/", { headers: { "Accept": "application/json" } })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) throw new Error(data.error || t("خطا در دریافت فهرست مدل‌ها"));
        state.catalog = data;
        populateModels();
        applyQueryParams();
        refreshUi();
      })
      .catch(function (err) {
        showAlert(t("بارگذاری فهرست مدل‌ها ناموفق بود:") + " " + err.message);
        if (els.modelHint) els.modelHint.textContent = t("ارتباط با سرور برقرار نشد.");
      });
  }

  function populateModels() {
    var data = state.catalog;
    var installed = data.models.filter(function (m) { return m.installed; });
    installed.sort(function (a, b) { return String(a.title).localeCompare(String(b.title), "fa"); });
    els.modelSelect.innerHTML = "";
    els.modelSelect.add(new Option(t("تشخیص خودکار (بر اساس زبان گفتار)"), "auto"));
    if (installed.length) {
      var group = document.createElement("optgroup");
      group.label = t("مدل‌های نصب‌شده");
      installed.forEach(function (m) {
        var opt = new Option(m.title, m.id);
        opt.dataset.langs = m.langs.join(",");
        group.appendChild(opt);
      });
      els.modelSelect.appendChild(group);
    }
    els.modelSelect.value = "auto";
    rebuildLanguages("auto");
  }

  function applyQueryParams() {
    try {
      var params = new URLSearchParams(window.location.search);
      var wantedModel = params.get("model");
      if (wantedModel) {
        var exists = Array.prototype.some.call(els.modelSelect.options, function (o) { return o.value === wantedModel; });
        if (exists) {
          els.modelSelect.value = wantedModel;
          rebuildLanguages(params.get("lang") || "auto");
        }
      }
    } catch (e) {}
  }

  function rebuildLanguages(prefer) {
    var data = state.catalog;
    if (!data) return;
    var prev = prefer || els.languageSelect.value || "auto";
    var modelId = els.modelSelect.value;
    var opts = [{ value: "auto", label: t("تشخیص خودکار") }];
    var seen = {};
    if (modelId === "auto") {
      (data.languages || []).forEach(function (l) {
        if (!seen[l.code]) { seen[l.code] = 1; opts.push({ value: l.code, label: l.label }); }
      });
    } else {
      var m = data.models.filter(function (x) { return x.id === modelId; })[0];
      if (m) {
        m.langs.forEach(function (code, i) {
          opts.push({ value: code, label: (m.language_labels && m.language_labels[i]) || code });
        });
      }
    }
    els.languageSelect.innerHTML = "";
    opts.forEach(function (o) {
      var opt = new Option(o.label, o.value);
      if (o.value === "auto" && !data.lid_available) {
        opt.disabled = true;
        opt.textContent = t("تشخیص خودکار (tinylid نصب نیست)");
      }
      els.languageSelect.appendChild(opt);
    });
    var canUsePrev = Array.prototype.some.call(els.languageSelect.options, function (o) {
      return o.value === prev && !o.disabled;
    });
    if (canUsePrev) {
      els.languageSelect.value = prev;
    } else {
      var first = null;
      for (var i = 0; i < els.languageSelect.options.length; i++) {
        if (els.languageSelect.options[i].value !== "auto" && !els.languageSelect.options[i].disabled) { first = els.languageSelect.options[i]; break; }
      }
      els.languageSelect.value = first ? first.value : "auto";
    }
  }

  function refreshUi() {
    var data = state.catalog;
    var installed = data ? data.models.filter(function (m) { return m.installed; }) : [];
    var canSubmit = !!state.file && installed.length > 0 && !state.submitting;
    var hint = "";
    if (!data) {
      hint = t("در حال بارگذاری فهرست مدل‌ها…");
    } else if (!installed.length) {
      hint = t("هیچ مدلی نصب نشده است؛ از صفحهٔ «تنظیمات» یک زبان (مثلاً فارسی) دانلود کنید.");
    } else if (els.modelSelect.value === "auto" && els.languageSelect.value === "auto") {
      hint = t("زبان و مدل مناسب به‌صورت خودکار از روی گفتار تشخیص داده می‌شود.");
    } else if (els.modelSelect.value === "auto") {
      hint = t("مدل مناسب برای زبان انتخاب‌شده به‌صورت خودکار انتخاب می‌شود.");
    }
    if (els.modelHint) els.modelHint.textContent = hint;
    els.submitBtn.disabled = !canSubmit;
    if (els.recordBtn) els.recordBtn.disabled = state.submitting;
  }

  // ------------------------------------------------------------------ file input
  function setFile(file) {
    if (!file) return;
    if (!file.size) { showAlert(t("فایل انتخاب‌شده خالی است.")); return; }
    state.file = file;
    els.fileName.textContent = file.name || "audio";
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
      if (ev.target === els.fileClear || (ev.target.closest && ev.target.closest("#file-clear"))) return;
      if (ev.target === els.fileInput) return;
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

  // ------------------------------------------------------------------ recording
  function pickMime() {
    var candidates = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4", "audio/mpeg"];
    if (typeof MediaRecorder === "undefined" || !MediaRecorder.isTypeSupported) return "";
    for (var i = 0; i < candidates.length; i++) {
      if (MediaRecorder.isTypeSupported(candidates[i])) return candidates[i];
    }
    return "";
  }
  function extFromMime(mime) {
    if (/webm/i.test(mime)) return "webm";
    if (/ogg/i.test(mime)) return "ogg";
    if (/mp4|m4a|aac/i.test(mime)) return "m4a";
    if (/mpeg|mp3/i.test(mime)) return "mp3";
    if (/wav/i.test(mime)) return "wav";
    return "webm";
  }
  function stopStream() {
    if (state.stream) {
      state.stream.getTracks().forEach(function (t) { try { t.stop(); } catch (e) {} });
      state.stream = null;
    }
  }
  function updateRecTimer() {
    if (!state.recording) return;
    els.recTimer.textContent = formatClock((Date.now() - state.recStart) / 1000);
  }
  function setRecordingUi(on) {
    state.recording = on;
    els.recordBtn.classList.toggle("recording", on);
    els.recordBtn.setAttribute("aria-pressed", on ? "true" : "false");
    els.recordLabel.textContent = on ? t("توقف و رونویسی") : t("شروع ضبط صدا");
    els.recTimer.classList.toggle("hidden", !on);
    els.recStatus.textContent = on ? t("در حال ضبط… برای پایان دوباره کلیک کنید") : t("میکروفون: آمادهٔ ضبط");
    if (state.timerId) { clearInterval(state.timerId); state.timerId = null; }
    if (on) {
      state.recStart = Date.now();
      els.recTimer.textContent = formatClock(0);
      state.timerId = setInterval(updateRecTimer, 250);
    }
  }

  function startRecording() {
    if (state.submitting) return;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showAlert(t("مرورگر شما از ضبط صدا پشتیبانی نمی‌کند (یا صفحه از HTTPS/localhost باز نشده است). فایل صوتی را آپلود کنید."));
      return;
    }
    if (typeof MediaRecorder === "undefined") {
      showAlert(t("مرورگر شما از ضبط صدا (MediaRecorder) پشتیبانی نمی‌کند. فایل صوتی را آپلود کنید."));
      return;
    }
    navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true }
    }).then(function (stream) {
      state.stream = stream;
      state.chunks = [];
      var mime = pickMime();
      var rec;
      try {
        rec = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
      } catch (err) {
        stopStream();
        showAlert(t("شروع ضبط ناموفق بود:") + " " + err.message);
        return;
      }
      state.mediaRecorder = rec;
      rec.ondataavailable = function (e) {
        if (e.data && e.data.size > 0) state.chunks.push(e.data);
      };
      rec.onerror = function (e) {
        showAlert(t("خطا در ضبط صدا:") + " " + (e && e.error && e.error.message ? e.error.message : t("نامشخص")));
      };
      rec.onstop = function () {
        var type = rec.mimeType || mime || "audio/webm";
        var blob = new Blob(state.chunks, { type: type });
        state.chunks = [];
        stopStream();
        setRecordingUi(false);
        if (!blob.size) {
          showAlert(t("ضبط خالی بود؛ دوباره تلاش کنید."));
          return;
        }
        var now = new Date();
        var stamp = now.getFullYear() + String(now.getMonth() + 1).padStart(2, "0") + String(now.getDate()).padStart(2, "0") +
          "-" + String(now.getHours()).padStart(2, "0") + String(now.getMinutes()).padStart(2, "0") + String(now.getSeconds()).padStart(2, "0");
        var file = new File([blob], "recording-" + stamp + "." + extFromMime(type), { type: type });
        setFile(file);
        submitTranscription();
      };
      rec.start(250);
      setRecordingUi(true);
      hideAlert();
    }).catch(function (err) {
      var msg = t("دسترسی به میکروفون داده نشد.");
      if (err && err.name === "NotFoundError") msg = t("میکروفونی روی این دستگاه پیدا نشد.");
      else if (err && err.name === "NotAllowedError") msg = t("اجازهٔ دسترسی به میکروفون داده نشد؛ از تنظیمات مرورگر اجازه دهید.");
      else if (err && err.message) msg += " (" + err.message + ")";
      showAlert(msg);
    });
  }

  function stopRecording() {
    if (state.mediaRecorder && state.mediaRecorder.state !== "inactive") {
      try { state.mediaRecorder.stop(); } catch (e) { setRecordingUi(false); stopStream(); }
    }
  }

  // ------------------------------------------------------------------ submit
  function submitTranscription() {
    if (state.submitting || !state.file) return;
    hideAlert();
    state.submitting = true;
    refreshUi();
    els.resultCard.classList.add("hidden");
    els.statusCard.classList.remove("hidden");
    els.statusTitle.textContent = t("در حال رونویسی…");
    state.submitStart = Date.now();
    els.statusElapsed.textContent = fa(0);
    if (state.statusTimer) clearInterval(state.statusTimer);
    state.statusTimer = setInterval(function () {
      els.statusElapsed.textContent = fa(Math.floor((Date.now() - state.submitStart) / 1000));
    }, 300);
    try { els.statusCard.scrollIntoView({ behavior: "smooth", block: "nearest" }); } catch (e) {}

    var fd = new FormData();
    fd.append("audio", state.file, state.file.name || "audio");
    fd.append("model", els.modelSelect.value);
    fd.append("language", els.languageSelect.value);
    fd.append("beam", els.beamSelect.value);
    if (els.ctxTitle.value.trim()) fd.append("context_title", els.ctxTitle.value.trim());
    if (els.ctxDesc.value.trim()) fd.append("context_description", els.ctxDesc.value.trim());
    if (els.ctxCaption.value.trim()) fd.append("context_caption", els.ctxCaption.value.trim());

    fetch("/api/transcribe/", {
      method: "POST",
      headers: { "X-CSRFToken": csrfToken, "Accept": "application/json" },
      body: fd
    }).then(function (resp) {
      return resp.json().catch(function () {
        return { ok: false, error: t("پاسخ نامعتبر از سرور (کد {code})", { code: resp.status }) };
      }).then(function (data) { return { resp: resp, data: data }; });
    }).then(function (res) {
      if (!res.resp.ok || !res.data.ok) {
        showAlert(res.data.error || t("خطا در رونویسی (کد {code})", { code: res.resp.status }));
        return;
      }
      renderResult(res.data);
    }).catch(function (err) {
      showAlert(t("ارتباط با سرور برقرار نشد:") + " " + err.message);
    }).finally(function () {
      if (state.statusTimer) { clearInterval(state.statusTimer); state.statusTimer = null; }
      els.statusCard.classList.add("hidden");
      state.submitting = false;
      refreshUi();
    });
  }

  // ------------------------------------------------------------------ results
  function makeChip(text, cls) {
    var span = document.createElement("span");
    span.className = "chip" + (cls ? " " + cls : "");
    span.textContent = text;
    return span;
  }

  function renderResult(data) {
    state.lastResult = data;
    els.resultText.textContent = data.text || t("(متنی تشخیص داده نشد)");
    els.resultText.setAttribute("dir", data.rtl ? "rtl" : "ltr");

    els.resultMeta.innerHTML = "";
    els.resultMeta.appendChild(makeChip(data.model_title || data.model_id));
    els.resultMeta.appendChild(makeChip(t("زبان:") + " " + (data.language_label || data.language)));
    if (data.detected_language) {
      var pct = data.language_probability != null ? " (" + fa(Math.round(data.language_probability * 100)) + (I18N.lang === "fa" ? "٪" : "%") + ")" : "";
      els.resultMeta.appendChild(makeChip(t("تشخیص خودکار زبان") + pct));
    }
    els.resultMeta.appendChild(makeChip(t("مدت صدا:") + " " + fa(Number(data.duration || 0).toFixed(1)) + " " + t("ثانیه")));
    els.resultMeta.appendChild(makeChip(t("زمان پردازش:") + " " + fa(Number(data.processing_time || 0).toFixed(2)) + " " + t("ثانیه")));
    if (data.speed) els.resultMeta.appendChild(makeChip(t("سرعت:") + " " + fa(Number(data.speed).toFixed(1)) + "×", "ok"));

    if (data.audio_url) {
      els.resultAudio.src = data.audio_url;
      els.resultAudio.classList.remove("hidden");
    } else {
      els.resultAudio.removeAttribute("src");
      els.resultAudio.classList.add("hidden");
    }

    els.txtLink.href = data.txt_url || "#";
    els.srtLink.href = data.srt_url || "#";
    els.detailLink.href = data.detail_url || "#";
    var words = data.words || [];
    els.srtLink.classList.toggle("hidden", words.length === 0);

    els.resultWords.innerHTML = "";
    els.resultWords.setAttribute("dir", data.rtl ? "rtl" : "ltr");
    words.forEach(function (w) {
      var span = document.createElement("span");
      span.className = "word";
      var t = document.createElement("span");
      t.className = "word-text";
      t.textContent = (w.text || "").replace(/\n/g, "↵");
      var tm = document.createElement("span");
      tm.className = "word-time";
      tm.textContent = formatTime(w.start) + (w.end != null ? "–" + formatTime(w.end) : "");
      span.appendChild(t);
      span.appendChild(tm);
      els.resultWords.appendChild(span);
    });
    els.wordsCount.textContent = fa(words.length);

    els.resultCard.classList.remove("hidden");
    try { els.resultCard.scrollIntoView({ behavior: "smooth", block: "start" }); } catch (e) {}

    prependRecent(data);
  }

  function prependRecent(data) {
    if (!els.recentList) return;
    var empty = document.getElementById("recent-empty");
    if (empty) empty.remove();
    var a = document.createElement("a");
    a.className = "recent-item";
    a.href = data.detail_url || "#";
    var ic = document.createElement("span");
    ic.className = "recent-ic";
    ic.setAttribute("aria-hidden", "true");
    ic.textContent = "📝";
    var body = document.createElement("span");
    body.className = "recent-body";
    var strong = document.createElement("strong");
    strong.className = "recent-text";
    var text = (data.text || t("(بدون متن)")).replace(/\s+/g, " ").trim();
    strong.textContent = text.length > 90 ? text.slice(0, 89) + "…" : text;
    var small = document.createElement("small");
    small.textContent = (data.language_label || data.language) + " · " + fa(Number(data.duration || 0).toFixed(1)) + " " + t("ثانیه") + " · " + t("الان");
    body.appendChild(strong);
    body.appendChild(small);
    a.appendChild(ic);
    a.appendChild(body);
    els.recentList.insertBefore(a, els.recentList.firstChild);
    while (els.recentList.children.length > 6) {
      els.recentList.removeChild(els.recentList.lastChild);
    }
  }

  function copyResult() {
    if (!state.lastResult || !state.lastResult.text) return;
    var text = state.lastResult.text;
    var done = function () {
      var old = els.copyBtn.textContent;
      els.copyBtn.textContent = t("کپی شد ✓");
      setTimeout(function () { els.copyBtn.textContent = old; }, 1500);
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

  // ------------------------------------------------------------------ init
  function init() {
    if (!els.dropzone) return; // not on the index page
    bindFileEvents();
    els.modelSelect.addEventListener("change", function () { rebuildLanguages("auto"); refreshUi(); });
    els.languageSelect.addEventListener("change", refreshUi);
    els.submitBtn.addEventListener("click", submitTranscription);
    els.recordBtn.addEventListener("click", function () {
      if (state.recording) stopRecording(); else startRecording();
    });
    els.copyBtn.addEventListener("click", copyResult);
    loadCatalog();
    refreshUi();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
