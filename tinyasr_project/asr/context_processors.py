from . import i18n


def app_info(request):
    lang = i18n.current_language()
    return {
        "APP_NAME": "TinyASR",
        "APP_TAGLINE": i18n.tr("گفتار و متن فارسی روی دستگاه"),
        "UPSTREAM_URL": "https://github.com/dkaraush/tinyasr",
        "KHATKHAN_URL": "https://github.com/RezaRoustaei/khatkhan",
        "REPO_URL": "https://github.com/HadiJad/ocr_speech_recognition",
        "LANG_CODE": lang,
        "LANG_DIR": "rtl" if i18n.is_rtl(lang) else "ltr",
        "IS_RTL": i18n.is_rtl(lang),
        "UI_LANGUAGES": i18n.UI_LANGUAGES,
        "UI_I18N_JSON": i18n.translations_json(lang),
    }
