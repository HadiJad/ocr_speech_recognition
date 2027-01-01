"""Django settings for the tinyASR local web app."""
import os
from pathlib import Path

# tinyasr_project/config/settings.py -> tinyasr_project -> repository root
BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent

# ---------------------------------------------------------------------------
# Core
# ---------------------------------------------------------------------------
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "django-insecure-tinyasr-local-dev-key-change-me-0x7f3a9c1e5b2d4f6a8c0e",
)
DEBUG = os.environ.get("DJANGO_DEBUG", "1").lower() not in ("0", "false", "no")
ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1],0.0.0.0").split(",")
    if h.strip()
]
# Always accept requests addressed by the server's public/private IP or domain
# (e.g. http://73.32.43.187:8004 on a VPS). Older .env files generated before
# the installer auto-detected hosts only listed localhost; without "*" Django
# answers "Bad Request (400)" / DisallowedHost when the site is opened by IP.
if "*" not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append("*")
CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "DJANGO_CSRF_TRUSTED_ORIGINS", "http://localhost:8004,http://127.0.0.1:8004"
    ).split(",")
    if o.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "asr.apps.AsrConfig",
    "ocr.apps.OcrConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "asr.middleware.LoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.i18n",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "asr.context_processors.app_info",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
]

LANGUAGE_CODE = "fa"
LANGUAGE_COOKIE_NAME = "django_language"
LANGUAGES = [
    ("fa", "فارسی"),
    ("en", "English"),
    ("de", "Deutsch"),
    ("ru", "Русский"),
]
TIME_ZONE = os.environ.get("DJANGO_TIME_ZONE", "Asia/Tehran")
USE_I18N = True
USE_TZ = True

# Authentication: the whole web app (speech + OCR + APIs) requires login.
LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/login/"

STATIC_URL = "static/"
STATIC_ROOT = ROOT_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = Path(os.environ.get("TINYASR_MEDIA_ROOT", ROOT_DIR / "data" / "uploads"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

DATA_UPLOAD_MAX_MEMORY_SIZE = 512 * 1024 * 1024  # 512 MiB (audio uploads)
FILE_UPLOAD_MAX_MEMORY_SIZE = 8 * 1024 * 1024  # files bigger than this spill to disk

# ---------------------------------------------------------------------------
# tinyASR configuration
# ---------------------------------------------------------------------------
TINYASR_LIB = Path(
    os.environ.get("TINYASR_LIB", ROOT_DIR / "upstream" / "target" / "release" / "libtinyasr.so")
)
TINYASR_MODELS_DIR = Path(os.environ.get("TINYASR_MODELS_DIR", ROOT_DIR / "models"))
TINYASR_THREADS = int(os.environ.get("TINYASR_THREADS", "0")) or max(1, min(4, (os.cpu_count() or 1)))
TINYASR_MODEL_CACHE_SIZE = int(os.environ.get("TINYASR_MODEL_CACHE_SIZE", "2"))
TINYASR_MAX_UPLOAD_BYTES = int(os.environ.get("TINYASR_MAX_UPLOAD_MB", "300")) * 1024 * 1024
TINYASR_MAX_DURATION_SECONDS = int(os.environ.get("TINYASR_MAX_DURATION_SECONDS", "0"))  # 0 = unlimited

# Where missing models are downloaded from. Override to use a HuggingFace mirror etc.
TINYASR_MODEL_BASE_URL = os.environ.get(
    "TINYASR_MODEL_BASE_URL",
    "https://raw.githubusercontent.com/dkaraush/tinyasr/main/models",
)

FFMPEG_BIN = os.environ.get("FFMPEG_BIN", "")  # empty -> auto-detect (PATH or imageio-ffmpeg)

# ---------------------------------------------------------------------------
# Khatkhan OCR configuration (printed Persian text recognition, offline CPU)
# ---------------------------------------------------------------------------
KHATKHAN_MODELS_DIR = Path(os.environ.get("KHATKHAN_MODELS_DIR", ROOT_DIR / "models" / "khatkhan"))
KHATKHAN_DATA_DIR = Path(os.environ.get("KHATKHAN_DATA", ROOT_DIR / "data" / "khatkhan"))
os.environ.setdefault("KHATKHAN_DATA", str(KHATKHAN_DATA_DIR))
KHATKHAN_THREADS = int(os.environ.get("KHATKHAN_THREADS", "0")) or max(1, min(4, (os.cpu_count() or 1)))
KHATKHAN_MODEL_CACHE_SIZE = int(os.environ.get("KHATKHAN_MODEL_CACHE_SIZE", "2"))
KHATKHAN_MAX_UPLOAD_BYTES = int(os.environ.get("KHATKHAN_MAX_UPLOAD_MB", "100")) * 1024 * 1024
KHATKHAN_MAX_PAGES = int(os.environ.get("KHATKHAN_MAX_PAGES", "40"))
KHATKHAN_RELEASE_URL = os.environ.get(
    "KHATKHAN_RELEASE_URL",
    "https://github.com/RezaRoustaei/khatkhan/releases/download/v1.0.0/khatkhan-k8.zip",
)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "[{levelname}] {name}: {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": os.environ.get("DJANGO_LOG_LEVEL", "INFO")},
}
