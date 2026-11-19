"""Find a short URL by its code or its custom alias."""

from shortener.models import ShortURL
from shortener.services.lookup import get_by_code_or_alias


class CodeOrAliasMixin:
    """``<short_code>`` in the path may also be a custom alias."""

    def get_object(self) -> ShortURL:
        """One query for the code or the alias; then the object permissions run."""
        return get_by_code_or_alias(self)
