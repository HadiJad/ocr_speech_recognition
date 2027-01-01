from django.contrib import admin

from .models import Transcription


@admin.register(Transcription)
class TranscriptionAdmin(admin.ModelAdmin):
    list_display = ("id", "original_name", "model_id", "language", "status", "duration", "processing_time", "created_at")
    list_filter = ("status", "language", "model_id")
    search_fields = ("text", "original_name", "error")
    readonly_fields = ("created_at", "processing_time", "words", "language_probability")
    fieldsets = (
        ("فایل و تنظیمات", {"fields": ("audio", "original_name", "model_id", "language", "detected_language", "language_probability", "beam")}),
        ("نتیجه", {"fields": ("status", "text", "words", "duration", "processing_time", "error")}),
        ("متن راهنما", {"fields": ("context_title", "context_description", "context_caption")}),
        ("زمان", {"fields": ("created_at",)}),
    )
