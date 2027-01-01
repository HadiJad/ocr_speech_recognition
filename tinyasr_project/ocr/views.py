import logging
import shutil
import tempfile
import threading
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.paginator import Paginator
from django.http import FileResponse, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from asr.i18n import tr

from . import engine as ocr_engine
from .models import OcrDocument

log = logging.getLogger(__name__)

_docx_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _err(message: str, status: int = 400, **extra) -> JsonResponse:
    payload = {"ok": False, "error": message}
    payload.update(extra)
    return JsonResponse(payload, status=status)


def _truthy(value) -> bool:
    return str(value or "").strip().lower() in ("1", "true", "on", "yes")


def _response_for(doc: OcrDocument) -> dict:
    payload = {"ok": True}
    payload.update(doc.as_dict())
    payload.update(
        {
            "detail_url": reverse("ocr:detail", args=[doc.pk]),
            "txt_url": reverse("ocr:api_txt", args=[doc.pk]),
            "docx_url": reverse("ocr:api_docx", args=[doc.pk]),
            "file_url": doc.file.url if doc.file else "",
            "can_docx": doc.status == OcrDocument.STATUS_DONE and ocr_engine.docx_available(),
        }
    )
    return payload


def _text_response(content: str, content_type: str, filename: str, status: int = 200) -> HttpResponse:
    resp = HttpResponse(content, content_type=content_type, status=status)
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


# ---------------------------------------------------------------------------
# Page views
# ---------------------------------------------------------------------------
@ensure_csrf_cookie
def index(request):
    info = ocr_engine.model_info()
    recent = OcrDocument.objects.all()[:6]
    ctx = {
        "recent": recent,
        "ocr": info,
        "install_hint": "" if info["available"] else ocr_engine.install_hint(),
        "active_nav": "ocr",
    }
    return render(request, "ocr/index.html", ctx)


def history(request):
    qs = OcrDocument.objects.all()
    paginator = Paginator(qs, 20)
    page = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "ocr/history.html",
        {
            "documents": page.object_list,
            "page_obj": page,
            "active_nav": "ocr",
            "ocr": ocr_engine.model_info(),
        },
    )


def detail(request, pk: int):
    doc = get_object_or_404(OcrDocument, pk=pk)
    ctx = {
        "d": doc,
        "docx_available": ocr_engine.docx_available(),
        "active_nav": "ocr",
    }
    if request.GET.get("format") == "json":
        return JsonResponse(_response_for(doc))
    return render(request, "ocr/detail.html", ctx)


@require_POST
def delete_document(request, pk: int):
    doc = get_object_or_404(OcrDocument, pk=pk)
    doc.delete_files()
    doc.delete()
    if (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in request.headers.get("Accept", "")
    ):
        return JsonResponse({"ok": True})
    return redirect("ocr:history")


# ---------------------------------------------------------------------------
# JSON API
# ---------------------------------------------------------------------------
@require_GET
def api_health(request):
    info = ocr_engine.model_info()
    payload = {"ok": info["available"]}
    payload.update(info)
    return JsonResponse(payload, status=200 if info["available"] else 503)


@require_POST
def api_ocr(request):
    upload = request.FILES.get("file") or request.FILES.get("image") or request.FILES.get("page")
    if upload is None:
        return _err(tr("فایلی برای تشخیص متن ارسال نشده است."), 400)
    if upload.size <= 0:
        return _err(tr("فایل ارسال‌شده خالی است."), 400)
    if upload.size > settings.KHATKHAN_MAX_UPLOAD_BYTES:
        limit_mb = settings.KHATKHAN_MAX_UPLOAD_BYTES // (1024 * 1024)
        return _err(tr("حجم فایل بیشتر از حد مجاز ({limit_mb} مگابایت) است.", limit_mb=limit_mb), 413)

    try:
        kind = ocr_engine.detect_kind(upload.name)
    except ocr_engine.OcrError as exc:
        return _err(str(exc), 400)

    nastaliq = _truthy(request.POST.get("nastaliq"))
    as_printed = _truthy(request.POST.get("as_printed"))
    pages_spec = (request.POST.get("pages") or "").strip()[:120]

    info = ocr_engine.model_info()
    if not info["available"]:
        msg = (
            ocr_engine.install_hint()
            if info["package_available"]
            else tr("بستهٔ خط‌خوان (khatkhan) نصب نیست. scripts/setup.sh را اجرا کنید.")
        )
        return _err(msg, 503)
    if nastaliq and not info["nastaliq_available"]:
        return _err(tr("مدل خواندن نستعلیق نصب نیست. دستور fetch_khatkhan را دوباره اجرا کنید."), 409)

    doc = OcrDocument.objects.create(
        file=upload,
        original_name=(upload.name or "scan")[:255],
        kind=kind,
        nastaliq=nastaliq,
        as_printed=as_printed,
        pages_spec=pages_spec,
        status=OcrDocument.STATUS_PROCESSING,
    )

    try:
        result = ocr_engine.read_document(
            doc.file.path,
            kind,
            nastaliq=nastaliq,
            as_printed=as_printed,
            pages_spec=pages_spec,
        )
        doc.text = result["text"]
        doc.pages = result["pages"]
        doc.page_count = result["page_count"]
        doc.processing_time = result["processing_time"]
        doc.pages_spec = result.get("pages_spec") or pages_spec
        doc.status = OcrDocument.STATUS_DONE
        doc.error = ""
        doc.save()
    except ocr_engine.OcrError as exc:
        doc.status = OcrDocument.STATUS_ERROR
        doc.error = str(exc)
        doc.save(update_fields=["status", "error"])
        return _err(str(exc), 422, id=doc.pk)
    except Exception as exc:  # noqa: BLE001
        log.exception("OCR document #%s failed unexpectedly", doc.pk)
        doc.status = OcrDocument.STATUS_ERROR
        doc.error = f"خطای داخلی: {exc}"
        doc.save(update_fields=["status", "error"])
        return _err(tr("خطای داخلی در تشخیص متن رخ داد. جزئیات در لاگ سرور ثبت شد."), 500, id=doc.pk)

    return JsonResponse(_response_for(doc))


@require_http_methods(["GET", "DELETE"])
def api_document(request, pk: int):
    doc = get_object_or_404(OcrDocument, pk=pk)
    if request.method == "DELETE":
        doc.delete_files()
        doc.delete()
        return JsonResponse({"ok": True})
    return JsonResponse(_response_for(doc))


@require_GET
def api_txt(request, pk: int):
    doc = get_object_or_404(OcrDocument, pk=pk)
    if doc.status != OcrDocument.STATUS_DONE:
        return _err(tr("این سند هنوز با موفقیت پردازش نشده است."), 409, id=doc.pk)
    return _text_response(doc.text, "text/plain; charset=utf-8", f"khatkhan-{doc.pk}.txt")


@require_GET
def api_docx(request, pk: int):
    doc = get_object_or_404(OcrDocument, pk=pk)
    if doc.status != OcrDocument.STATUS_DONE:
        return HttpResponse(
            tr("این سند هنوز با موفقیت پردازش نشده است."),
            content_type="text/plain; charset=utf-8",
            status=409,
        )
    if not ocr_engine.docx_available():
        return HttpResponse(
            tr("ساخت خروجی Word در دسترس نیست (فونت‌های همراه مدل نصب نیستند)."),
            content_type="text/plain; charset=utf-8",
            status=503,
        )

    try:
        if not doc.is_docx_ready:
            with _docx_lock:
                doc.refresh_from_db()
                if not doc.is_docx_ready:
                    work = Path(tempfile.mkdtemp(prefix="out_", dir=str(ocr_engine._work_root())))
                    out = work / f"khatkhan-{doc.pk}.docx"
                    try:
                        ocr_engine.build_docx(
                            doc.file.path,
                            out,
                            nastaliq=doc.nastaliq,
                            pages_spec=doc.pages_spec,
                            title=Path(doc.original_name or "scan").stem,
                        )
                        data = out.read_bytes()
                    finally:
                        shutil.rmtree(work, ignore_errors=True)
                    doc.docx_file.save(f"khatkhan-{doc.pk}.docx", ContentFile(data), save=True)
        return FileResponse(
            open(doc.docx_file.path, "rb"),
            as_attachment=True,
            filename=f"khatkhan-{doc.pk}.docx",
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    except ocr_engine.OcrError as exc:
        return HttpResponse(str(exc), content_type="text/plain; charset=utf-8", status=422)
    except Exception as exc:  # noqa: BLE001
        log.exception("DOCX export for OCR document #%s failed", doc.pk)
        return HttpResponse(
            tr("ساخت خروجی Word ناموفق بود: {exc}", exc=exc),
            content_type="text/plain; charset=utf-8",
            status=500,
        )
