from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from asr import model_store


class Command(BaseCommand):
    help = "Decompress downloaded *.gz model files (tzf / onnx / tpar / bin) into the models directory."

    def add_arguments(self, parser):
        parser.add_argument(
            "dirs",
            nargs="*",
            help="Directories containing *.gz files (default: <project>/models and <root>/upstream/models).",
        )

    def handle(self, *args, **options):
        dest = Path(settings.TINYASR_MODELS_DIR)
        dest.mkdir(parents=True, exist_ok=True)
        root = Path(settings.ROOT_DIR)
        dirs = [Path(d) for d in options["dirs"]] or [root / "models", root / "upstream" / "models"]
        found_any = False
        for src in dirs:
            if not src.is_dir():
                continue
            files = list(src.glob("*.gz"))
            if not files:
                continue
            found_any = True
            self.stdout.write(f"Preparing from {src} -> {dest}")
            for path in model_store.prepare_from_dir(src, dest):
                self.stdout.write(self.style.SUCCESS(f"  + {path.name} ({path.stat().st_size / 1048576:.1f} MiB)"))
        if not found_any:
            self.stdout.write(self.style.WARNING("No *.gz files found in: " + ", ".join(str(d) for d in dirs)))
        else:
            self.stdout.write(self.style.SUCCESS(f"Models directory ready: {dest}"))
