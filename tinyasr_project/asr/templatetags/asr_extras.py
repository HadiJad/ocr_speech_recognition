from django import template

from asr import catalog, i18n

register = template.Library()

_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def _digits(value) -> str:
    text = str(value)
    if i18n.current_language() == "fa":
        return text.translate(_FA_DIGITS)
    return text


@register.filter
def fa_digits(value) -> str:
    return _digits(value)


@register.filter
def lang_label(code) -> str:
    if not code:
        return "—"
    return catalog.language_label(str(code))


@register.filter
def model_label(model_id) -> str:
    if not model_id:
        return "—"
    model = catalog.MODELS_BY_ID.get(str(model_id))
    return catalog.model_title(model) if model else str(model_id)


@register.filter
def duration_fa(seconds) -> str:
    try:
        seconds = float(seconds or 0)
    except (TypeError, ValueError):
        return "—"
    total = int(round(seconds))
    if total < 60:
        text = f"{seconds:.1f} " + i18n.tr("ثانیه")
    else:
        m, s = divmod(total, 60)
        h, m = divmod(m, 60)
        text = f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
    return _digits(text)


@register.filter
def mb_fa(value) -> str:
    try:
        return _digits(f"{float(value):.1f}")
    except (TypeError, ValueError):
        return "—"
