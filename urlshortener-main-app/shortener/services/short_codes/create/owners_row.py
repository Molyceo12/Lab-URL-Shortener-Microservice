"""Find the owner's row for a long URL."""

from typing import Any

from shortener.models import ShortURL


def owners_row(owner: Any, original_url: str) -> ShortURL | None:
    """The owner's row for this long URL, if there is one."""
    row: ShortURL | None = ShortURL.objects.filter(
        owner=owner, original_url=original_url
    ).first()
    return row
