"""Local Persian OCR powered by the vendored Khatkhan engine (ONNX Runtime on CPU).

Khatkhan turns a photo or scan of printed Persian into text with honest doubt marks:
lines it is unsure of start with "? " and unsure words/numbers are wrapped in «⟦ ⟧».
Everything runs locally; nothing is uploaded anywhere.
"""
from __future__ import annotations

import logging
import os
import re
import shutil
import tempfile
import threading
import time
from collections import OrderedDict
from pathlib import Path

from django.conf import settings

from asr.i18n import tr

log = logging.getLogger(__name__)

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
PDF_EXTS = {".pdf"}
ALLOWED_EXTS = IMAGE_EXTS | PDF_EXTS

REQUIRED_MODEL_FILES = [
    "rec.onnx",
    "rec.dict.txt",
    "det/inference.onnx",
    "det/inference.yml",
    "lexicon.txt.gz",
    "words.tsv.gz",
    "numbers.onnx",
]
NASTALIQ_MODEL_FILES = ["nastaliq.onnx", "nastaliq/rec.onnx", "nastaliq/rec.dict.txt", "nastaliq/rec.json"]
DOCX_FONT_FILES = ["fonts/NotoNaskhArabic[wght].ttf", "fonts/Vazirmatn[wght].ttf"]

_FA_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_SEP_TRANS = str.maketrans({"،": ",", "؛": ",", "–": "-", "—": "-", "−": "-", "ـ": "-", " ": "", "\t": "", "\u200c": ""})

_lock = threading.RLock()
_readers: "OrderedDict[tuple[str, bool, int], object]" = OrderedDict()
_release_name: str | None = None


class OcrError(RuntimeError):
    """A user-facing OCR failure with a Persian message."""


# ---------------------------------------------------------------------------
# Model / package status
# ---------------------------------------------------------------------------
def model_dir() -> Path:
    return Path(settings.KHATKHAN_MODELS_DIR)


def _khatkhan_version() -> str | None:
    try:
        import khatkhan  # noqa: PLC0415

        return getattr(khatkhan, "__version__", None)
    except Exception:  # noqa: BLE001
        return None


def _release() -> dict:
    global _release_name
    try:
        from khatkhan import models as kh_models  # noqa: PLC0415

        if _release_name is None:
            _release_name = str(kh_models.RELEASE.get("name") or "khatkhan-k8")
        return {"name": _release_name, "url": kh_models.RELEASE.get("url", "")}
    except Exception:  # noqa: BLE001
        return {"name": _release_name or "khatkhan-k8", "url": ""}


def missing_model_files() -> list[str]:
    base = model_dir()
    missing = []
    for rel in REQUIRED_MODEL_FILES:
        if not (base / rel).is_file() or (base / rel).stat().st_size == 0:
            missing.append(rel)
    return missing


def nastaliq_available() -> bool:
    base = model_dir()
    return all((base / rel).is_file() and (base / rel).stat().st_size > 0 for rel in NASTALIQ_MODEL_FILES)


def docx_available() -> bool:
    base = model_dir()
    return all((base / rel).is_file() for rel in DOCX_FONT_FILES)


def package_available() -> bool:
    try:
        import khatkhan.reader  # noqa: F401, PLC0415
        import onnxruntime  # noqa: F401, PLC0415
        import cv2  # noqa: F401, PLC0415

        return True
    except Exception:  # noqa: BLE001
        return False


def model_info() -> dict:
    missing = missing_model_files()
    pkg = package_available()
    rel = _release()
    try:
        from khatkhan import models as kh_models  # noqa: PLC0415

        release = kh_models.RELEASE
        files = release.get("files", {})
        size_mb = round(sum(int(f.get("size", 0)) for f in files.values()) / 1048576, 1)
    except Exception:  # noqa: BLE001
        size_mb = None
    return {
        "available": pkg and not missing,
        "package_available": pkg,
        "missing": missing,
        "models_dir": str(model_dir()),
        "models_exists": model_dir().is_dir(),
        "nastaliq_available": nastaliq_available(),
        "docx_available": docx_available() and pkg,
        "release_name": rel["name"],
        "release_url": rel["url"],
        "version": _khatkhan_version(),
        "size_mb": size_mb,
        "max_pages": int(settings.KHATKHAN_MAX_PAGES),
        "max_upload_mb": int(settings.KHATKHAN_MAX_UPLOAD_BYTES // (1024 * 1024)),
        "threads": int(settings.KHATKHAN_THREADS),
    }


def install_hint() -> str:
    return tr(
        "مدل خط‌خوان نصب نیست. برای نصب آن دستور زیر را اجرا کنید:\n"
        ".venv/bin/python tinyasr_project/manage.py fetch_khatkhan"
    )


# ---------------------------------------------------------------------------
# Page range helper
# ---------------------------------------------------------------------------
def normalize_pages_spec(spec: str) -> str:
    return re.sub(r"\s+", "", (spec or "").translate(_FA_DIGITS).translate(_SEP_TRANS))


def parse_pages(spec: str, total: int) -> list[int]:
    """Return zero-based page indices for a user page spec such as «1-3,5» (empty = all pages)."""
    spec = normalize_pages_spec(spec)
    if not spec:
        which = list(range(total))
    else:
        from khatkhan.convert import page_numbers  # noqa: PLC0415

        try:
            which = page_numbers(spec, total)
        except Exception as exc:  # noqa: BLE001
            raise OcrError(tr("محدودهٔ صفحات نامعتبر است؛ نمونهٔ درست: 1-3,5")) from exc
        if not which:
            raise OcrError(tr("هیچ صفحه‌ای در محدودهٔ انتخاب‌شده نیست (این فایل {total} صفحه دارد).", total=total))
    limit = int(settings.KHATKHAN_MAX_PAGES)
    if len(which) > limit:
        raise OcrError(
            tr(
                "تعداد صفحات انتخاب‌شده ({count}) بیشتر از حد مجاز هر بار پردازش ({limit} صفحه) است؛ "
                "محدودهٔ صفحات را مشخص کنید (مثلاً 1-{limit}).",
                count=len(which),
                limit=limit,
            )
        )
    return which


def detect_kind(filename: str) -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    if ext in PDF_EXTS:
        return "pdf"
    if ext in IMAGE_EXTS:
        return "image"
    raise OcrError(
        tr("فرمت فایل پشتیبانی نمی‌شود. تصویر (PNG، JPG، WEBP، BMP، TIFF) یا PDF بفرستید.")
    )


# ---------------------------------------------------------------------------
# Reader cache
# ---------------------------------------------------------------------------
def get_reader(nastaliq: bool = False):
    """Load (or reuse) the Khatkhan reader. Caller must hold ``_lock``."""
    info = model_info()
    if not info["package_available"]:
        raise OcrError(tr("بستهٔ خط‌خوان (khatkhan) در محیط پایتون نصب نیست. scripts/setup.sh را اجرا کنید."))
    if info["missing"]:
        raise OcrError(install_hint())
    if nastaliq and not info["nastaliq_available"]:
        raise OcrError(tr("مدل خواندن نستعلیق نصب نیست. دستور fetch_khatkhan را دوباره اجرا کنید."))

    key = (str(model_dir()), bool(nastaliq), int(settings.KHATKHAN_THREADS))
    reader = _readers.get(key)
    if reader is not None:
        _readers.move_to_end(key)
        return reader

    from khatkhan.reader import Reader  # noqa: PLC0415

    kwargs = {"threads": int(settings.KHATKHAN_THREADS)}
    if nastaliq:
        kwargs["nastaliq_model"] = str(model_dir() / "nastaliq")
    t0 = time.monotonic()
    reader = Reader(str(model_dir()), **kwargs)
    log.debug("loaded Khatkhan reader (nastaliq=%s) in %.2fs", nastaliq, time.monotonic() - t0)
    _readers[key] = reader
    keep = max(1, int(settings.KHATKHAN_MODEL_CACHE_SIZE))
    while len(_readers) > keep:
        _readers.popitem(last=False)
    return reader


def clear_cache() -> None:
    with _lock:
        _readers.clear()


# ---------------------------------------------------------------------------
# OCR
# ---------------------------------------------------------------------------
def _open_scan(path: str | os.PathLike):
    from khatkhan.pdf import Scan  # noqa: PLC0415

    try:
        return Scan([str(path)])
    except Exception as exc:  # noqa: BLE001
        raise OcrError(tr("فایل PDF یا تصویر باز نشد: {exc}", exc=exc)) from exc


def _line_record(line, as_printed: bool) -> dict:
    """Convert a Khatkhan ``Line`` into a JSON-friendly record for the UI and API."""
    from dataclasses import replace  # noqa: PLC0415
    from khatkhan.__main__ import marked, proposed as proposed_text  # noqa: PLC0415

    if as_printed:
        full = marked(replace(line, edition=""))
        prop = proposed_text(line).strip() if line.proposed else ""
    else:
        full = marked(line)
        prop = ""
    uncertain = full.startswith("? ")
    body = full[2:] if uncertain else full
    return {
        "text": body,                                   # marked with ⟦ ⟧ around unsure spans
        "plain": body.replace("⟦", "").replace("⟧", ""),
        "sure": not uncertain,
        "conf": round(float(line.conf), 4),
        "nastaliq": bool(line.nastaliq),
        "proposed": prop,
        "box": [round(float(v), 1) for v in (line.box or ())],
    }


def _build_page_text(lines: list[dict]) -> str:
    parts = []
    for line in lines:
        prefix = "" if line.get("sure", True) else "? "
        text = prefix + (line.get("text") or "")
        if line.get("proposed"):
            text += "\n  " + line["proposed"]
        parts.append(text)
    return "\n".join(parts)


def read_document(
    path: str | os.PathLike,
    kind: str = "image",
    *,
    nastaliq: bool = False,
    as_printed: bool = False,
    pages_spec: str = "",
) -> dict:
    """Read an image or PDF with Khatkhan and return text, pages and stats."""
    info = model_info()
    if not info["available"]:
        raise OcrError(install_hint() if info["package_available"] else
                       tr("بستهٔ خط‌خوان (khatkhan) نصب نیست. scripts/setup.sh را اجرا کنید."))

    spec = normalize_pages_spec(pages_spec)
    started = time.monotonic()
    with _lock:
        scan = _open_scan(path)
        total = len(scan)
        if total <= 0:
            raise OcrError(tr("فایل هیچ صفحه‌ای ندارد."))
        which = parse_pages(spec, total)
        reader = get_reader(nastaliq)

        pages: list[dict] = []
        for idx in which:
            try:
                img, _width = scan.image(idx)
            except OcrError:
                raise
            except Exception as exc:  # noqa: BLE001
                raise OcrError(tr("صفحهٔ {n} باز نشد: {exc}", n=idx + 1, exc=exc)) from exc
            try:
                raw_lines = reader.read_page(img)
            except Exception as exc:  # noqa: BLE001
                raise OcrError(tr("خطا در خواندن صفحهٔ {n}: {exc}", n=idx + 1, exc=exc)) from exc
            records = [_line_record(line, as_printed) for line in raw_lines]
            pages.append(
                {
                    "page": idx + 1,
                    "width": int(img.shape[1]),
                    "height": int(img.shape[0]),
                    "line_count": len(records),
                    "unsure_lines": sum(1 for r in records if not r["sure"]),
                    "lines": records,
                    "text": _build_page_text(records),
                }
            )

    text = "\n\n".join(p["text"] for p in pages)
    return {
        "text": text,
        "pages": pages,
        "page_count": total,
        "processed_pages": len(pages),
        "processing_time": round(time.monotonic() - started, 3),
        "pages_spec": spec,
    }


# ---------------------------------------------------------------------------
# DOCX export (scan -> editable Word document, laid out like Khatkhan convert)
# ---------------------------------------------------------------------------
def _work_root() -> Path:
    root = Path(getattr(settings, "KHATKHAN_DATA_DIR", Path(settings.MEDIA_ROOT).parent / "khatkhan")) / "work"
    root.mkdir(parents=True, exist_ok=True)
    return root


def build_docx(
    source_path: str | os.PathLike,
    out_path: str | os.PathLike,
    *,
    nastaliq: bool = False,
    pages_spec: str = "",
    title: str = "",
) -> Path:
    """Lay out the scanned pages and write an editable Word file (right-to-left)."""
    info = model_info()
    if not info["available"]:
        raise OcrError(install_hint() if info["package_available"] else
                       tr("بستهٔ خط‌خوان (khatkhan) نصب نیست. scripts/setup.sh را اجرا کنید."))
    if not info["docx_available"]:
        raise OcrError(tr("ساخت خروجی Word به فونت‌های همراه مدل نیاز دارد؛ دستور fetch_khatkhan را اجرا کنید."))
    if nastaliq and not info["nastaliq_available"]:
        raise OcrError(tr("مدل خواندن نستعلیق نصب نیست."))

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    spec = normalize_pages_spec(pages_spec)

    with _lock:
        try:
            from khatkhan.convert import build, faces, read_pages  # noqa: PLC0415
            from khatkhan.reader import Reader  # noqa: PLC0415
        except Exception as exc:  # noqa: BLE001
            raise OcrError(tr("ابزار خروجی Word در دسترس نیست: {exc}", exc=exc)) from exc

        scan = _open_scan(source_path)
        which = parse_pages(spec, len(scan))
        work = Path(tempfile.mkdtemp(prefix="docx_", dir=str(_work_root())))
        try:
            md = model_dir()
            reg, bold, family = faces(None, md)
            reader = Reader(
                str(md),
                tables=True,
                threads=int(settings.KHATKHAN_THREADS),
                nastaliq_model=str(md / "nastaliq") if nastaliq else None,
            )
            read_pages(reader, scan, which, work, log=lambda *a, **k: None)
            build(
                out_path,
                work,
                which,
                reg,
                bold,
                family,
                scan,
                searchable=False,
                mark=True,
                title=title,
            )
            return out_path
        except OcrError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise OcrError(tr("ساخت خروجی Word ناموفق بود: {exc}", exc=exc)) from exc
        finally:
            shutil.rmtree(work, ignore_errors=True)
