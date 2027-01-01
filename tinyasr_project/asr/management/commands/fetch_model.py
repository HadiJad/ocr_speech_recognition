from django.core.management.base import BaseCommand, CommandError

from asr import catalog, model_store


class Command(BaseCommand):
    help = (
        "Download and install tinyasr models/auxiliary files. "
        "Examples: manage.py fetch_model fa en-fa silero_vad tinylid tinypar | manage.py fetch_model --all"
    )

    def add_arguments(self, parser):
        parser.add_argument("ids", nargs="*", help="Model or auxiliary ids to download (e.g. fa, en-fa, silero_vad).")
        parser.add_argument("--all", action="store_true", help="Download every official model and auxiliary file.")
        parser.add_argument("--base-url", default=None, help="Override TINYASR_MODEL_BASE_URL.")

    def handle(self, *args, **options):
        ids = list(options["ids"])
        if options["all"]:
            ids = [m["id"] for m in catalog.MODELS] + [a["id"] for a in catalog.AUX_FILES]
        if not ids:
            raise CommandError("No ids given. Pass model ids or --all.")

        unknown = [i for i in ids if i not in catalog.DOWNLOADABLE_IDS]
        if unknown:
            raise CommandError(
                "Unknown id(s): " + ", ".join(unknown) + "\nAvailable: " + ", ".join(sorted(catalog.DOWNLOADABLE_IDS))
            )

        # VAD is required by every recognizer; fetch it implicitly when a recognizer is requested.
        if any(i in catalog.MODELS_BY_ID for i in ids) and "silero_vad" not in ids:
            ids.insert(0, "silero_vad")

        for file_id in ids:
            if model_store.is_file_installed(file_id):
                self.stdout.write(f"= {file_id}: already installed")
                continue
            self.stdout.write(f"Downloading {file_id} ...")

            def progress(done: int, total: int, _id=file_id) -> None:
                if total:
                    pct = done * 100.0 / total
                    self.stdout.write(f"\r  {_id}: {pct:5.1f}% ({done / 1048576:.1f}/{total / 1048576:.1f} MiB)", ending="")
                else:
                    self.stdout.write(f"\r  {_id}: {done / 1048576:.1f} MiB", ending="")

            try:
                path = model_store.download_file(file_id, progress_cb=progress, base_url=options["base_url"])
            except Exception as exc:  # noqa: BLE001
                self.stdout.write("")
                raise CommandError(f"Download of {file_id} failed: {exc}") from exc
            self.stdout.write("")
            self.stdout.write(self.style.SUCCESS(f"  + {path} ({path.stat().st_size / 1048576:.1f} MiB)"))
