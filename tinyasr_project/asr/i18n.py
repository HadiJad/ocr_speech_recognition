"""Lightweight UI translation layer (fa, en, de, ru).

Persian is the source language: every UI string is written in Persian in the
templates/JS and looked up in ``TRANSLATIONS`` for English, German and Russian.
Missing keys simply fall back to the Persian source text.
"""
from __future__ import annotations

import json

from django.utils import translation

from .translations import TRANSLATIONS

# Native names shown in the language switcher.
UI_LANGUAGES = [
    {"code": "fa", "label": "فارسی", "short": "FA", "dir": "rtl", "flag": "🇮🇷"},
    {"code": "en", "label": "English", "short": "EN", "dir": "ltr", "flag": "🇬🇧"},
    {"code": "de", "label": "Deutsch", "short": "DE", "dir": "ltr", "flag": "🇩🇪"},
    {"code": "ru", "label": "Русский", "short": "RU", "dir": "ltr", "flag": "🇷🇺"},
]
UI_LANGUAGE_CODES = {item["code"] for item in UI_LANGUAGES}


def current_language() -> str:
    lang = (translation.get_language() or "fa").split("-")[0].lower()
    return lang if lang in UI_LANGUAGE_CODES else "fa"


def is_rtl(lang: str | None = None) -> bool:
    return (lang or current_language()) == "fa"


def translate(text: str, lang: str | None = None) -> str:
    lang = lang or current_language()
    if lang == "fa":
        return text
    return TRANSLATIONS.get(lang, {}).get(text, text)


def tr(text: str, **kwargs) -> str:
    """Translate ``text`` into the active request language and format placeholders."""
    out = translate(text)
    if kwargs:
        try:
            out = out.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            pass
    return out


def language_strings(lang: str | None = None) -> dict:
    lang = lang or current_language()
    if lang == "fa":
        return {}
    return dict(TRANSLATIONS.get(lang, {}))


def translations_json(lang: str | None = None) -> str:
    """JSON blob handed to the browser (ui.js) for client-side messages."""
    lang = lang or current_language()
    payload = {
        "lang": lang,
        "dir": "rtl" if lang == "fa" else "ltr",
        "strings": language_strings(lang),
    }
    return json.dumps(payload, ensure_ascii=False)
