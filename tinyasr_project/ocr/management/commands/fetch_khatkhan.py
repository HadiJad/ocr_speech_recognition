import os
import urllib.error
import urllib.request
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ocr import engine


class Command(BaseCommand):
    help = (
        "Download and unpack the Khatkhan Persian OCR model (khatkhan-k8.zip) into models/khatkhan. "
        "Use --from FILE.zip for offline install."
    )

    def add_arguments(self, parser):
        parser.add_argument("--from", dest="zip_file", default=None, help="Local khatkhan-k8.zip to unpack.")
        parser.add_argument("--url", default=None, help="Override the release zip download URL.")
        parser.add_argument("--force", action="store_true", help="Re-unpack even if the model is already installed.")

    def handle(self, *args, **options):
        dest = Path(settings.KHATKHAN_MODELS_DIR)
        if not options["force"] and not engine.missing_model_files():
            self.stdout.write(self.style.SUCCESS(f"Khatkhan model is already installed in {dest}"))
            return

        try:
            from khatkhan import models as kh_models
        except Exception as exc:  # noqa: BLE001
            raise CommandError(
                "The khatkhan Python package is not installed. Run: uv pip install \"./khatkhan[convert]\""
            ) from exc

        zip_path: Path | None = None
        if options["zip_file"]:
            zip_path = Path(options["zip_file"]).expanduser()
            if not zip_path.is_file():
                raise CommandError(f"Zip file not found: {zip_path}")
        else:
            cached = Path(settings.ROOT_DIR) / "models" / "khatkhan-k8.zip"
            if cached.is_file():
                zip_path = cached
                self.stdout.write(f"Using cached release zip: {zip_path}")
            else:
                url = options["url"] or getattr(
                    settings,
                    "KHATKHAN_RELEASE_URL",
                    "https://github.com/RezaRoustaei/khatkhan/releases/download/v1.0.0/khatkhan-k8.zip",
                )
                cached.parent.mkdir(parents=True, exist_ok=True)
                part = cached.with_name(cached.name + ".part")
                self.stdout.write(f"Downloading {url} ...")
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "tinyasr-django/1.0"})
                    with urllib.request.urlopen(req, timeout=120) as resp, open(part, "wb") as fh:
                        total = int(resp.headers.get("Content-Length") or 0)
                        done = 0
                        while True:
                            chunk = resp.read(1 << 20)
                            if not chunk:
                                break
                            fh.write(chunk)
                            done += len(chunk)
                            if total:
                                pct = done * 100.0 / total
                                self.stdout.write(
                                    f"\r  {pct:5.1f}% ({done / 1048576:.1f}/{total / 1048576:.1f} MiB)",
                                    ending="",
                                )
                            else:
                                self.stdout.write(f"\r  {done / 1048576:.1f} MiB", ending="")
                    self.stdout.write("")
                except (urllib.error.URLError, OSError, TimeoutError) as exc:
                    part.unlink(missing_ok=True)
                    raise CommandError(f"Download failed: {exc}") from exc
                os.replace(part, cached)
                zip_path = cached

        dest.mkdir(parents=True, exist_ok=True)
        self.stdout.write(f"Unpacking {zip_path.name} -> {dest} ...")
        try:
            kh_models.unpack(zip_path, dest)
        except SystemExit as exc:
            raise CommandError(str(exc)) from exc
        except Exception as exc:  # noqa: BLE001
            raise CommandError(f"Could not unpack the release: {exc}") from exc

        missing = engine.missing_model_files()
        if missing:
            raise CommandError("Unpack finished but files are still missing: " + ", ".join(missing))
        self.stdout.write(self.style.SUCCESS(f"Khatkhan model installed in {dest}"))
        if not engine.nastaliq_available():
            self.stdout.write(self.style.WARNING("Nastaliq model files are missing."))
        if not engine.docx_available():
            self.stdout.write(self.style.WARNING("Font files for DOCX export are missing."))
