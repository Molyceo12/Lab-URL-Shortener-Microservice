"""Fill a new short URL's preview fields."""

from shortener.clients.preview import fetch_preview
from shortener.models import ShortURL

PREVIEW_FIELDS = {"title": 200, "description": 500, "favicon": 2048}


def add_preview(url: ShortURL) -> None:
    """Fill the empty title, description and favicon from the preview service."""
    preview = fetch_preview(url.original_url)
    if preview is None:
        return
    filled = []
    for field, limit in PREVIEW_FIELDS.items():
        value = preview.get(field)
        if value and not getattr(url, field):
            setattr(url, field, value[:limit])
            filled.append(field)
    if filled:
        url.save(update_fields=filled)
