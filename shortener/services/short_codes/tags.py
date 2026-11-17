"""Set a short URL's tags by name."""

from collections.abc import Iterable

from shortener.models import ShortURL, Tag


def set_tags(short_url: ShortURL, names: Iterable[str]) -> None:
    """Replace the URL's tags; a name that doesn't exist yet becomes a new tag."""
    tags = [Tag.objects.get_or_create(name=name.strip().lower())[0] for name in names]
    short_url.tags.set(tags)
