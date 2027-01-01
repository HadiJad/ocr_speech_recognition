from django.contrib import admin

from .models import OcrDocument


@admin.register(OcrDocument)
class OcrDocumentAdmin(admin.ModelAdmin):
    list_display = ("id", "original_name", "kind", "status", "page_count", "nastaliq", "as_printed", "created_at")
    list_filter = ("status", "kind", "nastaliq", "as_printed")
    search_fields = ("text", "original_name", "error")
    readonly_fields = ("created_at", "processing_time", "pages")
    fieldsets = (
        ("فایل و تنظیمات", {"fields": ("file", "original_name", "kind", "nastaliq", "as_printed", "pages_spec")}),
        ("نتیجه", {"fields": ("status", "text", "pages", "page_count", "processing_time", "error")}),
        ("خروجی Word", {"fields": ("docx_file",)}),
        ("زمان", {"fields": ("created_at",)}),
    )
