"""Catalog of official tinyasr models, language labels and helpers.

``catalog.json`` (next to this file) is generated from the real model files with
``manage.py build_catalog`` and contains the exact language codes each model names.
The built-in table below is only a fallback for a fresh checkout.
"""
from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings

CATALOG_JSON = Path(__file__).resolve().parent / "catalog.json"
LANGUAGE_NAMES_JSON = Path(__file__).resolve().parent / "language_names.json"

# Languages installed by default / shown first in the settings page.
PRIMARY_LANGUAGES = ["fa", "en", "de", "ru"]

# Persian labels for language codes (base codes and variants used by tinyasr models).
LANGUAGE_NAMES_FA: dict[str, str] = {
    "af": "آفریقایی",
    "am": "امهری",
    "ar": "عربی",
    "ar-DZ": "عربی (الجزایر)",
    "ar-EG": "عربی (مصری)",
    "ar-Gulf": "عربی (خلیجی)",
    "ar-IQ": "عربی (عراقی)",
    "ar-Levantine": "عربی (شامی)",
    "ar-LY": "عربی (لیبی)",
    "ar-MA": "عربی (مراکشی)",
    "ar-MR": "عربی (موریتانی)",
    "ar-SD": "عربی (سودانی)",
    "ar-TN": "عربی (تونسی)",
    "ar-YE": "عربی (یمنی)",
    "as": "آسامی",
    "az": "آذربایجانی",
    "ba": "باشقیری",
    "be": "بلاروسی",
    "bg": "بلغاری",
    "bn": "بنگالی",
    "bs": "بوسنیایی",
    "cs": "چکی",
    "da": "دانمارکی",
    "de": "آلمانی",
    "el": "یونانی",
    "en": "انگلیسی",
    "es": "اسپانیایی",
    "et": "استونیایی",
    "fa": "فارسی",
    "fi": "فنلاندی",
    "fr": "فرانسوی",
    "gu": "گجراتی",
    "he": "عبری",
    "hi": "هندی",
    "hi-Deva": "هندی (دِوناگَری)",
    "hr": "کروات",
    "hu": "مجاری",
    "hy": "ارمنی",
    "id": "اندونزیایی",
    "is": "ایسلندی",
    "it": "ایتالیایی",
    "ja": "ژاپنی",
    "ja-Hira": "ژاپنی (هیراگانا)",
    "ja-Kana": "ژاپنی (کاتاکانا)",
    "ka": "گرجی",
    "kk": "قزاقی",
    "km": "خمری",
    "kn": "کانّادا (Kannada)",
    "ko": "کره‌ای",
    "ku": "کردی",
    "ku-Kurmanji": "کردی کرمانجی",
    "ku-Sorani": "کردی سورانی",
    "ky": "قرقیزی",
    "lo": "لائوسی",
    "lt": "لیتوانیایی",
    "lv": "لتونیایی",
    "mk": "مقدونی",
    "ml": "مالایالام",
    "mn": "مغولی",
    "mr": "مراتی",
    "mr-Deva": "مراتی (دِوناگَری)",
    "ms": "مالایی",
    "my": "برمه‌ای",
    "nl": "هلندی",
    "no": "نروژی",
    "no-Bokmål": "نروژی (بوکمُل)",
    "no-Nynorsk": "نروژی (نینورسک)",
    "or": "اودیا",
    "pa": "پنجابی",
    "pl": "لهستانی",
    "pt": "پرتغالی",
    "ro": "رومانیایی",
    "ru": "روسی",
    "si": "سینهالی",
    "sk": "اسلواکی",
    "sl": "اسلوونیایی",
    "sq": "آلبانیایی",
    "sr": "صربی",
    "sr_latn": "صربی (لاتین)",
    "sr-Latn": "صربی (لاتین)",
    "sv": "سوئدی",
    "ta": "تامیلی",
    "te": "تلوگو",
    "tg": "تاجیکی",
    "th": "تایلندی",
    "tk": "ترکمنی",
    "tr": "ترکی",
    "tt": "تاتاری",
    "uk": "اوکراینی",
    "ur": "اردو",
    "uz": "ازبکی",
    "uz-Cyrl": "ازبکی (سیریلیک)",
    "uz-Latn": "ازبکی (لاتین)",
    "uz-Latin-Russian": "ازبکی (لاتین/روسی)",
    "vi": "ویتنامی",
    "yue": "کانتونی",
    "zh": "چینی",
    "zh-Hans": "چینی ساده‌شده",
    "zh-Hant": "چینی سنتی",
    "nospeech": "بدون گفتار",
}

# Languages written right-to-left.
RTL_LANGUAGES = {"fa", "ar", "he", "ur", "ku", "ku-Sorani", "ku-Kurmanji", "yi", "ps", "sd"}

# Fallback catalog (id, languages, compressed size in MiB). Overridden by catalog.json.
_FALLBACK_MODELS: list[dict] = [
    {"id": "fa", "langs": ["fa"], "size_mb": 34.2},
    {"id": "en-fa", "langs": ["en", "fa"], "size_mb": 28.7},
    {"id": "en-es-it-pt", "langs": ["en", "es", "it", "pt"], "size_mb": 30.7},
    {"id": "en-ru-uk", "langs": ["en", "ru", "uk"], "size_mb": 31.9},
    {"id": "ar", "langs": ["ar"], "size_mb": 29.8},
    {"id": "fr-de", "langs": ["fr", "de"], "size_mb": 30.8},
    {"id": "zh", "langs": ["zh"], "size_mb": 35.5},
    {"id": "ja", "langs": ["ja"], "size_mb": 37.0},
    {"id": "ko", "langs": ["ko"], "size_mb": 36.0},
    {"id": "tr-az", "langs": ["tr", "az"], "size_mb": 29.9},
    {"id": "hi-mr-ur", "langs": ["hi", "mr", "ur"], "size_mb": 30.4},
    {"id": "bn", "langs": ["bn"], "size_mb": 34.2},
    {"id": "el", "langs": ["el"], "size_mb": 34.2},
    {"id": "he", "langs": ["he"], "size_mb": 36.0},
    {"id": "vi", "langs": ["vi"], "size_mb": 35.1},
    {"id": "id-ms", "langs": ["id", "ms"], "size_mb": 29.9},
    {"id": "pl-cs-sk", "langs": ["pl", "cs", "sk"], "size_mb": 30.3},
    {"id": "ro-sq", "langs": ["ro", "sq"], "size_mb": 35.1},
    {"id": "hu-fi-et", "langs": ["hu", "fi", "et"], "size_mb": 36.0},
    {"id": "nl-sv-no-da-is-af", "langs": ["nl", "sv", "no", "da", "is", "af"], "size_mb": 36.5},
    {"id": "bg-sr-hr-bs-sl-mk", "langs": ["bg", "sr", "hr", "bs", "sl", "mk"], "size_mb": 35.1},
    {"id": "ka-hy", "langs": ["ka", "hy"], "size_mb": 35.1},
    {"id": "kk-ky", "langs": ["kk", "ky"], "size_mb": 36.0},
    {"id": "lt-lv", "langs": ["lt", "lv"], "size_mb": 35.1},
    {"id": "uz", "langs": ["uz-Latn", "uz-Cyrl", "uz"], "size_mb": 32.6},
    {"id": "ku", "langs": ["ku-Sorani", "ku-Kurmanji"], "size_mb": 35.1},
    {"id": "tg", "langs": ["tg"], "size_mb": 35.0},
    {"id": "tk", "langs": ["tk"], "size_mb": 35.1},
    {"id": "mn", "langs": ["mn"], "size_mb": 35.0},
    {"id": "my", "langs": ["my"], "size_mb": 34.2},
    {"id": "am", "langs": ["am"], "size_mb": 35.0},
    {"id": "be", "langs": ["be"], "size_mb": 35.1},
    {"id": "en-km", "langs": ["en", "km"], "size_mb": 28.7},
    {"id": "ta-te-kn-ml", "langs": ["ta", "te", "kn", "ml"], "size_mb": 37.0},
    {"id": "gu-bn-pa-si-or-as", "langs": ["gu", "bn", "pa", "si", "or", "as"], "size_mb": 36.5},
    {"id": "th-lo", "langs": ["th", "lo"], "size_mb": 35.1},
    {"id": "tt-ba", "langs": ["tt", "ba"], "size_mb": 36.0},
    {"id": "yue", "langs": ["yue"], "size_mb": 37.9},
]

# Auxiliary files every installation needs (besides the recognizers).
AUX_FILES: list[dict] = [
    {
        "id": "silero_vad",
        "remote": "silero_vad.onnx.gz",
        "filename": "silero_vad.onnx",
        "title": "تشخیص فعالیت گفتار (Silero VAD)",
        "description": "لازم برای همه مدل‌ها؛ سکوت و موسیقی را از گفتار جدا می‌کند.",
        "size_mb": 1.8,
    },
    {
        "id": "tinypar",
        "remote": "tinypar.tpar.gz",
        "filename": "tinypar.tpar",
        "title": "پاراگراف‌بندی (tinypar)",
        "description": "اختیاری؛ برای متن‌های بلندتر از ۳۰۰ کاراکتر پاراگراف و خط اضافه می‌کند.",
        "size_mb": 0.7,
    },
    {
        "id": "tinylid",
        "remote": "tinylid.bin.gz",
        "filename": "tinylid.bin",
        "title": "تشخیص زبان گفتار (tinylid)",
        "description": "اختیاری؛ برای گزینه «تشخیص خودکار زبان» لازم است.",
        "size_mb": 3.7,
    },
]


def _load_catalog() -> list[dict]:
    if CATALOG_JSON.is_file():
        try:
            data = json.loads(CATALOG_JSON.read_text(encoding="utf-8"))
            models = data.get("models") if isinstance(data, dict) else data
            if isinstance(models, list) and models:
                return models
        except Exception:  # pragma: no cover - fall back to built-in table
            pass
    return _FALLBACK_MODELS


def _load_language_names() -> dict[str, dict[str, str]]:
    """Localized language names (en/de/ru) generated from CLDR; fa lives in LANGUAGE_NAMES_FA."""
    try:
        return json.loads(LANGUAGE_NAMES_JSON.read_text(encoding="utf-8"))
    except Exception:  # pragma: no cover
        return {}


LANGUAGE_NAMES_INTL: dict[str, dict[str, str]] = _load_language_names()
_LANGUAGE_NAME_OVERRIDES: dict[str, dict[str, str]] = {
    "sr_latn": {"en": "Serbian (Latin)", "de": "Serbisch (Latein)", "ru": "сербский (латиница)"},
    "sr-Latn": {"en": "Serbian (Latin)", "de": "Serbisch (Latein)", "ru": "сербский (латиница)"},
    "uz-Latin-Russian": {"en": "Uzbek (Latin/Russian)", "de": "Usbekisch (Latein/Russisch)", "ru": "узбекский (латиница/русский)"},
    "ar-Gulf": {"en": "Arabic (Gulf)", "de": "Arabisch (Golf)", "ru": "арабский (залив)"},
    "ar-Levantine": {"en": "Arabic (Levantine)", "de": "Arabisch (Levantinisch)", "ru": "арабский (левантийский)"},
    "zh": {"en": "Chinese", "de": "Chinesisch", "ru": "китайский"},
}


MODELS: list[dict] = _load_catalog()
MODELS_BY_ID: dict[str, dict] = {m["id"]: m for m in MODELS}
AUX_BY_ID: dict[str, dict] = {a["id"]: a for a in AUX_FILES}
DOWNLOADABLE_IDS: set[str] = set(MODELS_BY_ID) | set(AUX_BY_ID)


def language_label(code: str) -> str:
    """Localized language name in the current UI language (fa/en/de/ru)."""
    from .i18n import current_language  # noqa: PLC0415  (avoid import cycle at module load)

    lang = current_language()
    if lang != "fa":
        override = _LANGUAGE_NAME_OVERRIDES.get(code, {}).get(lang)
        if override:
            return override
        intl = LANGUAGE_NAMES_INTL.get(code, {}).get(lang)
        if intl:
            return intl
        base = code.split("-", 1)[0]
        intl_base = LANGUAGE_NAMES_INTL.get(base, {}).get(lang)
        if intl_base:
            return f"{intl_base} ({code})" if code != base else intl_base
        # fall back to the English CLDR name before the code itself
        en = LANGUAGE_NAMES_INTL.get(code, {}).get("en")
        if en:
            return en
        return code
    if code in LANGUAGE_NAMES_FA:
        return LANGUAGE_NAMES_FA[code]
    base = code.split("-", 1)[0]
    if base in LANGUAGE_NAMES_FA:
        return f"{LANGUAGE_NAMES_FA[base]} ({code})"
    return code


def language_label_auto(code: str) -> str:
    if code == "auto":
        from .i18n import tr  # noqa: PLC0415

        return tr("تشخیص خودکار")
    return language_label(code)


def is_rtl(language: str | None) -> bool:
    if not language:
        return False
    return language.split("-", 1)[0] in RTL_LANGUAGES


def model_title(model: dict) -> str:
    return " + ".join(language_label(lang) for lang in model.get("langs", [])) or model["id"]


def is_aux_installed(aux: dict) -> bool:
    return (Path(settings.TINYASR_MODELS_DIR) / aux["filename"]).is_file()


def is_model_installed(model_id: str) -> bool:
    base = Path(settings.TINYASR_MODELS_DIR)
    return (base / f"{model_id}.tzf").is_file() and (base / AUX_FILES[0]["filename"]).is_file()


def installed_model_ids() -> list[str]:
    base = Path(settings.TINYASR_MODELS_DIR)
    if not base.is_dir():
        return []
    return [m["id"] for m in MODELS if (base / f"{m['id']}.tzf").is_file()]


def installed_languages() -> list[tuple[str, str]]:
    """List of (language code, preferred model id) for recognition with installed models.

    For each language the preferred model is the most specialised installed one (a
    dedicated single-language model first, then the one covering fewer languages).
    The list itself follows catalog order so that prominent languages (Persian,
    English, ...) appear first in the UI.
    """
    base = Path(settings.TINYASR_MODELS_DIR)
    installed = [m for m in MODELS if (base / f"{m['id']}.tzf").is_file()]
    preferred: dict[str, tuple[str, str]] = {}
    for m in sorted(installed, key=lambda x: (len(x.get("langs", [])), x["id"])):
        for lang in m.get("langs", []):
            preferred.setdefault(lang.lower(), (lang, m["id"]))
    pairs: list[tuple[str, str]] = []
    seen: set[str] = set()
    for m in installed:
        for lang in m.get("langs", []):
            key = lang.lower()
            if key in seen or key not in preferred:
                continue
            seen.add(key)
            pairs.append(preferred[key])
    return pairs


def serialize_models() -> list[dict]:
    """Catalog entries enriched with installation status for the API/UI."""
    out = []
    for m in MODELS:
        out.append(
            {
                "id": m["id"],
                "langs": list(m.get("langs", [])),
                "language_labels": [language_label(l) for l in m.get("langs", [])],
                "title": model_title(m),
                "size_mb": m.get("size_mb"),
                "installed": is_model_installed(m["id"]),
            }
        )
    return out


def serialize_aux() -> list[dict]:
    from .i18n import tr  # noqa: PLC0415

    return [
        {
            "id": a["id"],
            "title": tr(a["title"]),
            "description": tr(a["description"]),
            "size_mb": a["size_mb"],
            "installed": is_aux_installed(a),
        }
        for a in AUX_FILES
    ]


# ---------------------------------------------------------------------------
# Language-centric view (settings page: install any speech language by button)
# ---------------------------------------------------------------------------
def all_language_codes() -> list[str]:
    codes: list[str] = []
    for m in MODELS:
        for code in m.get("langs", []):
            if code not in codes:
                codes.append(code)
    return codes


def preferred_model_for_language(code: str) -> dict | None:
    """Pick the best single model to install for a language code.

    A dedicated single-language model wins; otherwise the model covering the
    fewest languages (ties broken by catalog id) is preferred.
    """
    candidates = [m for m in MODELS if code in m.get("langs", [])]
    if not candidates:
        return None
    return sorted(
        candidates,
        key=lambda m: (
            len(m.get("langs", [])),
            0 if m.get("langs", [None])[0] == code else 1,
            m["id"],
        ),
    )[0]


def speech_languages() -> list[dict]:
    """All speech-recognition languages with install status and the model to download."""
    base = Path(settings.TINYASR_MODELS_DIR)
    installed_ids = {m["id"] for m in MODELS if (base / f"{m['id']}.tzf").is_file()}
    langs: list[dict] = []
    for code in all_language_codes():
        candidates = [m for m in MODELS if code in m.get("langs", [])]
        installed_models = [m for m in candidates if m["id"] in installed_ids]
        preferred = preferred_model_for_language(code)
        installed = bool(installed_models)
        model = installed_models[0] if installed_models else preferred
        langs.append(
            {
                "code": code,
                "label": language_label(code),
                "rtl": is_rtl(code),
                "installed": installed,
                "primary": code in PRIMARY_LANGUAGES,
                "model_id": model["id"] if model else "",
                "model_title": model_title(model) if model else "",
                "model_ids": [m["id"] for m in candidates],
                "size_mb": model.get("size_mb") if model else None,
                "installed_model_ids": [m["id"] for m in installed_models],
            }
        )

    def sort_key(item: dict):
        if item["primary"]:
            return (0, PRIMARY_LANGUAGES.index(item["code"]), "")
        return (1, 0, item["label"])

    langs.sort(key=sort_key)
    return langs
