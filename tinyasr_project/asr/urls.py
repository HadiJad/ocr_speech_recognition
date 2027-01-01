from django.urls import path

from . import views

app_name = "asr"

urlpatterns = [
    # auth
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("set-language/", views.set_language, name="set_language"),
    # pages
    path("", views.index, name="index"),
    path("settings/", views.settings_page, name="settings"),
    path("history/", views.history, name="history"),
    path("models/", views.models_page, name="models"),
    path("t/<int:pk>/", views.detail, name="detail"),
    path("t/<int:pk>/delete/", views.delete_transcription, name="delete"),
    # JSON API
    path("api/health/", views.api_health, name="api_health"),
    path("api/models/", views.api_models, name="api_models"),
    path("api/transcribe/", views.api_transcribe, name="api_transcribe"),
    path("api/transcriptions/<int:pk>/", views.api_transcription, name="api_transcription"),
    path("api/transcriptions/<int:pk>/txt/", views.api_txt, name="api_txt"),
    path("api/transcriptions/<int:pk>/srt/", views.api_srt, name="api_srt"),
    path("api/transcriptions/<int:pk>/srt-preview/", views.api_srt_preview, name="api_srt_preview"),
    path("api/models/<str:file_id>/download/", views.api_download_model, name="api_download_model"),
    path("api/models/<str:file_id>/download/status/", views.api_download_status, name="api_download_status"),
]
