import re

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

from asr import i18n

register = template.Library()

_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_UNSURE = re.compile(r"⟦(.*?)⟧", re.S)


@register.filter
def ocr_line_html(text) -> str:
    """Escape a marked line and turn ⟦unsure⟧ spans into highlighted <mark> elements."""
    safe = escape(str(text or ""))
    title = escape(i18n.tr("کلمه یا عدد نامطمئن"))
    html = _UNSURE.sub(
        lambda m: f'<mark class="ocr-unsure" title="{title}">{m.group(1)}</mark>', safe
    )
    return mark_safe(html)


@register.filter
def conf_fa(value) -> str:
    try:
        pct = round(float(value) * 100)
    except (TypeError, ValueError):
        return "—"
    if i18n.current_language() == "fa":
        return f"{pct}٪".translate(_FA_DIGITS)
    return f"{pct}%"
