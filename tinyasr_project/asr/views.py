import json
import logging
import time

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core.paginator import Paginator
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.http import require_http_methods

from . import catalog, model_store
from .engine import TinyAsrError, get_engine
from .i18n import UI_LANGUAGE_CODES, tr
from .models import Transcription

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Page views
# ---------------------------------------------------------------------------
@ensure_csrf_cookie
def index(request):
    recent = Transcription.objects.exclude(status=Transcription.STATUS_ERROR)[:6]
    return render(request, "asr/index.html", {"recent": recent, "active_nav": "home"})


def history(request):
    qs = Transcription.objects.all()
    paginator = Paginator(qs, 20)
    page = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "asr/history.html",
        {"page_obj": page, "transcriptions": page.object_list, "active_nav": "history"},
    )


@ensure_csrf_cookie
def login_view(request):
    next_url = (request.POST.get("next") or request.GET.get("next") or "").strip()
    if request.user.is_authenticated:
        return redirect("asr:index")
    error = ""
    username = ""
    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        user = authenticate(request, username=username, password=password)
        if user is not None and user.is_active:
            login(request, user)
            if next_url and url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            ):
                return redirect(next_url)
            return redirect("asr:index")
        if user is not None:
            error = tr("حساب کاربری غیرفعال است. با ادمین تماس بگیرید.")
        else:
            error = tr("نام کاربری یا رمز عبور اشتباه است.")
    return render(
        request,
        "asr/login.html",
        {"error": error, "next": next_url, "username": username, "active_nav": "login"},
    )


@require_POST
def logout_view(request):
    logout(request)
    return redirect("asr:login")


@require_http_methods(["GET", "POST"])
def set_language(request):
    lang = (request.POST.get("language") or request.GET.get("language") or "").strip()
    if lang not in UI_LANGUAGE_CODES:
        lang = "fa"
    translation.activate(lang)
    next_url = (request.POST.get("next") or request.GET.get("next") or "").strip()
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        response = redirect(next_url)
    else:
        response = redirect("asr:index")
    response.set_cookie(
        settings.LANGUAGE_COOKIE_NAME,
        lang,
        max_age=365 * 24 * 60 * 60,
        samesite="Lax",
    )
    return response


def detail(request, pk: int):
    t = get_object_or_404(Transcription, pk=pk)
    ctx = {
        "t": t,
        "rtl": catalog.is_rtl(t.language),
        "language_label": catalog.language_label(t.language),
        "model_title": (
            catalog.model_title(catalog.MODELS_BY_ID[t.model_id])
            if t.model_id in catalog.MODELS_BY_ID
            else t.model_id
        ),
        "active_nav": "history",
    }
    if request.GET.get("format") == "json":
        return JsonResponse({"ok": True, "transcription": t.as_dict()})
    return render(request, "asr/detail.html", ctx)


@require_POST
def delete_transcription(request, pk: int):
    t = get_object_or_404(Transcription, pk=pk)
    try:
        if t.audio:
            t.audio.delete(save=False)
    except Exception:
        log.exception("could not delete audio file for #%s", pk)
    t.delete()
    if request.headers.get("X-Requested-With") == "XMLHttpRequest" or "application/json" in request.headers.get("Accept", ""):
        return JsonResponse({"ok": True})
    return redirect("asr:history")


@ensure_csrf_cookie
def models_page(request):
    engine = None
    engine_error = ""
    lib_version = None
    try:
        engine = get_engine()
        lib_version = engine.native.version
    except TinyAsrError as exc:
        engine_error = str(exc)
    models = catalog.serialize_models()
    aux = catalog.serialize_aux()
    for item in aux:
        item["state"] = model_store.download_state(item["id"])
    installed_count = sum(1 for m in models if m["installed"])
    ctx = {
        "models": models,
        "aux": aux,
        "engine_error": engine_error,
        "lib_version": lib_version,
        "installed_count": installed_count,
        "models_dir": str(settings.TINYASR_MODELS_DIR),
        "active_nav": "models",
    }
    return render(request, "asr/models.html", ctx)


@ensure_csrf_cookie
def settings_page(request):
    languages = catalog.speech_languages()
    models = catalog.serialize_models()
    aux = catalog.serialize_aux()
    for item in aux:
        item["state"] = model_store.download_state(item["id"])
    installed_langs = sum(1 for item in languages if item["installed"])
    installed_models = sum(1 for item in models if item["installed"])
    ctx = {
        "languages": languages,
        "installed_languages": installed_langs,
        "total_languages": len(languages),
        "models": models,
        "installed_models": installed_models,
        "aux": aux,
        "models_dir": str(settings.TINYASR_MODELS_DIR),
        "active_nav": "settings",
    }
    return render(request, "asr/settings.html", ctx)


# ---------------------------------------------------------------------------
# JSON API
# ---------------------------------------------------------------------------
def _err(message: str, status: int = 400, **extra) -> JsonResponse:
    payload = {"ok": False, "error": message}
    payload.update(extra)
    return JsonResponse(payload, status=status)


@require_GET
def api_models(request):
    try:
        engine = get_engine()
        lib_version = engine.native.version
        lib_error = ""
    except TinyAsrError as exc:
        lib_version = None
        lib_error = str(exc)
    models = catalog.serialize_models()
    aux = catalog.serialize_aux()
    installed_langs = [
        {"code": lang, "label": catalog.language_label(lang), "model": mid, "rtl": catalog.is_rtl(lang)}
        for lang, mid in catalog.installed_languages()
    ]
    return JsonResponse(
        {
            "ok": True,
            "models": models,
            "aux": aux,
            "languages": installed_langs,
            "lid_available": bool(aux and any(a["id"] == "tinylid" and a["installed"] for a in aux))
            and any(a["id"] == "silero_vad" and a["installed"] for a in aux),
            "para_available": any(a["id"] == "tinypar" and a["installed"] for a in aux),
            "lib_version": lib_version,
            "lib_error": lib_error,
            "threads": settings.TINYASR_THREADS,
        }
    )


@require_GET
def api_health(request):
    try:
        engine = get_engine()
        return JsonResponse(
            {
                "ok": True,
                "lib_version": engine.native.version,
                "threads": engine.threads,
                "models_dir": str(engine.models_dir),
                "installed_models": catalog.installed_model_ids(),
                "lid_available": engine.lid_available(),
            }
        )
    except TinyAsrError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=503)


def _coerce_beam(value) -> int:
    try:
        beam = int(str(value).strip())
    except (TypeError, ValueError):
        return 4
    return max(1, min(beam, 12))


def _pick_model_for_language(language: str, installed_pairs: list[tuple[str, str]]) -> str | None:
    needle = language.lower()
    # exact match first (e.g. "uz-Latn"), then base language match
    for code, mid in installed_pairs:
        if code.lower() == needle:
            return mid
    for code, mid in installed_pairs:
        if code.lower().split("-")[0] == needle.split("-")[0]:
            return mid
    return None


def _response_for(t: Transcription) -> dict:
    model = catalog.MODELS_BY_ID.get(t.model_id)
    return {
        "ok": True,
        "id": t.pk,
        "text": t.text,
        "words": t.words,
        "duration": t.duration,
        "processing_time": t.processing_time,
        "speed": t.speed,
        "model_id": t.model_id,
        "model_title": catalog.model_title(model) if model else t.model_id,
        "language": t.language,
        "language_label": catalog.language_label(t.language),
        "detected_language": t.detected_language or None,
        "language_probability": t.language_probability,
        "rtl": catalog.is_rtl(t.language),
        "beam": t.beam,
        "created_at": t.created_at.isoformat(),
        "detail_url": reverse("asr:detail", args=[t.pk]),
        "txt_url": reverse("asr:api_txt", args=[t.pk]),
        "srt_url": reverse("asr:api_srt", args=[t.pk]),
        "audio_url": t.audio.url if t.audio else "",
    }


@require_POST
def api_transcribe(request):
    upload = request.FILES.get("audio")
    if upload is None:
        return _err(tr("فایل صوتی ارسال نشده است."), 400)
    if upload.size <= 0:
        return _err(tr("فایل صوتی خالی است."), 400)
    if upload.size > settings.TINYASR_MAX_UPLOAD_BYTES:
        limit_mb = settings.TINYASR_MAX_UPLOAD_BYTES // (1024 * 1024)
        return _err(tr("حجم فایل بیشتر از حد مجاز ({limit_mb} مگابایت) است.", limit_mb=limit_mb), 413)

    model_id = (request.POST.get("model") or "auto").strip()
    language = (request.POST.get("language") or "auto").strip() or "auto"
    beam = _coerce_beam(request.POST.get("beam"))
    context = {
        "title": (request.POST.get("context_title") or "").strip()[:500],
        "description": (request.POST.get("context_description") or "").strip()[:2000],
        "caption": (request.POST.get("context_caption") or "").strip()[:2000],
        "score": 0.0,
    }
    try:
        context["score"] = float(request.POST.get("context_score") or 0.0)
    except ValueError:
        context["score"] = 0.0

    try:
        engine = get_engine()
    except TinyAsrError as exc:
        return _err(str(exc), 503)

    if model_id != "auto":
        if model_id not in catalog.MODELS_BY_ID:
            return _err(tr("مدل ناشناخته: {model_id}", model_id=model_id), 400)
        if not engine.is_installed(model_id):
            return _err(
                tr(
                    "مدل «{title}» نصب نشده است. آن را از صفحه «تنظیمات» یا «مدل‌ها» دانلود کنید.",
                    title=catalog.model_title(catalog.MODELS_BY_ID[model_id]),
                ),
                409,
            )

    t = Transcription.objects.create(
        audio=upload,
        original_name=(upload.name or "audio")[:255],
        model_id=model_id,
        language=language,
        beam=beam,
        status=Transcription.STATUS_PROCESSING,
        context_title=context["title"],
        context_description=context["description"],
        context_caption=context["caption"],
    )
    started = time.monotonic()

    try:
        audio_path = t.audio.path
        installed_pairs = catalog.installed_languages()

        if model_id == "auto" and not installed_pairs:
            raise TinyAsrError(tr("هیچ مدل زبانی نصب نشده است. ابتدا از صفحه «تنظیمات» یا «مدل‌ها» یک مدل دانلود کنید."))

        if language == "auto":
            if not engine.lid_available():
                raise TinyAsrError(
                    tr(
                        "برای تشخیص خودکار زبان باید فایل‌های tinylid.bin و silero_vad.onnx نصب باشند. "
                        "از صفحه «مدل‌ها» دانلود کنید یا زبان را دستی انتخاب کنید."
                    )
                )
            if model_id == "auto":
                candidates = [code for code, _ in installed_pairs]
            else:
                candidates = list(catalog.MODELS_BY_ID[model_id]["langs"])
            detected, prob = engine.detect_language(audio_path, candidates)
            t.detected_language = detected
            t.language_probability = round(float(prob), 4)
            language = detected
            if model_id == "auto":
                resolved = _pick_model_for_language(detected, installed_pairs)
                if not resolved:
                    raise TinyAsrError(
                        tr(
                            "زبان تشخیص‌داده‌شده («{lang}») در مدل‌های نصب‌شده نیست.",
                            lang=catalog.language_label(detected),
                        )
                    )
                model_id = resolved
        elif model_id == "auto":
            resolved = _pick_model_for_language(language, installed_pairs)
            if not resolved:
                raise TinyAsrError(
                    tr(
                        "هیچ مدل نصب‌شده‌ای زبان «{lang}» را پشتیبانی نمی‌کند.",
                        lang=catalog.language_label(language),
                    )
                )
            model_id = resolved

        t.model_id = model_id
        t.language = language
        t.save(update_fields=["model_id", "language", "detected_language", "language_probability"])

        result = engine.transcribe(
            audio_path,
            model_id=model_id,
            language=language,
            beam=beam,
            context=context,
        )
        t.text = result["text"]
        t.words = result["words"]
        t.duration = result["duration"]
        t.processing_time = result["processing_time"]
        t.language = result.get("language") or language
        t.status = Transcription.STATUS_DONE
        t.error = ""
        t.save()
    except TinyAsrError as exc:
        t.status = Transcription.STATUS_ERROR
        t.error = str(exc)
        t.processing_time = round(time.monotonic() - started, 3)
        t.save(update_fields=["status", "error", "processing_time"])
        return _err(str(exc), 422, id=t.pk)
    except Exception as exc:  # noqa: BLE001
        log.exception("transcription #%s failed unexpectedly", t.pk)
        t.status = Transcription.STATUS_ERROR
        t.error = f"خطای داخلی: {exc}"
        t.save(update_fields=["status", "error"])
        return _err(tr("خطای داخلی در رونویسی رخ داد. جزئیات در لاگ سرور ثبت شد."), 500, id=t.pk)

    payload = _response_for(t)
    payload["model_auto_selected"] = model_id
    return JsonResponse(payload)


@require_http_methods(["GET", "DELETE"])
def api_transcription(request, pk: int):
    t = get_object_or_404(Transcription, pk=pk)
    if request.method == "DELETE":
        try:
            if t.audio:
                t.audio.delete(save=False)
        except Exception:
            log.exception("could not delete audio file for #%s", pk)
        t.delete()
        return JsonResponse({"ok": True})
    return JsonResponse({"ok": True, "transcription": t.as_dict()})


def _text_response(t: Transcription, content: str, content_type: str, filename: str) -> HttpResponse:
    resp = HttpResponse(content, content_type=content_type)
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


@require_GET
def api_txt(request, pk: int):
    t = get_object_or_404(Transcription, pk=pk)
    return _text_response(t, t.text or "", "text/plain; charset=utf-8", f"tinyasr-{t.pk}.txt")


@require_GET
def api_srt(request, pk: int):
    t = get_object_or_404(Transcription, pk=pk)
    return _text_response(t, t.srt_text(), "application/x-subrip; charset=utf-8", f"tinyasr-{t.pk}.srt")


@require_GET
def api_srt_preview(request, pk: int):
    t = get_object_or_404(Transcription, pk=pk)
    return HttpResponse(t.srt_text(), content_type="text/plain; charset=utf-8")


@require_POST
def api_download_model(request, file_id: str):
    if file_id not in catalog.DOWNLOADABLE_IDS:
        return _err(tr("فایل ناشناخته: {file_id}", file_id=file_id), 404)
    if model_store.is_file_installed(file_id):
        return JsonResponse({"ok": True, "state": model_store.download_state(file_id)})
    try:
        state = model_store.start_background_download(file_id)
    except Exception as exc:  # noqa: BLE001
        return _err(tr("شروع دانلود ناموفق بود: {exc}", exc=exc), 500)
    return JsonResponse({"ok": True, "state": state})


@require_GET
def api_download_status(request, file_id: str):
    if file_id not in catalog.DOWNLOADABLE_IDS:
        return _err(tr("فایل ناشناخته: {file_id}", file_id=file_id), 404)
    return JsonResponse({"ok": True, "state": model_store.download_state(file_id)})
