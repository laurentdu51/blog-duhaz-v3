"""Filtres et tags pour servir des vignettes d'images optimisées.

Les modèles stockent l'URL complète de la miniature (ex.
``https://www.duhaz.fr/media/uploads/photo.png``). Ces helpers en déduisent
l'URL de la vignette générée à la volée par :mod:`core.images`.

Utilisation ::

    {% load thumbnails %}
    <img src="{{ item.b_description_img|thumb:560 }}"
         {% thumb_srcset item.b_description_img %}
         sizes="(max-width: 768px) 100vw, 280px"
         alt="{{ item.b_titre }}" loading="lazy" decoding="async">
"""

from __future__ import annotations

from django import template
from django.utils.html import format_html

from core.images import media_path, thumb_url

register = template.Library()

#: Largeurs disponibles, doit rester aligné sur ``core.images.ALLOWED_WIDTHS``.
DEFAULT_WIDTHS = (280, 560, 840)


@register.filter
def thumb(url: str | None, width: int = 560) -> str:
    """Renvoie l'URL de la vignette, ou l'URL d'origine si non reconnue."""
    path = media_path(url)
    if not path:
        return url or ""
    return thumb_url(width, path)


@register.simple_tag
def thumb_srcset(url: str | None, widths: str = "") -> str:
    """Renvoie l'attribut ``srcset`` correspondant à plusieurs largeurs."""
    path = media_path(url)
    if not path:
        return ""

    raw = (widths or ",".join(str(w) for w in DEFAULT_WIDTHS)).split(",")
    candidates = [int(w) for w in raw if w.strip().isdigit()]
    if not candidates:
        return ""

    entries = ", ".join(f"{thumb_url(w, path)} {w}w" for w in candidates)
    return format_html('srcset="{}"', entries)
