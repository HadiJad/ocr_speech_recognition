"""Downloading and preparing tinyasr model files.

Models are published as gzip-compressed files (``*.tzf.gz`` etc.).  The native library
reads uncompressed ``.tzf``/``.onnx``/``.tpar``/``.bin`` files from
``settings.TINYASR_MODELS_DIR``.  This module can:

* decompress already downloaded ``*.gz`` files (``prepare_from_dir``),
* download missing files from ``settings.TINYASR_MODEL_BASE_URL`` with progress,
  optionally in a background thread (used by the models page).
"""
from __future__ import annotations

import gzip
import logging
import os
import shutil
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from django.conf import settings

from . import catalog

log = logging.getLogger(__name__)

USER_AGENT = "tinyasr-django/1.0 (+local)"

# model id -> {"status": "downloading|done|error", "progress": 0..1, "error": str, "bytes": int, "total": int}
_download_lock = threading.Lock()
_downloads: dict[str, dict] = {}
_download_threads: dict[str, threading.Thread] = {}


def models_dir() -> Path:
    return Path(settings.TINYASR_MODELS_DIR)


def decompress_file(src: str | os.PathLike, dest_dir: str | os.PathLike) -> Path:
    """Decompress a single ``*.gz`` file into ``dest_dir`` (atomic rename)."""
    src = Path(src)
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    if not src.name.endswith(".gz"):
        raise ValueError(f"not a .gz file: {src}")
    final = dest_dir / src.name[:-3]
    tmp = final.with_name(final.name + ".tmp")
    with gzip.open(src, "rb") as fin, open(tmp, "wb") as fout:
        shutil.copyfileobj(fin, fout, length=1024 * 1024)
    os.replace(tmp, final)
    return final


def prepare_from_dir(src_dir: str | os.PathLike, dest_dir: str | os.PathLike | None = None) -> list[Path]:
    """Decompress every ``*.gz`` in ``src_dir`` into ``dest_dir`` (skipping unchanged files)."""
    src_dir = Path(src_dir)
    dest_dir = Path(dest_dir) if dest_dir else models_dir()
    written: list[Path] = []
    if not src_dir.is_dir():
        return written
    for gz in sorted(src_dir.glob("*.gz")):
        final = dest_dir / gz.name[:-3]
        if final.is_file() and final.stat().st_size > 0 and final.stat().st_mtime >= gz.stat().st_mtime:
            continue
        written.append(decompress_file(gz, dest_dir))
    return written


def _remote_for(file_id: str) -> tuple[str, str]:
    """Return (remote filename, final local filename) for a model or auxiliary id."""
    if file_id in catalog.AUX_BY_ID:
        aux = catalog.AUX_BY_ID[file_id]
        return aux["remote"], aux["filename"]
    if file_id in catalog.MODELS_BY_ID:
        return f"{file_id}.tzf.gz", f"{file_id}.tzf"
    raise KeyError(file_id)


def is_file_installed(file_id: str) -> bool:
    try:
        _, final = _remote_for(file_id)
    except KeyError:
        return False
    p = models_dir() / final
    return p.is_file() and p.stat().st_size > 0


def _download_url(url: str, part: Path, progress_cb=None) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp, open(part, "wb") as out:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = resp.read(256 * 1024)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            if progress_cb is not None:
                progress_cb(done, total)
    if total and done != total:
        raise IOError(f"دانلود ناقص بود ({done} از {total} بایت)")


def download_file(file_id: str, progress_cb=None, base_url: str | None = None) -> Path:
    """Synchronously download + decompress one model/aux file. Returns the final path."""
    remote, final = _remote_for(file_id)
    base = (base_url or settings.TINYASR_MODEL_BASE_URL).rstrip("/")
    url = f"{base}/{urllib.parse.quote(remote)}"
    dest = models_dir()
    dest.mkdir(parents=True, exist_ok=True)
    part = dest / (remote + ".part")
    log.info("downloading %s -> %s", url, part)
    try:
        _download_url(url, part, progress_cb)
        final_tmp = dest / (final + ".tmp")
        with gzip.open(part, "rb") as fin, open(final_tmp, "wb") as fout:
            shutil.copyfileobj(fin, fout, length=1024 * 1024)
        os.replace(final_tmp, dest / final)
    finally:
        try:
            part.unlink()
        except FileNotFoundError:
            pass
    log.info("installed %s", dest / final)
    return dest / final


def download_state(file_id: str) -> dict:
    with _download_lock:
        st = _downloads.get(file_id)
        if st is None:
            return {
                "id": file_id,
                "status": "done" if is_file_installed(file_id) else "missing",
                "progress": 1.0 if is_file_installed(file_id) else 0.0,
            }
        return dict(st)


def start_background_download(file_id: str) -> dict:
    """Start downloading ``file_id`` in a daemon thread (idempotent)."""
    if file_id not in catalog.DOWNLOADABLE_IDS:
        raise KeyError(file_id)
    with _download_lock:
        st = _downloads.get(file_id)
        th = _download_threads.get(file_id)
        if st and st.get("status") == "downloading" and th and th.is_alive():
            return dict(st)
        state = {"id": file_id, "status": "downloading", "progress": 0.0, "bytes": 0, "total": 0, "error": ""}
        _downloads[file_id] = state

    def _worker() -> None:
        def cb(done: int, total: int) -> None:
            with _download_lock:
                cur = _downloads.get(file_id)
                if cur is not None:
                    cur["bytes"] = done
                    cur["total"] = total
                    cur["progress"] = (done / total) if total else 0.0
        try:
            download_file(file_id, progress_cb=cb)
        except Exception as exc:  # noqa: BLE001
            log.exception("download of %s failed", file_id)
            with _download_lock:
                _downloads[file_id] = {
                    "id": file_id,
                    "status": "error",
                    "progress": 0.0,
                    "bytes": 0,
                    "total": 0,
                    "error": str(exc),
                }
        else:
            with _download_lock:
                _downloads[file_id] = {
                    "id": file_id,
                    "status": "done",
                    "progress": 1.0,
                    "bytes": 0,
                    "total": 0,
                    "error": "",
                }

    th = threading.Thread(target=_worker, name=f"tinyasr-download-{file_id}", daemon=True)
    with _download_lock:
        _download_threads[file_id] = th
    th.start()
    return dict(state)
