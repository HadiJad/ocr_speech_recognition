"""Require login for every page and API (except login, static and admin)."""
from __future__ import annotations

from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.http import JsonResponse
from django.urls import reverse

from .i18n import tr


class LoginRequiredMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            return self.get_response(request)
        path = request.path_info or "/"
        if self._exempt(path):
            return self.get_response(request)
        if path.startswith("/api/"):
            return JsonResponse(
                {
                    "ok": False,
                    "error": tr("برای استفاده از API ابتدا وارد حساب کاربری شوید."),
                    "login_required": True,
                    "login_url": reverse("asr:login"),
                },
                status=401,
            )
        return redirect_to_login(request.get_full_path(), settings.LOGIN_URL)

    @staticmethod
    def _exempt(path: str) -> bool:
        login_path = reverse("asr:login")
        if path in (login_path, "/login/", "/favicon.ico"):
            return True
        if path.startswith("/admin"):
            return True  # Django admin enforces its own authentication.
        if path.startswith("/static/"):
            return True
        if path.startswith("/set-language/"):
            return True
        return False
