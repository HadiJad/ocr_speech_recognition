import os
import uuid

from django.db import models
from django.utils import timezone

from .engine import build_srt


def audio_upload_to(instance, filename: str) -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    if not ext or len(ext) > 10 or not ext[1:].isalnum():
        ext = ".bin"
    now = timezone.now()
    return f"uploads/{now:%Y/%m/%d}/{uuid.uuid4().hex[:12]}{ext}"


class Transcription(models.Model):
    STATUS_PROCESSING = "processing"
    STATUS_DONE = "done"
    STATUS_ERROR = "error"
    STATUS_CHOICES = [
        (STATUS_PROCESSING, "در حال پردازش"),
        (STATUS_DONE, "انجام شد"),
        (STATUS_ERROR, "خطا"),
    ]

    audio = models.FileField(upload_to=audio_upload_to, max_length=400)
    original_name = models.CharField(max_length=255, blank=True)
    model_id = models.CharField(max_length=64, default="auto")
    language = models.CharField(max_length=32, default="auto")
    detected_language = models.CharField(max_length=32, blank=True)
    language_probability = models.FloatField(null=True, blank=True)
    beam = models.PositiveSmallIntegerField(default=4)
    text = models.TextField(blank=True)
    words = models.JSONField(default=list, blank=True)
    duration = models.FloatField(default=0.0)
    processing_time = models.FloatField(default=0.0)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_PROCESSING)
    error = models.TextField(blank=True)
    context_title = models.CharField(max_length=255, blank=True)
    context_description = models.TextField(blank=True)
    context_caption = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        snippet = (self.text or self.original_name or "—").replace("\n", " ")
        return f"#{self.pk} {snippet[:60]}"

    @property
    def speed(self) -> float | None:
        if not self.processing_time or not self.duration:
            return None
        return round(self.duration / self.processing_time, 1)

    @property
    def word_count(self) -> int:
        return len(self.words or [])

    def srt_text(self) -> str:
        return build_srt(self.words or [])

    def as_dict(self) -> dict:
        return {
            "id": self.pk,
            "original_name": self.original_name,
            "model_id": self.model_id,
            "language": self.language,
            "detected_language": self.detected_language,
            "language_probability": self.language_probability,
            "beam": self.beam,
            "text": self.text,
            "words": self.words,
            "duration": self.duration,
            "processing_time": self.processing_time,
            "speed": self.speed,
            "status": self.status,
            "error": self.error,
            "created_at": self.created_at.isoformat(),
        }
