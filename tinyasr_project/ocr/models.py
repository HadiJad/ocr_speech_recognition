import os
import uuid

from django.db import models
from django.utils import timezone

from asr.i18n import tr


def ocr_upload_to(instance, filename: str) -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    if not ext or len(ext) > 10 or not ext[1:].isalnum():
        ext = ".bin"
    now = timezone.now()
    return f"ocr/{now:%Y/%m/%d}/{uuid.uuid4().hex[:12]}{ext}"


def ocr_docx_upload_to(instance, filename: str) -> str:
    return f"ocr_docx/{uuid.uuid4().hex[:12]}.docx"


class OcrDocument(models.Model):
    STATUS_PROCESSING = "processing"
    STATUS_DONE = "done"
    STATUS_ERROR = "error"
    STATUS_CHOICES = [
        (STATUS_PROCESSING, "در حال پردازش"),
        (STATUS_DONE, "انجام شد"),
        (STATUS_ERROR, "خطا"),
    ]

    KIND_IMAGE = "image"
    KIND_PDF = "pdf"
    KIND_CHOICES = [
        (KIND_IMAGE, "تصویر"),
        (KIND_PDF, "PDF"),
    ]

    file = models.FileField(upload_to=ocr_upload_to, max_length=400)
    docx_file = models.FileField(upload_to=ocr_docx_upload_to, max_length=400, blank=True)
    original_name = models.CharField(max_length=255, blank=True)
    kind = models.CharField(max_length=16, choices=KIND_CHOICES, default=KIND_IMAGE)
    nastaliq = models.BooleanField(default=False)
    as_printed = models.BooleanField(default=False)
    pages_spec = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_PROCESSING)
    page_count = models.PositiveIntegerField(default=0)
    text = models.TextField(blank=True)
    pages = models.JSONField(default=list, blank=True)
    processing_time = models.FloatField(default=0.0)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "سند خط‌خوان"
        verbose_name_plural = "اسناد خط‌خوان"

    def __str__(self) -> str:
        snippet = (self.text or self.original_name or "—").replace("\n", " ")
        return f"#{self.pk} {snippet[:60]}"

    @property
    def processed_pages(self) -> int:
        return len(self.pages or [])

    @property
    def lines_count(self) -> int:
        return sum(len(p.get("lines") or []) for p in (self.pages or []))

    @property
    def unsure_lines(self) -> int:
        return sum(self.unsure_line_count(p) for p in (self.pages or []))

    @property
    def unsure_words(self) -> int:
        """Number of words/numbers the reader flagged as unsure (⟦…⟧ spans)."""
        return sum(
            (line.get("text") or "").count("⟦")
            for p in (self.pages or [])
            for line in (p.get("lines") or [])
        )

    @staticmethod
    def unsure_line_count(page: dict) -> int:
        return sum(1 for line in (page.get("lines") or []) if not line.get("sure", True))

    @property
    def is_docx_ready(self) -> bool:
        return bool(self.docx_file) and self.docx_file.storage.exists(self.docx_file.name)

    def delete_files(self) -> None:
        for field in (self.file, self.docx_file):
            if field:
                try:
                    field.delete(save=False)
                except Exception:  # noqa: BLE001
                    pass

    def as_dict(self) -> dict:
        return {
            "id": self.pk,
            "original_name": self.original_name,
            "kind": self.kind,
            "kind_label": tr(self.get_kind_display()),
            "nastaliq": self.nastaliq,
            "as_printed": self.as_printed,
            "pages_spec": self.pages_spec,
            "status": self.status,
            "page_count": self.page_count,
            "processed_pages": self.processed_pages,
            "lines_count": self.lines_count,
            "unsure_lines": self.unsure_lines,
            "unsure_words": self.unsure_words,
            "text": self.text,
            "pages": self.pages,
            "processing_time": self.processing_time,
            "error": self.error,
            "created_at": self.created_at.isoformat(),
        }
