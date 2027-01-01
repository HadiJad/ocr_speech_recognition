import json
from ctypes import c_void_p, cast, create_string_buffer

from django.conf import settings
from django.core.management.base import BaseCommand

from asr import catalog
from asr.engine import ERR_BUF_SIZE, VAD_FILENAME, NativeLibrary


class Command(BaseCommand):
    help = "Probe installed .tzf models with the native library and write asr/catalog.json with exact language codes."

    def handle(self, *args, **options):
        models_dir = settings.TINYASR_MODELS_DIR
        native = NativeLibrary(settings.TINYASR_LIB)
        lib = native.lib
        vad = models_dir / VAD_FILENAME
        existing = {m["id"]: m for m in catalog.MODELS}
        out = []
        missing = []
        for meta in catalog.MODELS:
            mid = meta["id"]
            tzf = models_dir / f"{mid}.tzf"
            size_mb = meta.get("size_mb")
            entry = {"id": mid, "langs": list(meta.get("langs", [])), "size_mb": size_mb}
            if tzf.is_file() and vad.is_file():
                err = create_string_buffer(ERR_BUF_SIZE)
                h = lib.tinyasr_load_file(str(tzf).encode(), str(vad).encode(), cast(err, c_void_p), ERR_BUF_SIZE)
                if h:
                    try:
                        n = int(lib.tinyasr_lang_count(h))
                        langs = [lib.tinyasr_lang(h, i).decode() for i in range(n)]
                        entry["langs"] = langs
                    finally:
                        lib.tinyasr_free(h)
                else:
                    self.stderr.write(f"! {mid}: load failed: {err.value.decode(errors='replace')}")
            else:
                missing.append(mid)
            # Prefer the compressed download size (*.tzf.gz) when it is available.
            gz_candidates = [
                models_dir.parent / "upstream" / "models" / f"{mid}.tzf.gz",
                models_dir / f"{mid}.tzf.gz",
            ]
            gz = next((p for p in gz_candidates if p.is_file()), None)
            if gz is not None:
                entry["size_mb"] = round(gz.stat().st_size / 1048576, 1)
            elif tzf.is_file() and size_mb is None:
                entry["size_mb"] = round(tzf.stat().st_size / 1048576, 1)
            out.append(entry)
        payload = {"models": out}
        catalog.CATALOG_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Wrote {catalog.CATALOG_JSON}"))
        for e in out:
            self.stdout.write(f"  {e['id']:<22} {', '.join(e['langs'])}")
        if missing:
            self.stdout.write(self.style.WARNING("Not installed (kept previous langs): " + ", ".join(missing)))
