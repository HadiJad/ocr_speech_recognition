"""ctypes bindings and a small runtime around the native ``tinyasr`` shared library.

The Rust library (upstream/) is built as ``libtinyasr.so`` exposing the C API from
``include/tinyasr.h`` (speech recognition) and ``include/tinylid.h`` (spoken language
identification).  This module wraps that API for Django:

* :class:`Engine` loads recognizer models lazily and caches them in a small LRU
  (each loaded model keeps roughly 120 MiB of packed weights in RAM),
* audio is decoded with ffmpeg to 16 kHz mono float32 and streamed to the native
  file transcriber in one-second chunks (constant ~2-3 MiB audio RAM),
* ``tinylid`` (with Silero VAD) can pick the spoken language automatically.
"""
from __future__ import annotations

import ctypes
import gzip
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave
from array import array

from .i18n import tr
from collections import OrderedDict
from contextlib import contextmanager
from ctypes import (
    POINTER,
    byref,
    c_char,
    c_char_p,
    c_float,
    c_int,
    c_int32,
    c_int64,
    c_size_t,
    c_uint32,
    c_void_p,
    cast,
    create_string_buffer,
)
from pathlib import Path

from django.conf import settings

log = logging.getLogger(__name__)

SAMPLE_RATE = 16000
CHUNK_SAMPLES = SAMPLE_RATE  # feed the recognizer in 1 second chunks
ERR_BUF_SIZE = 512
VAD_FILENAME = "silero_vad.onnx"
PARA_FILENAME = "tinypar.tpar"
LID_FILENAME = "tinylid.bin"
LID_MAX_SECONDS = 60


class TinyAsrError(RuntimeError):
    """A user-presentable error raised while loading models or transcribing."""


class ModelNotInstalledError(TinyAsrError):
    pass


# ---------------------------------------------------------------------------
# Native library
# ---------------------------------------------------------------------------
class NativeLibrary:
    """Thin ctypes wrapper around libtinyasr.so."""

    def __init__(self, path: str | os.PathLike):
        self.path = str(path)
        if not os.path.isfile(self.path):
            raise TinyAsrError(
                tr(
                    "کتابخانه بومی tinyasr پیدا نشد: {path}. ابتدا scripts/build_lib.sh را اجرا کنید.",
                    path=self.path,
                )
            )
        try:
            lib = ctypes.CDLL(self.path)
        except OSError as exc:
            raise TinyAsrError(tr("بارگذاری کتابخانه tinyasr ناموفق بود: {exc}", exc=exc)) from exc
        self.lib = lib
        self._declare()

    def _declare(self) -> None:
        lib = self.lib
        # --- tinyasr.h -----------------------------------------------------
        lib.tinyasr_version.restype = c_uint32
        lib.tinyasr_version.argtypes = []

        lib.tinyasr_load_file.restype = c_void_p
        lib.tinyasr_load_file.argtypes = [c_char_p, c_char_p, c_void_p, c_size_t]

        lib.tinyasr_set_para_file.restype = c_int
        lib.tinyasr_set_para_file.argtypes = [c_void_p, c_char_p, c_void_p, c_size_t]

        lib.tinyasr_free.restype = None
        lib.tinyasr_free.argtypes = [c_void_p]

        lib.tinyasr_set_threads.restype = None
        lib.tinyasr_set_threads.argtypes = [c_void_p, c_uint32]

        lib.tinyasr_chunk_ms.restype = c_uint32
        lib.tinyasr_chunk_ms.argtypes = [c_void_p]

        lib.tinyasr_lang_count.restype = c_uint32
        lib.tinyasr_lang_count.argtypes = [c_void_p]

        lib.tinyasr_lang.restype = c_char_p
        lib.tinyasr_lang.argtypes = [c_void_p, c_uint32]

        lib.tinyasr_file_new.restype = c_void_p
        lib.tinyasr_file_new.argtypes = [c_void_p, c_char_p, c_uint32, c_void_p, c_size_t]

        lib.tinyasr_file_set_context.restype = None
        lib.tinyasr_file_set_context.argtypes = [c_void_p, c_char_p, c_char_p, c_char_p, c_float]

        lib.tinyasr_file_push.restype = None
        lib.tinyasr_file_push.argtypes = [c_void_p, POINTER(c_float), c_size_t]

        lib.tinyasr_file_finish.restype = None
        lib.tinyasr_file_finish.argtypes = [c_void_p]

        lib.tinyasr_file_next.restype = c_char_p
        lib.tinyasr_file_next.argtypes = [c_void_p]

        lib.tinyasr_file_lang.restype = c_char_p
        lib.tinyasr_file_lang.argtypes = [c_void_p]

        lib.tinyasr_file_progress.restype = c_float
        lib.tinyasr_file_progress.argtypes = [c_void_p]

        lib.tinyasr_file_position.restype = c_float
        lib.tinyasr_file_position.argtypes = [c_void_p]

        lib.tinyasr_file_free.restype = None
        lib.tinyasr_file_free.argtypes = [c_void_p]

        # Live session API is also exposed for completeness (not used by the views yet).
        lib.tinyasr_session_new.restype = c_void_p
        lib.tinyasr_session_new.argtypes = [
            c_void_p, c_char_p, c_void_p, c_uint32, c_int, c_void_p, c_size_t,
        ]
        lib.tinyasr_session_push.restype = c_char_p
        lib.tinyasr_session_push.argtypes = [c_void_p, POINTER(c_float), c_size_t]
        lib.tinyasr_session_finish.restype = c_char_p
        lib.tinyasr_session_finish.argtypes = [c_void_p]
        lib.tinyasr_session_free.restype = None
        lib.tinyasr_session_free.argtypes = [c_void_p]

        # --- tinylid.h -----------------------------------------------------
        def _optional(name: str) -> bool:
            return hasattr(lib, name)

        if _optional("tinylid_load"):
            lib.tinylid_load.restype = c_void_p
            lib.tinylid_load.argtypes = [c_char_p, c_size_t]
            lib.tinylid_free.restype = None
            lib.tinylid_free.argtypes = [c_void_p]
            lib.tinylid_set_threads.restype = None
            lib.tinylid_set_threads.argtypes = [c_void_p, c_uint32]
            lib.tinylid_set_vad.restype = c_int32
            lib.tinylid_set_vad.argtypes = [c_void_p, c_char_p, c_size_t]
            lib.tinylid_detect.restype = c_int32
            lib.tinylid_detect.argtypes = [
                c_void_p, POINTER(c_float), c_size_t, c_char_p, c_void_p, c_size_t, POINTER(c_float),
            ]
            lib.tinylid_predict.restype = c_int32
            lib.tinylid_predict.argtypes = [
                c_void_p, POINTER(c_float), c_size_t, c_uint32, c_int32, POINTER(c_float),
            ]
            lib.tinylid_num_languages.restype = c_uint32
            lib.tinylid_num_languages.argtypes = [c_void_p]
            lib.tinylid_language.restype = c_char_p
            lib.tinylid_language.argtypes = [c_void_p, c_uint32]

    # -- helpers ------------------------------------------------------------
    @staticmethod
    def _f32(array_obj: array):
        """Return a ``POINTER(c_float)`` to an ``array('f')`` without copying."""
        return cast(array_obj.buffer_info()[0], POINTER(c_float))

    @property
    def version(self) -> int:
        return int(self.lib.tinyasr_version())


# ---------------------------------------------------------------------------
# Audio decoding
# ---------------------------------------------------------------------------
def find_ffmpeg() -> str | None:
    """Locate an ffmpeg binary: explicit setting, PATH, or imageio-ffmpeg."""
    configured = getattr(settings, "FFMPEG_BIN", "") or ""
    if configured:
        if os.path.isfile(configured) and os.access(configured, os.X_OK):
            return configured
        log.warning("FFMPEG_BIN=%r is not executable, falling back to auto-detection", configured)
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg  # type: ignore

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.isfile(exe):
            return exe
    except Exception:  # pragma: no cover - optional dependency
        pass
    return None


def _iter_ffmpeg_chunks(path: Path, chunk_samples: int):
    ffmpeg = find_ffmpeg()
    assert ffmpeg is not None
    cmd = [
        ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
        "-i", str(path), "-vn", "-map", "0:a:0",
        "-f", "f32le", "-acodec", "pcm_f32le", "-ac", "1", "-ar", str(SAMPLE_RATE), "-",
    ]
    chunk_bytes = chunk_samples * 4
    errfile = tempfile.TemporaryFile()
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errfile)
        try:
            while True:
                raw = proc.stdout.read(chunk_bytes)
                if not raw:
                    break
                while len(raw) < chunk_bytes:
                    more = proc.stdout.read(chunk_bytes - len(raw))
                    if not more:
                        break
                    raw += more
                usable = len(raw) - (len(raw) % 4)
                if usable:
                    arr = array("f")
                    arr.frombytes(raw[:usable])
                    yield arr
                if len(raw) < chunk_bytes:
                    break
        finally:
            try:
                proc.stdout.close()
            except Exception:
                pass
            rc = proc.wait()
        if rc != 0:
            errfile.seek(0)
            msg = errfile.read().decode("utf-8", "replace").strip()
            raise TinyAsrError(
                tr("تبدیل فایل صوتی با ffmpeg ناموفق بود: {msg}", msg=msg or tr("کد خروج {rc}", rc=rc))
            )
    finally:
        errfile.close()


def _iter_wav_chunks(path: Path, chunk_samples: int):
    """Tiny pure-Python fallback for 16 kHz mono 16-bit WAV files (no ffmpeg)."""
    try:
        wf = wave.open(str(path), "rb")
    except Exception as exc:
        raise TinyAsrError(
            tr("خواندن این فایل بدون ffmpeg ممکن نیست؛ ffmpeg را نصب کنید یا imageio-ffmpeg را نگه دارید.")
        ) from exc
    with wf:
        if wf.getnchannels() != 1 or wf.getframerate() != SAMPLE_RATE or wf.getsampwidth() != 2:
            raise TinyAsrError(
                tr("ffmpeg در دسترس نیست؛ فقط WAV تک‌کاناله ۱۶ کیلوهرتز ۱۶ بیتی قابل خواندن است.")
            )
        while True:
            frames = wf.readframes(chunk_samples)
            if not frames:
                break
            samples = array("h")
            samples.frombytes(frames[: len(frames) - (len(frames) % 2)])
            if sys.byteorder != "little":
                samples.byteswap()
            arr = array("f", (s / 32768.0 for s in samples))
            yield arr


def iter_pcm_chunks(path: str | os.PathLike, chunk_samples: int = CHUNK_SAMPLES):
    """Yield 16 kHz mono float32 chunks (``array('f')``) of an audio file."""
    p = Path(path)
    if not p.is_file():
        raise TinyAsrError(tr("فایل صوتی پیدا نشد: {path}", path=p))
    if find_ffmpeg() is not None:
        yield from _iter_ffmpeg_chunks(p, chunk_samples)
    else:
        yield from _iter_wav_chunks(p, chunk_samples)


def probe_audio(path: str | os.PathLike) -> dict:
    """Return duration (seconds) and sample count by decoding the whole file."""
    total = 0
    for chunk in iter_pcm_chunks(path):
        total += len(chunk)
    return {"samples": total, "duration": total / SAMPLE_RATE}


# ---------------------------------------------------------------------------
# Engine (models + transcription + language identification)
# ---------------------------------------------------------------------------
class LoadedModel:
    def __init__(self, model_id: str, handle: int, langs: list[str], has_para: bool):
        self.id = model_id
        self.handle = handle
        self.langs = langs
        self.has_para = has_para
        self.refs = 0


class Engine:
    def __init__(
        self,
        lib_path: str | os.PathLike,
        models_dir: str | os.PathLike,
        threads: int = 4,
        cache_size: int = 2,
    ):
        self.native = NativeLibrary(lib_path)
        self.lib = self.native.lib
        self.models_dir = Path(models_dir)
        self.threads = max(1, int(threads or 1))
        self.cache_size = max(1, int(cache_size or 1))
        self._cache: "OrderedDict[str, LoadedModel]" = OrderedDict()
        self._cache_lock = threading.Lock()
        self._lid_lock = threading.RLock()
        self._lid_handle: int | None = None
        self._lid_tried = False

    # -- paths --------------------------------------------------------------
    def model_path(self, model_id: str) -> Path:
        return self.models_dir / f"{model_id}.tzf"

    def is_installed(self, model_id: str) -> bool:
        return self.model_path(model_id).is_file() and (self.models_dir / VAD_FILENAME).is_file()

    @property
    def vad_path(self) -> Path:
        return self.models_dir / VAD_FILENAME

    @property
    def para_path(self) -> Path:
        return self.models_dir / PARA_FILENAME

    @property
    def lid_path(self) -> Path:
        return self.models_dir / LID_FILENAME

    # -- model cache ----------------------------------------------------------
    def _load_model(self, model_id: str) -> LoadedModel:
        """Load (or return cached) model. Caller must hold ``_cache_lock``."""
        lib = self.lib
        asr_path = self.model_path(model_id)
        if not asr_path.is_file():
            raise ModelNotInstalledError(
                tr("مدل «{model_id}» نصب نشده است. از صفحه «مدل‌ها» آن را دانلود کنید.", model_id=model_id)
            )
        vad_path = self.vad_path
        if not vad_path.is_file():
            raise TinyAsrError(
                tr(
                    "فایل {vad} در پوشه مدل‌ها ({models_dir}) موجود نیست. از صفحه «مدل‌ها» فایل‌های پایه را دانلود کنید.",
                    vad=VAD_FILENAME,
                    models_dir=self.models_dir,
                )
            )
        err = create_string_buffer(ERR_BUF_SIZE)
        handle = lib.tinyasr_load_file(
            os.fsencode(str(asr_path)), os.fsencode(str(vad_path)), cast(err, c_void_p), ERR_BUF_SIZE
        )
        if not handle:
            raise TinyAsrError(
                tr("بارگذاری مدل «{model_id}» ناموفق بود: {err}", model_id=model_id, err=_decode_err(err))
            )
        try:
            lib.tinyasr_set_threads(handle, self.threads)
            has_para = False
            if self.para_path.is_file():
                perr = create_string_buffer(ERR_BUF_SIZE)
                ok = lib.tinyasr_set_para_file(
                    handle, os.fsencode(str(self.para_path)), cast(perr, c_void_p), ERR_BUF_SIZE
                )
                if ok:
                    has_para = True
                else:
                    log.warning("tinypar rejected (%s); continuing without paragraphing", _decode_err(perr))
            n = int(lib.tinyasr_lang_count(handle))
            langs = []
            for i in range(n):
                raw = lib.tinyasr_lang(handle, i)
                if raw:
                    langs.append(raw.decode("utf-8", "replace"))
        except Exception:
            lib.tinyasr_free(handle)
            raise
        return LoadedModel(model_id, handle, langs, has_para)

    def _evict_locked(self) -> None:
        while len(self._cache) > self.cache_size:
            victim_id = None
            for mid, lm in self._cache.items():
                if lm.refs == 0:
                    victim_id = mid
                    break
            if victim_id is None:
                break
            lm = self._cache.pop(victim_id)
            self.lib.tinyasr_free(lm.handle)

    @contextmanager
    def use_model(self, model_id: str):
        """Acquire a loaded model (ref-counted) for the duration of the block."""
        with self._cache_lock:
            lm = self._cache.get(model_id)
            if lm is not None:
                self._cache.move_to_end(model_id)
                lm.refs += 1
            else:
                lm = self._load_model(model_id)
                lm.refs = 1
                self._cache[model_id] = lm
                self._evict_locked()
        try:
            yield lm
        finally:
            with self._cache_lock:
                lm.refs = max(0, lm.refs - 1)

    def unload_all(self) -> None:
        with self._cache_lock:
            for lm in self._cache.values():
                self.lib.tinyasr_free(lm.handle)
            self._cache.clear()

    # -- language id ----------------------------------------------------------
    def _get_lid(self):
        """Load tinylid + Silero VAD once. Caller should hold ``_lid_lock``."""
        if self._lid_tried:
            return self._lid_handle
        self._lid_tried = True
        lib = self.lib
        if not hasattr(lib, "tinylid_load"):
            log.warning("tinylid symbols not found in the native library")
            return None
        if not self.lid_path.is_file() or not self.vad_path.is_file():
            log.info("tinylid.bin or silero_vad.onnx missing; automatic language detection disabled")
            return None
        data = self.lid_path.read_bytes()
        handle = lib.tinylid_load(data, len(data))
        if not handle:
            log.warning("tinylid_load failed (invalid tinylid.bin?)")
            return None
        vad = self.vad_path.read_bytes()
        if lib.tinylid_set_vad(handle, vad, len(vad)) != 0:
            log.warning("tinylid_set_vad failed")
            lib.tinylid_free(handle)
            return None
        lib.tinylid_set_threads(handle, self.threads)
        self._lid_handle = handle
        return handle

    def lid_available(self) -> bool:
        return self.lid_path.is_file() and self.vad_path.is_file() and hasattr(self.lib, "tinylid_detect")

    def detect_language(self, audio_path: str | os.PathLike, candidates: list[str]) -> tuple[str, float]:
        """Detect the spoken language among ``candidates`` (minylid/tinylid codes)."""
        candidates = [c for c in (candidates or []) if c]
        if not candidates:
            raise TinyAsrError(tr("هیچ زبان/مدل نصب‌شده‌ای برای تشخیص خودکار زبان وجود ندارد."))
        with self._lid_lock:
            lid = self._get_lid()
            if not lid:
                raise TinyAsrError(
                    tr("برای تشخیص خودکار زبان، فایل‌های tinylid.bin و silero_vad.onnx باید در پوشه مدل‌ها باشند.")
                )
            pcm = array("f")
            total = 0
            limit = SAMPLE_RATE * LID_MAX_SECONDS
            for chunk in iter_pcm_chunks(audio_path):
                pcm.extend(chunk)
                total += len(chunk)
                if total >= limit:
                    break
            if total == 0:
                raise TinyAsrError(tr("فایل صوتی خالی یا نامعتبر است."))
            out = create_string_buffer(32)
            prob = c_float(0.0)
            rc = self.lib.tinylid_detect(
                lid,
                NativeLibrary._f32(pcm),
                len(pcm),
                ",".join(candidates).encode("utf-8"),
                cast(out, c_void_p),
                32,
                byref(prob),
            )
        if rc != 1:
            if rc == 0:
                raise TinyAsrError(tr("در فایل صوتی گفتاری برای تشخیص زبان پیدا نشد (سکوت/موسیقی/نویز)."))
            raise TinyAsrError(tr("تشخیص خودکار زبان ناموفق بود."))
        return out.value.decode("utf-8", "replace"), float(prob.value)

    # -- transcription ----------------------------------------------------------
    def transcribe(
        self,
        audio_path: str | os.PathLike,
        model_id: str,
        language: str,
        beam: int = 4,
        context: dict | None = None,
        progress_cb=None,
    ) -> dict:
        """Transcribe an audio file with the full-context second pass.

        Returns a dict with ``text``, ``words``, ``duration``, ``processing_time``,
        ``language``, ``model`` and ``beam``.
        """
        started = time.monotonic()
        beam = max(1, min(int(beam or 4), 12))
        context = context or {}
        with self.use_model(model_id) as lm:
            lib = self.lib
            err = create_string_buffer(ERR_BUF_SIZE)
            fh = lib.tinyasr_file_new(
                lm.handle, language.encode("utf-8"), beam, cast(err, c_void_p), ERR_BUF_SIZE
            )
            if not fh:
                available = ", ".join(lm.langs) or "—"
                raise TinyAsrError(
                    tr(
                        "زبان «{language}» برای مدل «{model_id}» قابل استفاده نیست ({err}). زبان‌های این مدل: {available}",
                        language=language,
                        model_id=model_id,
                        err=_decode_err(err),
                        available=available,
                    )
                )
            words: list[dict] = []
            duration = 0.0
            try:
                title = (context.get("title") or "").strip()
                description = (context.get("description") or "").strip()
                caption = (context.get("caption") or "").strip()
                if title or description or caption:
                    lib.tinyasr_file_set_context(
                        fh,
                        title.encode("utf-8") or None,
                        description.encode("utf-8") or None,
                        caption.encode("utf-8") or None,
                        c_float(float(context.get("score") or 0.0)),
                    )

                def drain() -> None:
                    while True:
                        raw = lib.tinyasr_file_next(fh)
                        if not raw:
                            break
                        try:
                            piece = json.loads(raw.decode("utf-8"))
                        except Exception:
                            log.exception("could not parse tinyasr_file_next JSON: %r", raw[:200])
                            continue
                        if isinstance(piece, list):
                            words.extend(piece)

                max_samples = int(getattr(settings, "TINYASR_MAX_DURATION_SECONDS", 0) or 0) * SAMPLE_RATE
                for chunk in iter_pcm_chunks(audio_path):
                    n = len(chunk)
                    if max_samples and duration * SAMPLE_RATE + n > max_samples:
                        n = max(0, max_samples - int(duration * SAMPLE_RATE))
                        if n <= 0:
                            break
                        del chunk[n:]
                    if n == 0:
                        continue
                    duration += n / SAMPLE_RATE
                    lib.tinyasr_file_push(fh, NativeLibrary._f32(chunk), n)
                    drain()
                    if progress_cb is not None:
                        try:
                            progress_cb(duration, words)
                        except Exception:
                            log.exception("progress callback failed")
                if duration <= 0:
                    raise TinyAsrError(tr("فایل صوتی خالی یا نامعتبر است."))
                lib.tinyasr_file_finish(fh)
                drain()
                raw_lang = lib.tinyasr_file_lang(fh)
                effective_language = raw_lang.decode("utf-8", "replace") if raw_lang else language
            finally:
                lib.tinyasr_file_free(fh)

        elapsed = time.monotonic() - started
        text = words_to_text(words)
        return {
            "text": text,
            "words": words,
            "duration": round(duration, 2),
            "processing_time": round(elapsed, 3),
            "language": effective_language,
            "model": model_id,
            "beam": beam,
            "has_para": lm.has_para,
            "realtime_factor": round(duration / elapsed, 2) if elapsed > 0 else None,
        }


def _decode_err(buf) -> str:
    try:
        return buf.value.decode("utf-8", "replace").strip() or tr("خطای نامشخص")
    except Exception:
        return tr("خطای نامشخص")


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------
def words_to_text(words: list[dict]) -> str:
    """Join tinyasr words into text. ``join=True`` means no space before the word."""
    parts: list[str] = []
    for i, w in enumerate(words):
        t = str(w.get("text", ""))
        if i == 0 or w.get("join"):
            parts.append(t)
        else:
            parts.append(" " + t)
    return "".join(parts)


def _srt_time(seconds: float) -> str:
    if seconds is None or seconds < 0:
        seconds = 0.0
    ms_total = int(round(seconds * 1000))
    h, rem = divmod(ms_total, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_srt(words: list[dict], max_chars: int = 42, max_dur: float = 6.0, gap: float = 0.7) -> str:
    """Build an SRT subtitle file from tinyasr words."""
    if not words:
        return ""
    cues: list[tuple[float, float, str]] = []
    cur: list[dict] = []

    def flush() -> None:
        nonlocal cur
        if not cur:
            return
        text = words_to_text(cur).strip()
        if text:
            cues.append((float(cur[0].get("start", 0.0)), float(cur[-1].get("end", 0.0)), text))
        cur = []

    for w in words:
        text = str(w.get("text", ""))
        if "\n" in text:
            flush()
            cleaned = text.replace("\n", " ").strip()
            if cleaned:
                cur.append({**w, "text": cleaned})
            flush()
            continue
        if cur:
            prev = cur[-1]
            prev_end = float(prev.get("end", 0.0))
            start = float(w.get("start", 0.0))
            candidate = words_to_text(cur + [w]).strip()
            if start - prev_end > gap or (float(w.get("end", start)) - float(cur[0].get("start", 0.0))) > max_dur or len(candidate) > max_chars:
                flush()
        cur.append(w)
    flush()

    lines: list[str] = []
    for i, (start, end, text) in enumerate(cues, 1):
        if end <= start:
            end = start + 0.5
        lines.append(f"{i}\n{_srt_time(start)} --> {_srt_time(end)}\n{text}\n")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Singleton accessors
# ---------------------------------------------------------------------------
_engine_lock = threading.Lock()
_engine: Engine | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        with _engine_lock:
            if _engine is None:
                _engine = Engine(
                    lib_path=settings.TINYASR_LIB,
                    models_dir=settings.TINYASR_MODELS_DIR,
                    threads=settings.TINYASR_THREADS,
                    cache_size=settings.TINYASR_MODEL_CACHE_SIZE,
                )
    return _engine


def reset_engine() -> None:
    """Drop the cached engine (used by tests / after changing settings)."""
    global _engine
    with _engine_lock:
        if _engine is not None:
            try:
                _engine.unload_all()
            except Exception:
                pass
        _engine = None
