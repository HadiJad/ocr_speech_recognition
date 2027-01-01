from django import template

from asr import i18n

register = template.Library()


@register.simple_tag
def t(text: str, **kwargs) -> str:
    """Translate a Persian UI string into the active language: {% t "متن" %}."""
    return i18n.tr(str(text), **kwargs)


@register.filter
def tr(value) -> str:
    return i18n.translate(str(value))


@register.simple_tag
def lang_dir() -> str:
    return "rtl" if i18n.is_rtl() else "ltr"
